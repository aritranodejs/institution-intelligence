"""Load and filter scrape source configurations + vacancy text heuristics."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from locations_catalog import expand_location_selections, location_matches

SOURCES_PATH = Path(__file__).resolve().parent / "sources.json"

# Must look like a hiring notice — job titles alone are NOT enough
# (editorial boards also say "Associate Professor")
HIRING_INTENT = (
    "vacancy",
    "vacancies",
    "recruitment",
    "recruitments",
    "walk-in",
    "walk in",
    "advertisement",
    "advt",
    "applications are invited",
    "application invited",
    "applications invited",
    "invites application",
    "invited for the post",
    "post of",
    "posts of",
    "filling up",
    "fill up",
    "appointment",
    "appointments",
    "apply online",
    "apply for",
    "last date",
    "closing date",
    "career opportunity",
    "requires teaching",
    "teaching personnel",
    "interested candidates",
    "current opening",
    "current openings",
    "academic position",
    "academic positions",
    "job title",
    "job vacancy",
    "job vacancies",
    "we are hiring",
    "now hiring",
    "job opening",
    "notification for recruitment",
    "engagement of",
    "contractual engagement",
)

ROLE_WORDS = (
    "assistant professor",
    "associate professor",
    "professor",
    "lecturer",
    "faculty",
    "teacher",
    "educator",
    "facilitator",
    "counsellor",
    "pgt",
    "tgt",
    "prt",
    "guest faculty",
    "deputy registrar",
    "assistant registrar",
    "librarian",
    "principal",
    "demonstrator",
)

REJECT_SNIPPETS = (
    "journal of",
    "issn",
    "editorial board",
    "executive editor",
    "refereed",
    "submission and publication",
    "publication charges",
    "notes to contributors",
    "blind-double-refereed",
    "article instructions",
    "endnotes and bibliography",
    "nature of publication",
    "present editorial",
    "call for papers",
    "volume xviii",
    "hard copy",
)

NO_OPENING_SNIPPETS = (
    "no vacancy",
    "no vacancies",
    "no current vacancy",
    "no current vacancies",
    "no openings at this time",
    "currently no open position",
    "currently do not have any open position",
)


def load_sources() -> list[dict[str, Any]]:
    if not SOURCES_PATH.exists():
        return []
    data = json.loads(SOURCES_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        return []
    return [s for s in data if isinstance(s, dict) and s.get("url")]


def filter_sources(
    sources: list[dict[str, Any]],
    *,
    locations: list[str] | None = None,
    institution_types: list[str] | None = None,
    institution_sectors: list[str] | None = None,
    query: str = "",
    extra_urls: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    types = set(institution_types or ["school", "college", "university"])
    sectors = set(institution_sectors or ["government", "private"])
    loc_terms = expand_location_selections(locations)
    q = (query or "").strip().lower()
    combined = list(sources) + list(extra_urls or [])
    out: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    for src in combined:
        url = (src.get("url") or "").strip()
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)
        itype = src.get("institution_type") or "unknown"
        sector = src.get("institution_sector") or "unknown"
        if itype not in types:
            continue
        if sector not in sectors:
            continue
        loc = src.get("location") or ""
        if loc_terms and loc.strip() and not location_matches(loc, loc_terms):
            continue
        blob = " ".join(
            [
                str(src.get("institution") or ""),
                loc,
                url,
                str(src.get("id") or ""),
            ]
        ).lower()
        if q and q not in blob:
            continue
        out.append(src)
    return out


def is_rejected_non_vacancy(text: str) -> bool:
    low = (text or "").lower()
    return any(s in low for s in REJECT_SNIPPETS)


def has_no_active_vacancies(text: str) -> bool:
    """Avoid turning a careers page that explicitly has no roles into a vacancy."""
    low = (text or "").lower()
    return any(s in low for s in NO_OPENING_SNIPPETS)


def looks_like_vacancy_text(text: str) -> bool:
    """True only when hiring intent is present (not mere faculty titles)."""
    low = (text or "").lower()
    if not low or is_rejected_non_vacancy(low) or has_no_active_vacancies(low):
        return False
    has_intent = any(k in low for k in HIRING_INTENT)
    if not has_intent:
        return False
    # Prefer notices that also mention a role, but allow generic recruitment notices
    has_role = any(k in low for k in ROLE_WORDS)
    if has_role:
        return True
    # Generic "Recruitment Notice..." without role still OK
    return bool(
        re.search(r"recruitment\s+notice|vacancy\s+notice|employment\s+notice", low)
    )


# Back-compat alias used by older imports
VACANCY_KEYWORDS = HIRING_INTENT
