"""Parse CV text into a qualification profile draft.

Conservative extraction: only emit fields with clear evidence in the text.
User must review before save — OCR/PDF parse is never treated as ground truth.
"""

from __future__ import annotations

import re
from typing import Any


DEGREE_PATTERNS: list[tuple[str, str]] = [
    (r"\bM\.?\s*Tech\b|\bMTech\b|\bMaster of Technology\b", "M.Tech"),
    (r"\bB\.?\s*Tech\b|\bBTech\b|\bBachelor of Technology\b", "B.Tech"),
    (r"\bM\.?\s*E\.?\b(?!\s*d)|\bMaster of Engineering\b", "M.E."),
    (r"\bB\.?\s*E\.?\b(?!\s*d)|\bBachelor of Engineering\b", "B.E."),
    (r"\bMCA\b|\bMaster of Computer Applications?\b", "MCA"),
    (r"\bBCA\b|\bBachelor of Computer Applications?\b", "BCA"),
    (r"\bMBA\b|\bMaster of Business Administration\b", "MBA"),
    (r"\bM\.?\s*Sc\.?\b|\bMSc\b|\bMaster of Science\b", "M.Sc."),
    (r"\bB\.?\s*Sc\.?\b|\bBSc\b|\bBachelor of Science\b", "B.Sc."),
    (r"\bM\.?\s*Com\.?\b|\bMCom\b|\bMaster of Commerce\b", "M.Com."),
    (r"\bB\.?\s*Com\.?\b|\bBCom\b|\bBachelor of Commerce\b", "B.Com."),
    (r"\bM\.?\s*A\.?\b|\bMA\b|\bMaster of Arts\b", "M.A."),
    (r"\bB\.?\s*A\.?\b|\bBA\b|\bBachelor of Arts\b", "B.A."),
    (r"\bM\.?\s*Ed\.?\b|\bMEd\b|\bMaster of Education\b", "M.Ed"),
    (r"\bB\.?\s*Ed\.?\b|\bBEd\b|\bBachelor of Education\b", "B.Ed"),
    (r"\bPh\.?\s*D\.?\b|\bDoctorate\b|\bDoctor of Philosophy\b", "PhD"),
    (r"\bDiploma\b", "Diploma"),
]

SUBJECT_HINTS = [
    "Computer Science and Applications",
    "Computer Science & Applications",
    "Computer Science and Engineering",
    "Computer Applications",
    "Computer Science",
    "Information Technology",
    "Software Engineering",
    "Computer Engineering",
    "Electronics and Communication",
    "Political Science",
    "English Literature",
    "English",
    "Mathematics",
    "Physics",
    "Chemistry",
    "Biology",
    "Zoology",
    "Botany",
    "Commerce",
    "Accountancy",
    "Economics",
    "History",
    "Geography",
    "Bengali",
    "Education",
    "Sociology",
    "Philosophy",
    "Management",
    "Electronics",
    "Statistics",
]

# Case-insensitive spelled-out / qualified forms
ADDITIONAL_CI: list[tuple[str, str]] = [
    (r"\bUGC\s*[- ]?\s*NET\b", "NET"),
    (r"\bNational Eligibility Test\b", "NET"),
    (r"\b(?:cleared|qualified|passed|appeared)\s+(?:the\s+)?(?:UGC\s*)?NET\b", "NET"),
    (r"\bNET[- /]*(?:qualified|cleared|certificate|certification)\b", "NET"),
    (r"\bState Eligibility Test\b", "SET"),
    (r"\b(?:cleared|qualified|passed)\s+(?:the\s+)?(?:WB\s*)?SET\b", "SET"),
    (r"\bSLET\b", "SLET"),
    (r"\bGATE\b", "GATE"),
    (r"\bCTET\b", "CTET"),
    (r"\b(?:WB|Central)\s*TET\b|\bTET\s*(?:qualified|cleared|certificate)\b", "TET"),
    (r"\bB\.?\s*Ed\.?\b|\bBEd\b|\bBachelor of Education\b", "B.Ed"),
    (r"\bM\.?\s*Ed\.?\b|\bMEd\b|\bMaster of Education\b", "M.Ed"),
    (r"\bPh\.?\s*D\.?\b|\bDoctorate\b", "PhD"),
]

# Case-sensitive acronyms (avoid matching English "set" / "net")
ADDITIONAL_CS: list[tuple[str, str]] = [
    (r"(?<![A-Za-z])NET(?![A-Za-z])", "NET"),
    (r"(?<![A-Za-z])SET(?![A-Za-z])", "SET"),
    (r"(?<![A-Za-z])GATE(?![A-Za-z])", "GATE"),
    (r"(?<![A-Za-z])CTET(?![A-Za-z])", "CTET"),
    (r"(?<![A-Za-z])TET(?![A-Za-z])", "TET"),
]


def _find_subject_near(line: str) -> str:
    lower = line.lower()
    ranked = sorted(SUBJECT_HINTS, key=len, reverse=True)
    for subj in ranked:
        if subj.lower() in lower:
            return subj
    m = re.search(
        r"(?:in|of|specialization(?:\s+in)?|major(?:\s+in)?|stream(?:\s*:)?)\s+"
        r"([A-Za-z][A-Za-z &/]{2,50})",
        line,
        re.I,
    )
    if m:
        cand = m.group(1).strip(" .,;|/():")
        # Stop at common trailing tokens
        cand = re.split(
            r"\b(?:university|college|board|from|with|year|percentage|cgpa|sgpa)\b",
            cand,
            maxsplit=1,
            flags=re.I,
        )[0].strip(" .,;|/():")
        if 2 < len(cand) < 50:
            return cand.title()
    return ""


def _find_year_near(line: str, anchor: int | None = None) -> int | None:
    matches = list(re.finditer(r"\b(19\d{2}|20[0-2]\d)\b", line))
    if not matches:
        return None
    if anchor is None:
        return int(matches[-1].group(1))
    best = min(matches, key=lambda m: abs(m.start() - anchor))
    return int(best.group(1))


def _find_percentage_near(line: str, anchor: int | None = None) -> float | None:
    matches = list(re.finditer(r"(\d{2}(?:\.\d{1,2})?)\s*%", line))
    usable = []
    for m in matches:
        val = float(m.group(1))
        if 30 <= val <= 100:
            usable.append((m, val))
    # CGPA / SGPA out of 10 → approximate %
    if not usable:
        cgpa = list(
            re.finditer(
                r"(?:CGPA|SGPA|GPA)\s*[:\-]?\s*(\d(?:\.\d{1,2})?)\s*(?:/\s*10)?",
                line,
                re.I,
            )
        )
        for m in cgpa:
            gpa = float(m.group(1))
            if 0 < gpa <= 10:
                usable.append((m, round(gpa * 10, 1)))
    if not usable:
        return None
    if anchor is None:
        return usable[-1][1]
    best = min(usable, key=lambda pair: abs(pair[0].start() - anchor))
    return best[1]


def _education_window(text: str) -> str:
    """Prefer the Education / Academic section when present."""
    m = re.search(
        r"(?:education|academic\s+(?:qualification|details|background)|qualifications)"
        r"\s*[:\-]?\s*(.*?)(?="
        r"\b(?:experience|work\s+history|employment|projects|skills|certification|"
        r"achievements|declaration|references|personal\s+details)\b|$)",
        text,
        re.I | re.S,
    )
    if m and len(m.group(1).strip()) > 40:
        return m.group(1)
    return text


def _extract_education(text: str) -> list[dict[str, Any]]:
    section = _education_window(text)
    flat = re.sub(r"\s+", " ", section)
    found: list[dict[str, Any]] = []
    seen: set[tuple[str, str, int | None]] = set()
    hits: list[tuple[int, int, str]] = []

    for pat, degree in DEGREE_PATTERNS:
        for m in re.finditer(pat, flat, re.I):
            hits.append((m.start(), m.end(), degree))

    hits.sort(key=lambda h: h[0])
    # Drop overlapping shorter hits (e.g. B.A. inside Bachelor of Arts already matched)
    pruned: list[tuple[int, int, str]] = []
    for start, end, degree in hits:
        if pruned and start < pruned[-1][1]:
            continue
        pruned.append((start, end, degree))

    for idx, (start, end, degree) in enumerate(pruned):
        next_start = (
            pruned[idx + 1][0] if idx + 1 < len(pruned) else min(len(flat), end + 120)
        )
        local = flat[start:next_start]
        subject = _find_subject_near(local)
        year = _find_year_near(local, anchor=0)
        percentage = _find_percentage_near(local, anchor=0)
        if year is None or percentage is None:
            tail = flat[end : min(len(flat), end + 60)]
            year = year or _find_year_near(tail, anchor=0)
            percentage = percentage or _find_percentage_near(tail, anchor=0)

        key = (degree, subject.lower(), year)
        if key in seen:
            continue
        if any(e["degree"] == degree and abs(e.get("_pos", 0) - start) < 12 for e in found):
            continue
        seen.add(key)
        found.append(
            {
                "degree": degree,
                "degree_custom": "",
                "subject": subject,
                "specialization": subject if subject else "",
                "major": "",
                "minor": "",
                "year": year,
                "percentage": percentage,
                "evidence": local.strip()[:180],
                "_pos": start,
            }
        )

    for edu in found:
        edu.pop("_pos", None)
    return found


def _extract_additional(text: str) -> list[dict[str, Any]]:
    held: dict[str, dict[str, Any]] = {}

    def consider(pat: str, typ: str, flags: int = 0) -> None:
        for m in re.finditer(pat, text, flags):
            start = max(0, m.start() - 80)
            end = min(len(text), m.end() + 80)
            snippet = text[start:end].replace("\n", " ")
            # Skip false "set"/"net" English leftovers (extra guard)
            token = m.group(0)
            if typ in ("SET", "NET") and token.lower() in ("set", "net"):
                # only accept bare acronym if nearby teaching keywords
                ctx = snippet.lower()
                if not any(
                    k in ctx
                    for k in (
                        "qualif",
                        "clear",
                        "ugc",
                        "eligibility",
                        "exam",
                        "certif",
                        "score",
                        "roll",
                    )
                ):
                    continue
            subject = _find_subject_near(snippet)
            prev = held.get(typ)
            if not prev:
                held[typ] = {
                    "type": typ,
                    "held": True,
                    "subject": subject,
                    "evidence": snippet.strip()[:160],
                }
            elif subject and not prev.get("subject"):
                prev["subject"] = subject

    for pat, typ in ADDITIONAL_CI:
        consider(pat, typ, re.I)
    for pat, typ in ADDITIONAL_CS:
        consider(pat, typ, 0)

    return list(held.values())


def _extract_experience(text: str) -> dict[str, Any]:
    exp = {
        "total_years": 0.0,
        "teaching_years": 0.0,
        "industry_years": 0.0,
        "relevant_subject_years": 0.0,
    }
    notes: list[str] = []

    patterns = [
        (
            "teaching_years",
            r"(\d+(?:\.\d+)?)\s*\+?\s*years?\s+(?:of\s+)?(?:experience\s+in\s+)?teaching",
        ),
        (
            "teaching_years",
            r"teaching\s+experience\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*(?:\+?\s*)?years?",
        ),
        (
            "teaching_years",
            r"(\d+(?:\.\d+)?)\s*\+?\s*years?\s+(?:as\s+)?(?:a\s+)?(?:teacher|lecturer|faculty|professor|tutor)",
        ),
        (
            "industry_years",
            r"(\d+(?:\.\d+)?)\s*\+?\s*years?\s+(?:of\s+)?(?:industry|industrial|software|IT|corporate)\s+experience",
        ),
        (
            "industry_years",
            r"(?:industry|industrial|software|IT|corporate)\s+experience\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*years?",
        ),
        (
            "total_years",
            r"(\d+(?:\.\d+)?)\s*\+?\s*years?\s+(?:of\s+)?total\s+experience",
        ),
        (
            "total_years",
            r"total\s+experience\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*\+?\s*years?",
        ),
        (
            "total_years",
            r"(\d+(?:\.\d+)?)\s*\+?\s*years?\s+(?:of\s+)?(?:professional\s+)?experience\b(?!\s+in\s+teaching)",
        ),
    ]
    for field, pat in patterns:
        m = re.search(pat, text, re.I)
        if m:
            val = float(m.group(1))
            if exp[field] < val:
                exp[field] = val

    if exp["total_years"] == 0 and (exp["teaching_years"] or exp["industry_years"]):
        exp["total_years"] = exp["teaching_years"] + exp["industry_years"]
        notes.append(
            "Total experience inferred as teaching + industry; adjust if overlapping"
        )

    if exp["industry_years"] and not exp["teaching_years"]:
        notes.append(
            "Industry experience detected; teaching experience left at 0 unless stated"
        )

    return {**exp, "_notes": notes}


def parse_cv_text(text: str) -> dict[str, Any]:
    education = _extract_education(text)
    additional = _extract_additional(text)
    experience_raw = _extract_experience(text)
    notes = experience_raw.pop("_notes", [])

    char_count = len(text or "")
    confidence = "low"
    if education:
        confidence = "medium"
        if (additional or experience_raw["total_years"] > 0) and char_count >= 120:
            confidence = "high"
        elif char_count < 80:
            confidence = "low"
            notes.append("Very little text extracted — OCR quality may be poor")
    else:
        confidence = "low"
        notes.append("No clear degree lines detected — fill education manually")

    notes.append(
        "Parsed fields are suggestions only. Review and correct before saving."
    )

    profile = {
        "education": [
            {k: v for k, v in edu.items() if k != "evidence"} for edu in education
        ],
        "additional": [
            {"type": a["type"], "subject": a.get("subject") or "", "held": True}
            for a in additional
        ],
        "experience": experience_raw,
    }

    return {
        "profile": profile,
        "evidence": {
            "education": education,
            "additional": additional,
        },
        "confidence": confidence,
        "notes": notes,
    }
