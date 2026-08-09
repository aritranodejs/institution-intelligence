"""Degree normalization and academic level hierarchy."""

from __future__ import annotations

import re
from typing import Literal

DegreeLevel = Literal[
    "diploma",
    "bachelor",
    "master",
    "mphil",
    "phd",
    "bed",
    "med",
    "other",
    "unknown",
]

# Map normalized degree tokens → level + canonical name
DEGREE_MAP: dict[str, tuple[DegreeLevel, str]] = {
    "ba": ("bachelor", "B.A."),
    "b.a": ("bachelor", "B.A."),
    "b.a.": ("bachelor", "B.A."),
    "bsc": ("bachelor", "B.Sc."),
    "b.sc": ("bachelor", "B.Sc."),
    "b.sc.": ("bachelor", "B.Sc."),
    "bcom": ("bachelor", "B.Com."),
    "b.com": ("bachelor", "B.Com."),
    "b.com.": ("bachelor", "B.Com."),
    "bca": ("bachelor", "BCA"),
    "b.tech": ("bachelor", "B.Tech"),
    "btech": ("bachelor", "B.Tech"),
    "be": ("bachelor", "B.E."),
    "b.e": ("bachelor", "B.E."),
    "b.e.": ("bachelor", "B.E."),
    "ma": ("master", "M.A."),
    "m.a": ("master", "M.A."),
    "m.a.": ("master", "M.A."),
    "msc": ("master", "M.Sc."),
    "m.sc": ("master", "M.Sc."),
    "m.sc.": ("master", "M.Sc."),
    "mcom": ("master", "M.Com."),
    "m.com": ("master", "M.Com."),
    "m.com.": ("master", "M.Com."),
    "mca": ("master", "MCA"),
    "m.tech": ("master", "M.Tech"),
    "mtech": ("master", "M.Tech"),
    "me": ("master", "M.E."),
    "m.e": ("master", "M.E."),
    "m.e.": ("master", "M.E."),
    "mba": ("master", "MBA"),
    "m.ed": ("med", "M.Ed"),
    "med": ("med", "M.Ed"),
    "b.ed": ("bed", "B.Ed"),
    "bed": ("bed", "B.Ed"),
    "phd": ("phd", "PhD"),
    "ph.d": ("phd", "PhD"),
    "ph.d.": ("phd", "PhD"),
    "doctorate": ("phd", "PhD"),
    "mphil": ("mphil", "M.Phil"),
    "m.phil": ("mphil", "M.Phil"),
    "diploma": ("diploma", "Diploma"),
    "pg diploma": ("diploma", "PG Diploma"),
    "postgraduate diploma": ("diploma", "PG Diploma"),
}

LEVEL_RANK: dict[DegreeLevel, int] = {
    "unknown": 0,
    "other": 0,
    "diploma": 1,
    "bachelor": 2,
    "bed": 2,
    "master": 3,
    "med": 3,
    "mphil": 4,
    "phd": 5,
}

# Strong progression pairs (bachelor subject family → master degree family)
STRONG_PROGRESSIONS: list[tuple[str, str]] = [
    ("bachelor", "master"),
    ("bachelor", "mca"),
    ("bca", "mca"),
    ("b.sc", "mca"),
    ("b.tech", "m.tech"),
]


def normalize_degree_token(raw: str) -> str:
    text = raw.strip().lower()
    text = text.replace(" ", "")
    text = re.sub(r"\.+", ".", text)
    return text


def parse_degree(raw: str | None) -> tuple[DegreeLevel, str]:
    if not raw:
        return "unknown", "Unknown"
    original = raw.strip()
    token = normalize_degree_token(original)

    if token in DEGREE_MAP:
        return DEGREE_MAP[token]

    # fuzzy: strip trailing dots variations
    compact = token.replace(".", "")
    for key, value in DEGREE_MAP.items():
        if key.replace(".", "") == compact:
            return value

    lowered = original.lower()
    if "master" in lowered or "postgraduate" in lowered or "pg " in lowered:
        return "master", original
    if "bachelor" in lowered or "undergraduate" in lowered:
        return "bachelor", original
    if "phd" in lowered or "doctor" in lowered:
        return "phd", original
    if "diploma" in lowered:
        return "diploma", original
    if "b.ed" in lowered or "bed" in lowered:
        return "bed", "B.Ed"
    if "m.ed" in lowered or "med" in lowered:
        return "med", "M.Ed"

    return "other", original


def meets_minimum_level(user_level: DegreeLevel, required: DegreeLevel) -> bool:
    return LEVEL_RANK.get(user_level, 0) >= LEVEL_RANK.get(required, 0)


def degree_aliases_for_matching(degree: str) -> set[str]:
    level, canonical = parse_degree(degree)
    aliases = {degree.lower(), canonical.lower(), normalize_degree_token(degree)}
    aliases.add(canonical.lower().replace(".", ""))
    if level == "master":
        aliases.update({"master", "masters", "master's", "postgraduate", "pg"})
    if level == "bachelor":
        aliases.update({"bachelor", "bachelors", "bachelor's", "undergraduate", "ug"})
    return {a for a in aliases if a}
