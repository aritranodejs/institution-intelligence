"""Configurable subject relationship graph.

Related subjects are NOT treated as identical — matching marks them as
'related' rather than 'exact'.
"""

from __future__ import annotations

import re
from typing import Literal

SubjectRelation = Literal["exact", "related", "unrelated"]

# Canonical subject aliases → normalized key
SUBJECT_ALIASES: dict[str, str] = {
    "computer science": "computer_science",
    "cs": "computer_science",
    "cse": "computer_science",
    "computer science and engineering": "computer_science",
    "computer science & engineering": "computer_science",
    "computer applications": "computer_applications",
    "computer application": "computer_applications",
    "mca": "computer_applications",
    "information technology": "information_technology",
    "it": "information_technology",
    "computer engineering": "computer_engineering",
    "software engineering": "software_engineering",
    "english": "english",
    "english literature": "english",
    "mathematics": "mathematics",
    "maths": "mathematics",
    "math": "mathematics",
    "physics": "physics",
    "chemistry": "chemistry",
    "biology": "biology",
    "commerce": "commerce",
    "accountancy": "accountancy",
    "accounting": "accountancy",
    "economics": "economics",
    "history": "history",
    "geography": "geography",
    "bengali": "bengali",
    "education": "education",
    "political science": "political_science",
    "sociology": "sociology",
    "philosophy": "philosophy",
    "management": "management",
    "business administration": "management",
}

# Undirected related-subject clusters (within a cluster = related)
RELATED_CLUSTERS: list[set[str]] = [
    {
        "computer_science",
        "computer_applications",
        "information_technology",
        "computer_engineering",
        "software_engineering",
    },
    {"commerce", "accountancy", "economics", "management"},
    {"education"},
]


def normalize_subject(raw: str | None) -> str | None:
    if not raw:
        return None
    text = raw.strip().lower()
    text = re.sub(r"[/\-&]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if text in SUBJECT_ALIASES:
        return SUBJECT_ALIASES[text]
    for alias, key in SUBJECT_ALIASES.items():
        if alias in text or text in alias:
            return key
    return text.replace(" ", "_")


def subject_relation(a: str | None, b: str | None) -> SubjectRelation:
    na, nb = normalize_subject(a), normalize_subject(b)
    if not na or not nb:
        return "unrelated"
    if na == nb:
        return "exact"
    for cluster in RELATED_CLUSTERS:
        if na in cluster and nb in cluster:
            return "related"
    return "unrelated"
