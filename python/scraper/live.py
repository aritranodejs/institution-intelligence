"""Fetch real institution notice/career pages and extract vacancy signals."""

from __future__ import annotations

import asyncio
import hashlib
import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx
import pymupdf
from bs4 import BeautifulSoup

from extraction.requirements import extract_requirements
from locations_catalog import expand_location_selections, location_matches
from matching.models import ExtractRequest, Vacancy
from scraper.sources import (
    ROLE_WORDS,
    filter_sources,
    has_no_active_vacancies,
    is_rejected_non_vacancy,
    load_sources,
    looks_like_vacancy_text,
)

USER_AGENT = (
    "InstitutionIntelligenceBot/1.0 (+local research; contact: local-dev)"
)
TIMEOUT = 25.0
MAX_SOURCE_BYTES = 8 * 1024 * 1024
MAX_CONCURRENT_FETCHES = 6
FETCH_ATTEMPTS = 2

POSITION_PATTERNS = [
    (r"assistant\s+professor", "Assistant Professor"),
    (r"associate\s+professor", "Associate Professor"),
    (r"\bprofessor\b", "Professor"),
    (r"\blecturer\b", "Lecturer"),
    (r"\bfaculty\b", "Faculty"),
    (r"\bpgt\b", "PGT"),
    (r"\btgt\b", "TGT"),
    (r"\bprt\b", "PRT"),
    (r"guest\s+faculty", "Guest Faculty"),
    (r"\bteacher\b", "Teacher"),
]

SUBJECT_HINTS = [
    "Computer Science",
    "Computer Applications",
    "Information Technology",
    "English",
    "Mathematics",
    "Physics",
    "Chemistry",
    "Bengali",
    "History",
    "Geography",
    "Commerce",
    "Economics",
    "Education",
    "Biology",
    "Political Science",
]


def _stable_id(institution: str, url: str, title: str) -> str:
    raw = f"{institution}|{url}|{title}".encode("utf-8", errors="ignore")
    return "src-" + hashlib.sha1(raw).hexdigest()[:16]


def _guess_position(text: str) -> str:
    low = text.lower()
    for pat, label in POSITION_PATTERNS:
        if re.search(pat, low):
            return label
    return "Faculty / Teaching post"


def _guess_subject(text: str) -> str:
    low = text.lower()
    for subj in SUBJECT_HINTS:
        if subj.lower() in low:
            return subj
    m = re.search(
        r"(?:department|dept\.?|subject|discipline)\s*(?:of|:)?\s*([A-Za-z][A-Za-z &/]{2,40})",
        text,
        re.I,
    )
    if m:
        return m.group(1).strip(" .,")
    return ""


def _guess_deadline(text: str) -> str | None:
    patterns = [
        r"(?:last\s+date|closing\s+date|apply\s+by|deadline)\s*[:\-]?\s*"
        r"(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{2,4})",
        r"(\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s*,?\s*\d{4})",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.I)
        if m:
            return m.group(1)
    return None


def _clean_text(text: str) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    return text


def _has_teaching_role(text: str) -> bool:
    return any(role in (text or "").lower() for role in ROLE_WORDS)


def _candidate_context(node: Any, fallback: str) -> str:
    """Keep the nearby qualification text when a role is listed in a card/table."""
    parent = node.find_parent(["article", "li", "tr", "section", "div"])
    if not parent:
        return fallback
    context = _clean_text(parent.get_text(" ", strip=True))
    return context[:1800] if 20 <= len(context) <= 1800 else fallback


def _extract_items_from_html(
    html: str,
    page_url: str,
    source: dict[str, Any],
) -> list[Vacancy]:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    institution = source.get("institution") or urlparse(page_url).netloc
    institution_type = source.get("institution_type") or "unknown"
    institution_sector = source.get("institution_sector") or "unknown"
    location = source.get("location") or ""
    official = bool(source.get("official_source", True))
    page_text = _clean_text(soup.get_text(" ", strip=True))[:12000]
    page_has_active_vacancy = looks_like_vacancy_text(page_text)

    candidates: list[tuple[str, str, str]] = []

    # Prefer anchors that look like vacancy notices
    for a in soup.find_all("a", href=True):
        label = _clean_text(a.get_text(" ", strip=True))
        href = urljoin(page_url, a["href"])
        if len(label) < 8:
            # PDF-only anchors: use filename / nearby text
            if ".pdf" in href.lower() and looks_like_vacancy_text(href):
                label = href.rsplit("/", 1)[-1]
            else:
                continue
        blob = f"{label} {href}"
        if looks_like_vacancy_text(blob) or (
            page_has_active_vacancy and _has_teaching_role(label)
        ):
            candidates.append(
                (label or "Recruitment notice", href, _candidate_context(a, label or href))
            )

    # Also scan list items / headings
    for node in soup.find_all(["li", "h1", "h2", "h3", "h4", "p", "td"]):
        label = _clean_text(node.get_text(" ", strip=True))
        if len(label) < 20 or len(label) > 400:
            continue
        if looks_like_vacancy_text(label) or (
            page_has_active_vacancy and _has_teaching_role(label)
        ):
            link = node.find("a", href=True)
            href = urljoin(page_url, link["href"]) if link else page_url
            candidates.append((label, href, _candidate_context(node, label)))

    # Deduplicate by title
    seen: set[str] = set()
    vacancies: list[Vacancy] = []
    for title, href, snippet in candidates:
        key = f"{title.lower()}|{href}"
        if key in seen:
            continue
        seen.add(key)

        low = f"{title} {snippet} {href}".lower()
        role_on_active_page = page_has_active_vacancy and _has_teaching_role(title)
        if is_rejected_non_vacancy(low) or has_no_active_vacancies(low):
            continue
        if not looks_like_vacancy_text(low) and not role_on_active_page:
            continue

        # Skip pure admission notices unless recruitment intent is explicit
        if "admission" in low and not any(
            k in low for k in ("recruitment", "vacancy", "walk-in", "post of", "faculty recruitment")
        ):
            continue

        desc = snippet
        requirements = extract_requirements(
            ExtractRequest(
                text=desc,
                position=_guess_position(desc),
                subject=_guess_subject(desc) or None,
                institution_type=institution_type,  # type: ignore[arg-type]
            )
        )
        position = requirements.position or _guess_position(desc)
        subject = requirements.subject or _guess_subject(desc)
        requirements = requirements.model_copy(
            update={
                "position": position,
                "subject": subject or None,
                "raw_qualification_text": desc,
            }
        )

        vacancies.append(
            Vacancy(
                id=_stable_id(institution, href, title),
                institution=institution,
                institution_type=institution_type,  # type: ignore[arg-type]
                institution_sector=institution_sector,  # type: ignore[arg-type]
                position=position,
                subject=subject,
                location=location,
                deadline=_guess_deadline(desc),
                source_url=href,
                official_source=official,
                description=desc,
                requirements=requirements,
            )
        )
        if len(vacancies) >= 40:
            break

    # Keep one page-level result only where the page itself has active hiring intent.
    if not vacancies and looks_like_vacancy_text(page_text):
        if not is_rejected_non_vacancy(page_text) and not has_no_active_vacancies(page_text):
            requirements = extract_requirements(
                ExtractRequest(
                    text=page_text[:1500],
                    position=_guess_position(page_text),
                    subject=_guess_subject(page_text) or None,
                    institution_type=institution_type,  # type: ignore[arg-type]
                )
            )
            vacancies.append(
                Vacancy(
                    id=_stable_id(institution, page_url, "page"),
                    institution=institution,
                    institution_type=institution_type,  # type: ignore[arg-type]
                    institution_sector=institution_sector,  # type: ignore[arg-type]
                    position=requirements.position or _guess_position(page_text),
                    subject=requirements.subject or _guess_subject(page_text),
                    location=location,
                    deadline=_guess_deadline(page_text),
                    source_url=page_url,
                    official_source=official,
                    description=page_text[:1200],
                    requirements=requirements,
                )
            )

    return vacancies


def _extract_items_from_pdf(
    content: bytes,
    page_url: str,
    source: dict[str, Any],
) -> list[Vacancy]:
    """Extract a vacancy from an official PDF notice configured as a source."""
    with pymupdf.open(stream=content, filetype="pdf") as document:
        text = "\n".join(
            document.load_page(page_number).get_text("text")
            for page_number in range(min(document.page_count, 12))
        )
    text = _clean_text(text)[:16000]
    if not looks_like_vacancy_text(text):
        return []

    institution = source.get("institution") or urlparse(page_url).netloc
    institution_type = source.get("institution_type") or "unknown"
    institution_sector = source.get("institution_sector") or "unknown"
    location = source.get("location") or ""
    official = bool(source.get("official_source", True))
    requirements = extract_requirements(
        ExtractRequest(
            text=text[:4000],
            position=_guess_position(text),
            subject=_guess_subject(text) or None,
            institution_type=institution_type,  # type: ignore[arg-type]
        )
    )
    position = requirements.position or _guess_position(text)
    subject = requirements.subject or _guess_subject(text)
    title = next((line for line in text.split(". ") if line), "Recruitment notice")[:180]
    requirements = requirements.model_copy(
        update={
            "position": position,
            "subject": subject or None,
            "raw_qualification_text": text[:4000],
        }
    )
    return [
        Vacancy(
            id=_stable_id(institution, page_url, title),
            institution=institution,
            institution_type=institution_type,  # type: ignore[arg-type]
            institution_sector=institution_sector,  # type: ignore[arg-type]
            position=position,
            subject=subject,
            location=location,
            deadline=_guess_deadline(text),
            source_url=page_url,
            official_source=official,
            description=text[:4000],
            requirements=requirements,
        )
    ]


async def _read_source_content(
    client: httpx.AsyncClient, url: str
) -> tuple[bytes, str, str, int]:
    async with client.stream("GET", url) as response:
        response.raise_for_status()
        content_length = response.headers.get("content-length")
        if content_length:
            try:
                expected_bytes = int(content_length)
            except ValueError:
                expected_bytes = 0
            if expected_bytes > MAX_SOURCE_BYTES:
                raise ValueError(
                    f"Response exceeds {MAX_SOURCE_BYTES // (1024 * 1024)}MB limit"
                )
        content = bytearray()
        async for chunk in response.aiter_bytes():
            content.extend(chunk)
            if len(content) > MAX_SOURCE_BYTES:
                raise ValueError(f"Response exceeds {MAX_SOURCE_BYTES // (1024 * 1024)}MB limit")
        return (
            bytes(content),
            response.headers.get("content-type", "").lower(),
            str(response.url),
            response.status_code,
        )


async def fetch_source(client: httpx.AsyncClient, source: dict[str, Any]) -> dict[str, Any]:
    url = source["url"]
    for attempt in range(FETCH_ATTEMPTS):
        try:
            content, content_type, final_url, status = await _read_source_content(client, url)
            is_pdf = "pdf" in content_type or content.startswith(b"%PDF-")
            is_html = "html" in content_type or "text" in content_type or content.lstrip().startswith(b"<")
            if is_pdf:
                vacancies = _extract_items_from_pdf(content, final_url, source)
            elif is_html:
                vacancies = _extract_items_from_html(
                    content.decode("utf-8", errors="replace"), final_url, source
                )
            else:
                return {
                    "source": source,
                    "ok": False,
                    "error": f"Unsupported content-type: {content_type or 'unknown'}",
                    "vacancies": [],
                }
            return {
                "source": source,
                "ok": True,
                "error": None,
                "vacancies": vacancies,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "http_status": status,
            }
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if attempt + 1 < FETCH_ATTEMPTS and (status == 429 or status >= 500):
                await asyncio.sleep(0.4 * (attempt + 1))
                continue
            error = f"HTTP {status}"
        except Exception as exc:  # noqa: BLE001
            if attempt + 1 < FETCH_ATTEMPTS and isinstance(exc, httpx.HTTPError):
                await asyncio.sleep(0.4 * (attempt + 1))
                continue
            error = str(exc)
        return {"source": source, "ok": False, "error": error, "vacancies": []}
    return {"source": source, "ok": False, "error": "Fetch failed", "vacancies": []}


async def scrape_vacancies_live(
    *,
    query: str = "",
    institution_types: list[str] | None = None,
    institution_sectors: list[str] | None = None,
    locations: list[str] | None = None,
    extra_sources: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    configured = load_sources()
    sources = filter_sources(
        configured,
        locations=locations,
        institution_types=institution_types,
        institution_sectors=institution_sectors,
        query="",  # don't pre-filter sources by free-text; filter vacancies later
        extra_urls=extra_sources,
    )

    # If location filter removed every source, fall back to all configured + extra
    # then filter resulting vacancies by location text
    loc_terms = expand_location_selections(locations)
    if locations and not sources and (configured or extra_sources):
        sources = filter_sources(
            configured,
            locations=None,
            institution_types=institution_types,
            institution_sectors=institution_sectors,
            extra_urls=extra_sources,
        )

    results: list[Vacancy] = []
    source_reports: list[dict[str, Any]] = []

    if not sources:
        return {
            "source": "live",
            "count": 0,
            "vacancies": [],
            "locations": locations or [],
            "sources_tried": 0,
            "source_reports": [],
            "note": (
                "No scrape sources configured or matching filters. "
                "Add real career/notice URLs in python/scraper/sources.json "
                "or pass extra_sources."
            ),
        }

    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/pdf;q=0.9,*/*;q=0.1",
    }
    async with httpx.AsyncClient(
        timeout=TIMEOUT,
        headers=headers,
        follow_redirects=True,
        max_redirects=10,
    ) as client:
        semaphore = asyncio.Semaphore(MAX_CONCURRENT_FETCHES)

        async def fetch_limited(src: dict[str, Any]) -> dict[str, Any]:
            async with semaphore:
                return await fetch_source(client, src)

        reports = await asyncio.gather(*(fetch_limited(src) for src in sources))
        for src, report in zip(sources, reports):
            source_reports.append(
                {
                    "id": src.get("id"),
                    "url": src.get("url"),
                    "institution": src.get("institution"),
                    "institution_type": src.get("institution_type"),
                    "institution_sector": src.get("institution_sector"),
                    "ok": report["ok"],
                    "error": report.get("error"),
                    "found": len(report.get("vacancies") or []),
                }
            )
            results.extend(report.get("vacancies") or [])

    # Vacancy-level filters
    q = (query or "").strip().lower()
    filtered: list[Vacancy] = []
    for vac in results:
        if loc_terms and not location_matches(vac.location, loc_terms):
            # also check description/institution for locality mentions
            blob_loc = f"{vac.location} {vac.institution} {vac.description}".lower()
            if not any(term in blob_loc for term in loc_terms):
                continue
        if q:
            blob = " ".join(
                [vac.institution, vac.position, vac.subject, vac.location, vac.description]
            ).lower()
            if q not in blob:
                continue
        filtered.append(vac)

    # Dedup by id
    uniq: dict[str, Vacancy] = {}
    for vac in filtered:
        uniq[vac.id] = vac

    vacancies = list(uniq.values())
    return {
        "source": "live",
        "count": len(vacancies),
        "vacancies": [v.model_dump() for v in vacancies],
        "locations": locations or [],
        "sources_tried": len(sources),
        "source_reports": source_reports,
        "note": (
            "Live scrape from configured official notice/career pages only. "
            "No demo data. Some sites may block bots or change markup."
        ),
    }
