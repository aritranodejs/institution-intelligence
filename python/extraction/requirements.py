"""Extract structured vacancy requirements from advertisement text.

Only records requirements that appear in the source — does not invent rules.
"""

from __future__ import annotations

import re

from matching.models import ExtractRequest, VacancyRequirements


def _find_percentage(text: str) -> float | None:
    patterns = [
        r"minimum\s+(\d{2}(?:\.\d+)?)\s*%",
        r"at\s+least\s+(\d{2}(?:\.\d+)?)\s*%",
        r"(\d{2}(?:\.\d+)?)\s*%\s*(?:marks|or\s+above|and\s+above)?",
        r"with\s+minimum\s+(\d{2}(?:\.\d+)?)\s*%",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.I)
        if m:
            return float(m.group(1))
    return None


def _find_experience(text: str) -> tuple[float | None, str | None]:
    m = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:\+|plus)?\s*years?\s+(?:of\s+)?(teaching|industry|relevant)?\s*experience",
        text,
        re.I,
    )
    if not m:
        m = re.search(
            r"(?:minimum|at\s+least)\s+(\d+(?:\.\d+)?)\s*years?\s+(?:of\s+)?(teaching|industry)?",
            text,
            re.I,
        )
    if m:
        years = float(m.group(1))
        kind = (m.group(2) or "teaching").lower()
        return years, kind
    return None, None


def _net_set_flags(text: str) -> dict:
    lower = text.lower()
    result = {
        "net_required": None,
        "set_required": None,
        "net_preferred": False,
        "set_preferred": False,
    }

    net_mentioned = bool(re.search(r"\b(?:ugc\s*)?net\b", lower))
    set_mentioned = bool(re.search(r"\b(?:set|slet)\b", lower))

    if net_mentioned:
        if re.search(r"\b(?:ugc\s*)?net\b.{0,40}\b(preferred|desirable|desirables)\b", lower) or re.search(
            r"\b(preferred|desirable).{0,40}\b(?:ugc\s*)?net\b", lower
        ):
            result["net_preferred"] = True
            result["net_required"] = False
        elif re.search(
            r"\b(?:ugc\s*)?net\b.{0,40}\b(mandatory|compulsory|must|required|essential)\b",
            lower,
        ) or re.search(
            r"\b(mandatory|compulsory|must|required|essential).{0,40}\b(?:ugc\s*)?net\b",
            lower,
        ):
            result["net_required"] = True
        else:
            # mentioned without clear mandatory/preferred → leave unknown but note preferred soft
            result["net_preferred"] = True
            result["net_required"] = False

    if set_mentioned:
        if re.search(r"\b(?:set|slet)\b.{0,40}\b(preferred|desirable)\b", lower) or re.search(
            r"\b(preferred|desirable).{0,40}\b(?:set|slet)\b", lower
        ):
            result["set_preferred"] = True
            result["set_required"] = False
        elif re.search(
            r"\b(?:set|slet)\b.{0,40}\b(mandatory|compulsory|must|required|essential)\b",
            lower,
        ) or re.search(
            r"\b(mandatory|compulsory|must|required|essential).{0,40}\b(?:set|slet)\b",
            lower,
        ):
            result["set_required"] = True
        else:
            result["set_preferred"] = True
            result["set_required"] = False

    return result


def _bed_flag(text: str) -> bool | None:
    lower = text.lower()
    if not re.search(r"\bb\.?\s*ed\b|\bbed\b", lower):
        return None
    if re.search(r"\bb\.?\s*ed\b.{0,30}\b(required|mandatory|compulsory|essential|must)\b", lower) or re.search(
        r"\b(required|mandatory|compulsory|essential|must).{0,30}\bb\.?\s*ed\b", lower
    ):
        return True
    if re.search(r"\bb\.?\s*ed\b.{0,30}\b(preferred|desirable)\b", lower):
        return False
    # school ads often imply B.Ed when mentioned
    return True


def _phd_flag(text: str) -> bool | None:
    lower = text.lower()
    if not re.search(r"\bph\.?\s*d\b|\bdoctorate\b", lower):
        return None
    if re.search(r"\bph\.?\s*d\b.{0,30}\b(required|mandatory|compulsory|essential)\b", lower) or re.search(
        r"\b(required|mandatory|compulsory|essential).{0,30}\bph\.?\s*d\b", lower
    ):
        return True
    if re.search(r"\bph\.?\s*d\b.{0,30}\b(preferred|desirable)\b", lower):
        return False
    return None


def _minimum_degree(text: str) -> str | None:
    lower = text.lower()
    if re.search(r"master'?s?\s+degree|post\s*graduate|postgraduate|\bpg\b", lower):
        return "Master"
    if re.search(r"bachelor'?s?\s+degree|graduate\s+degree|\bug\b", lower):
        return "Bachelor"
    if re.search(r"\bph\.?\s*d\b|\bdoctorate\b", lower):
        # only if framed as minimum
        if re.search(r"(minimum|at\s+least|must).{0,40}\bph\.?\s*d\b", lower):
            return "PhD"
    return None


def _accepted_degrees(text: str) -> list[str]:
    found: list[str] = []
    # Patterns like MCA / M.Sc Computer Science / M.Tech
    slash_block = re.search(
        r"((?:M\.?\s*Sc\.?|MCA|M\.?\s*Tech|M\.?\s*A\.?|M\.?\s*Com\.?|M\.?\s*E\.?|"
        r"B\.?\s*Ed|Ph\.?\s*D|B\.?\s*Sc\.?|B\.?\s*A\.?|B\.?\s*Com\.?|BCA|B\.?\s*Tech)"
        r"[^.\n]{0,80})",
        text,
        re.I,
    )
    if slash_block:
        chunk = slash_block.group(1)
        parts = re.split(r"\s*/\s*|\s+or\s+", chunk)
        for part in parts:
            cleaned = re.sub(r"\s+", " ", part).strip(" .,;")
            if cleaned and len(cleaned) < 80:
                found.append(cleaned)

    # Explicit "in X / Y"
    m = re.search(
        r"master'?s?\s+degree\s+in\s+([A-Za-z0-9 &\-/]+)",
        text,
        re.I,
    )
    if m:
        subjects = re.split(r"\s*/\s*|\s+or\s+", m.group(1))
        for s in subjects:
            s = s.strip(" .,;")
            if s:
                entry = f"Master's in {s}"
                if entry not in found:
                    found.append(entry)

    # Deduplicate preserving order
    seen: set[str] = set()
    out: list[str] = []
    for item in found:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


def extract_requirements(payload: ExtractRequest) -> VacancyRequirements:
    text = payload.text or ""
    notes: list[str] = []

    if not text.strip():
        notes.append("No qualification text provided; requirements left empty")
        return VacancyRequirements(
            position=payload.position,
            subject=payload.subject,
            notes=notes,
        )

    pct = _find_percentage(text)
    exp_years, exp_type = _find_experience(text)
    flags = _net_set_flags(text)
    bed = _bed_flag(text)
    phd = _phd_flag(text)
    min_deg = _minimum_degree(text)
    accepted = _accepted_degrees(text)

    # School heuristic: PGT/TGT often need B.Ed if mentioned anywhere in ad
    if payload.institution_type == "school" and bed is None:
        if re.search(r"\b(pgt|tgt|prt)\b", text, re.I):
            notes.append("School teaching post detected; B.Ed not explicitly parsed from text")

    return VacancyRequirements(
        position=payload.position,
        subject=payload.subject,
        minimum_degree=min_deg,
        accepted_degrees=accepted,
        minimum_percentage=pct,
        net_required=flags["net_required"],
        set_required=flags["set_required"],
        net_preferred=flags["net_preferred"],
        set_preferred=flags["set_preferred"],
        bed_required=bed,
        phd_required=phd,
        experience_required_years=exp_years,
        experience_type=exp_type,
        raw_qualification_text=text.strip(),
        notes=notes,
    )
