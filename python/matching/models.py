"""Pydantic models for profiles, vacancies, and match results."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

MatchCategory = Literal["strong", "possible", "not_matched"]
InstitutionType = Literal["school", "college", "university", "unknown"]
InstitutionSector = Literal["government", "private", "unknown"]
Recommendation = Literal[
    "recommended_to_check",
    "review_requirements",
    "low_qualification_match",
]


class EducationEntry(BaseModel):
    degree: str
    subject: str = ""
    specialization: str = ""
    major: str = ""
    minor: str = ""
    year: int | None = None
    percentage: float | None = None


class AdditionalQualification(BaseModel):
    type: str  # B.Ed, NET, SET, etc.
    subject: str = ""
    held: bool = True


class ExperienceProfile(BaseModel):
    total_years: float = 0
    teaching_years: float = 0
    industry_years: float = 0
    relevant_subject_years: float = 0


class QualificationProfile(BaseModel):
    education: list[EducationEntry] = Field(default_factory=list)
    additional: list[AdditionalQualification] = Field(default_factory=list)
    experience: ExperienceProfile = Field(default_factory=ExperienceProfile)


class VacancyRequirements(BaseModel):
    position: str | None = None
    subject: str | None = None
    minimum_degree: str | None = None  # bachelor | master | phd | ...
    accepted_degrees: list[str] = Field(default_factory=list)
    minimum_percentage: float | None = None
    net_required: bool | None = None  # True=mandatory, False=preferred/not, None=unknown
    set_required: bool | None = None
    net_preferred: bool = False
    set_preferred: bool = False
    bed_required: bool | None = None
    phd_required: bool | None = None
    experience_required_years: float | None = None
    experience_type: str | None = None  # teaching | any | industry
    raw_qualification_text: str = ""
    notes: list[str] = Field(default_factory=list)


class Vacancy(BaseModel):
    id: str
    institution: str
    institution_type: InstitutionType = "unknown"
    institution_sector: InstitutionSector = "unknown"
    position: str
    subject: str = ""
    location: str = ""
    deadline: str | None = None
    source_url: str | None = None
    official_source: bool = False
    description: str = ""
    requirements: VacancyRequirements = Field(default_factory=VacancyRequirements)


class MatchExplanationItem(BaseModel):
    status: Literal["ok", "warn", "fail", "info"]
    text: str


class MatchResult(BaseModel):
    vacancy_id: str
    score: int = Field(ge=0, le=100)
    category: MatchCategory
    recommendation: Recommendation
    subject_match_type: Literal["exact", "related", "none", "unknown"] = "unknown"
    summary: str
    why: list[MatchExplanationItem] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)
    disclaimer: str = (
        "This is a qualification relevance score, not legal eligibility. "
        "Verify the official recruitment notification before applying."
    )
    details: dict[str, Any] = Field(default_factory=dict)


class MatchRequest(BaseModel):
    profile: QualificationProfile
    vacancy: Vacancy


class BatchMatchRequest(BaseModel):
    profile: QualificationProfile
    vacancies: list[Vacancy]


class ExtractRequest(BaseModel):
    text: str
    position: str | None = None
    subject: str | None = None
    institution_type: InstitutionType = "unknown"


class ScrapeRequest(BaseModel):
    query: str = ""
    institution_types: list[InstitutionType] = Field(
        default_factory=lambda: ["school", "college", "university"]
    )
    institution_sectors: list[InstitutionSector] = Field(
        default_factory=lambda: ["government", "private"]
    )
    locations: list[str] = Field(default_factory=list)
    extra_sources: list[dict] = Field(default_factory=list)
