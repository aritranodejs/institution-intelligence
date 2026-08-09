"""Vacancy-specific qualification matching engine.

Produces a Qualification Relevance Score (0–100), category, explanation,
and recommendation. Never claims legal eligibility.
"""

from __future__ import annotations

from matching.degrees import (
    meets_minimum_level,
    parse_degree,
    degree_aliases_for_matching,
)
from matching.models import (
    MatchExplanationItem,
    MatchResult,
    QualificationProfile,
    Vacancy,
)
from matching.subjects import subject_relation


def _has_additional(profile: QualificationProfile, *types: str) -> bool:
    wanted = {t.lower().replace(".", "") for t in types}
    for item in profile.additional:
        if not item.held:
            continue
        key = item.type.lower().replace(".", "")
        if key in wanted or any(w in key for w in wanted):
            return True
    # Also check education list for B.Ed / M.Ed / PhD listed as degrees
    for edu in profile.education:
        level, _ = parse_degree(edu.degree)
        if "bed" in types and level == "bed":
            return True
        if "med" in types and level == "med":
            return True
        if "phd" in types and level == "phd":
            return True
    return False


def _best_percentage(profile: QualificationProfile, subject_hint: str | None) -> float | None:
    values: list[float] = []
    for edu in profile.education:
        if edu.percentage is None:
            continue
        if subject_hint:
            rel = subject_relation(edu.subject or edu.specialization, subject_hint)
            if rel in ("exact", "related"):
                values.append(edu.percentage)
                continue
        values.append(edu.percentage)
    return max(values) if values else None


def _user_subjects(profile: QualificationProfile) -> list[str]:
    subjects: list[str] = []
    for edu in profile.education:
        for field in (edu.subject, edu.specialization, edu.major, edu.minor):
            if field:
                subjects.append(field)
    for add in profile.additional:
        if add.held and add.subject:
            subjects.append(add.subject)
    return subjects


def _best_subject_relation(profile: QualificationProfile, required: str | None):
    if not required:
        return "unknown", None
    best = "unrelated"
    best_subject = None
    order = {"exact": 2, "related": 1, "unrelated": 0}
    for subj in _user_subjects(profile):
        rel = subject_relation(subj, required)
        if order[rel] > order[best]:
            best = rel
            best_subject = subj
    return best, best_subject


def _highest_degree_level(profile: QualificationProfile):
    best_level = "unknown"
    best_edu = None
    from matching.degrees import LEVEL_RANK

    for edu in profile.education:
        level, _ = parse_degree(edu.degree)
        if LEVEL_RANK.get(level, 0) >= LEVEL_RANK.get(best_level, 0):
            best_level = level
            best_edu = edu
    return best_level, best_edu


def _accepted_degree_hit(profile: QualificationProfile, accepted: list[str]) -> tuple[bool, str | None]:
    if not accepted:
        return False, None
    for edu in profile.education:
        user_aliases = degree_aliases_for_matching(edu.degree)
        user_subj = (edu.subject or edu.specialization or "").lower()
        for acc in accepted:
            acc_l = acc.lower()
            # degree token overlap
            for alias in user_aliases:
                if alias and alias in acc_l.replace(" ", ""):
                    # if accepted mentions a subject, check relation
                    # extract trailing subject-ish text
                    return True, edu.degree
            # full string contains degree name
            level, canonical = parse_degree(edu.degree)
            if canonical.lower().replace(".", "") in acc_l.replace(".", "").replace(" ", ""):
                return True, f"{edu.degree} {edu.subject}".strip()
            # MCA / M.Sc Computer Science style
            if edu.degree.lower().replace(".", "") in acc_l.replace(".", "").replace(" ", ""):
                return True, edu.degree
            # subject continuity inside accepted string
            if user_subj and user_subj in acc_l:
                level, _ = parse_degree(edu.degree)
                if level in ("master", "phd", "mphil", "med"):
                    return True, f"{edu.degree} ({edu.subject})"
    return False, None


def match_profile_to_vacancy(profile: QualificationProfile, vacancy: Vacancy) -> MatchResult:
    req = vacancy.requirements
    why: list[MatchExplanationItem] = []
    missing: list[str] = []
    score = 0
    hard_fail = False
    soft_gaps = 0
    # Preferred-only gaps warn the user but do not alone block a Strong Match
    preferred_gaps = 0

    vacancy_subject = req.subject or vacancy.subject
    institution_type = vacancy.institution_type

    # --- Subject ---
    subj_rel, matched_subj = _best_subject_relation(profile, vacancy_subject)
    if vacancy_subject:
        if subj_rel == "exact":
            score += 30
            why.append(
                MatchExplanationItem(
                    status="ok",
                    text=f"Subject match (exact): {matched_subj} ↔ {vacancy_subject}",
                )
            )
            subject_match_type = "exact"
        elif subj_rel == "related":
            score += 18
            soft_gaps += 1
            why.append(
                MatchExplanationItem(
                    status="warn",
                    text=f"Related subject match: {matched_subj} ↔ {vacancy_subject} (not identical)",
                )
            )
            subject_match_type = "related"
        else:
            hard_fail = True
            score += 0
            why.append(
                MatchExplanationItem(
                    status="fail",
                    text=f"Subject mismatch: required {vacancy_subject}",
                )
            )
            missing.append(f"Required subject is {vacancy_subject}")
            subject_match_type = "none"
    else:
        subject_match_type = "unknown"
        soft_gaps += 1
        why.append(
            MatchExplanationItem(
                status="info",
                text="Vacancy subject could not be determined from the source",
            )
        )

    # --- Degree level / accepted degrees ---
    user_level, best_edu = _highest_degree_level(profile)
    degree_ok = False

    if req.accepted_degrees:
        hit, label = _accepted_degree_hit(profile, req.accepted_degrees)
        if hit:
            score += 30
            degree_ok = True
            why.append(
                MatchExplanationItem(
                    status="ok",
                    text=f"Accepted degree match: {label}",
                )
            )
        else:
            # fall back to minimum degree level if stated
            if req.minimum_degree:
                min_level, _ = parse_degree(req.minimum_degree)
                if min_level == "unknown" and req.minimum_degree.lower() in (
                    "master",
                    "masters",
                    "bachelor",
                    "phd",
                ):
                    min_level = req.minimum_degree.lower().rstrip("s")  # type: ignore
                    if min_level == "master":
                        min_level = "master"
                if meets_minimum_level(user_level, min_level if min_level != "unknown" else "master"):
                    # level ok but not in accepted list
                    if subj_rel in ("exact", "related"):
                        score += 20
                        degree_ok = True
                        soft_gaps += 1
                        why.append(
                            MatchExplanationItem(
                                status="warn",
                                text=(
                                    f"Degree level ({user_level}) meets minimum, "
                                    "but exact accepted-degree list match is unclear"
                                ),
                            )
                        )
                    else:
                        soft_gaps += 1
                        why.append(
                            MatchExplanationItem(
                                status="warn",
                                text="Accepted degree list present; no clear user match",
                            )
                        )
                        missing.append("Accepted degree requirement unclear/unmet")
                else:
                    hard_fail = True
                    why.append(
                        MatchExplanationItem(
                            status="fail",
                            text=f"Minimum degree level not met (need {req.minimum_degree})",
                        )
                    )
                    missing.append(f"Minimum degree: {req.minimum_degree}")
            else:
                soft_gaps += 1
                why.append(
                    MatchExplanationItem(
                        status="warn",
                        text="Could not confirm accepted-degree match",
                    )
                )
                missing.append("Accepted degree requirement not clearly satisfied")
    elif req.minimum_degree:
        min_raw = req.minimum_degree
        min_level, _ = parse_degree(min_raw)
        if min_level == "unknown":
            low = min_raw.lower()
            if "master" in low:
                min_level = "master"
            elif "bachelor" in low:
                min_level = "bachelor"
            elif "phd" in low or "doctor" in low:
                min_level = "phd"
        if meets_minimum_level(user_level, min_level):
            score += 30
            degree_ok = True
            label = f"{best_edu.degree} {best_edu.subject}".strip() if best_edu else user_level
            why.append(
                MatchExplanationItem(
                    status="ok",
                    text=f"Degree level satisfied: {label} meets {min_raw}",
                )
            )
        else:
            hard_fail = True
            why.append(
                MatchExplanationItem(
                    status="fail",
                    text=f"Degree requirement not met (need {min_raw})",
                )
            )
            missing.append(f"Need {min_raw}")
    else:
        why.append(
            MatchExplanationItem(
                status="info",
                text="Minimum degree not explicitly stated in the vacancy text",
            )
        )

    # --- Specialization ---
    if vacancy_subject and best_edu:
        spec = best_edu.specialization or best_edu.major or best_edu.subject
        rel = subject_relation(spec, vacancy_subject)
        if rel == "exact":
            score += 15
            why.append(
                MatchExplanationItem(
                    status="ok",
                    text=f"Specialization/subject continuity: {spec}",
                )
            )
        elif rel == "related":
            score += 8
            why.append(
                MatchExplanationItem(
                    status="warn",
                    text=f"Related specialization: {spec}",
                )
            )
        else:
            why.append(
                MatchExplanationItem(
                    status="info",
                    text="Specialization does not strengthen the subject match",
                )
            )

    # --- Additional qualifications (NET/SET/B.Ed/PhD) ---
    add_score = 0

    # B.Ed — critical for many school roles
    if req.bed_required is True:
        if _has_additional(profile, "bed", "b.ed"):
            add_score += 5
            why.append(MatchExplanationItem(status="ok", text="B.Ed requirement appears satisfied"))
        else:
            soft_gaps += 1
            if institution_type == "school":
                soft_gaps += 1
            why.append(MatchExplanationItem(status="fail", text="B.Ed requirement not satisfied"))
            missing.append("B.Ed required")
    elif req.bed_required is False:
        pass

    # NET
    has_net = _has_additional(profile, "net", "ugcnet", "ugc net")
    has_set = _has_additional(profile, "set", "slet")
    if req.net_required is True:
        if has_net:
            add_score += 5
            why.append(MatchExplanationItem(status="ok", text="NET requirement appears satisfied"))
        else:
            soft_gaps += 1
            why.append(MatchExplanationItem(status="fail", text="NET requirement not satisfied"))
            missing.append("NET required — verify whether exemption applies")
    elif req.net_preferred:
        if has_net:
            add_score += 5
            why.append(MatchExplanationItem(status="ok", text="Preferred NET qualification held"))
        else:
            preferred_gaps += 1
            why.append(
                MatchExplanationItem(
                    status="warn",
                    text="NET preferred (not confirmed as mandatory)",
                )
            )

    if req.set_required is True:
        if has_set:
            add_score += 5
            why.append(MatchExplanationItem(status="ok", text="SET requirement appears satisfied"))
        else:
            soft_gaps += 1
            why.append(MatchExplanationItem(status="fail", text="SET requirement not satisfied"))
            missing.append("SET required")
    elif req.set_preferred:
        if has_set:
            add_score += 3
            why.append(MatchExplanationItem(status="ok", text="Preferred SET qualification held"))
        else:
            preferred_gaps += 1
            why.append(
                MatchExplanationItem(
                    status="warn",
                    text="SET preferred (not confirmed as mandatory)",
                )
            )

    if req.phd_required is True:
        if _has_additional(profile, "phd") or user_level == "phd":
            add_score += 5
            why.append(MatchExplanationItem(status="ok", text="PhD requirement appears satisfied"))
        else:
            soft_gaps += 1
            why.append(MatchExplanationItem(status="fail", text="PhD requirement not satisfied"))
            missing.append("PhD required")

    # Bonus if user holds extras that aren't required
    if has_net and req.net_required is not True and not req.net_preferred:
        add_score = min(add_score + 2, 10)
    score += min(add_score, 10)

    # --- Experience (teaching vs industry kept separate) ---
    exp = profile.experience
    if req.experience_required_years is not None:
        needed = req.experience_required_years
        exp_type = (req.experience_type or "teaching").lower()
        if exp_type == "teaching":
            have = exp.teaching_years
            label = "teaching"
        elif exp_type == "industry":
            have = exp.industry_years
            label = "industry"
        else:
            have = exp.total_years
            label = "total"
        if have >= needed:
            score += 10
            why.append(
                MatchExplanationItem(
                    status="ok",
                    text=f"{label.capitalize()} experience satisfied ({have}y ≥ {needed}y)",
                )
            )
        else:
            soft_gaps += 1
            why.append(
                MatchExplanationItem(
                    status="fail",
                    text=(
                        f"{label.capitalize()} experience short "
                        f"({have}y < {needed}y). "
                        "Industry experience is not treated as teaching experience."
                    ),
                )
            )
            missing.append(f"Need {needed}y {label} experience")
    else:
        if exp.total_years > 0:
            why.append(
                MatchExplanationItem(
                    status="info",
                    text=(
                        f"User experience on file: total {exp.total_years}y "
                        f"(teaching {exp.teaching_years}y, industry {exp.industry_years}y)"
                    ),
                )
            )

    # --- Percentage ---
    if req.minimum_percentage is not None:
        pct = _best_percentage(profile, vacancy_subject)
        if pct is None:
            soft_gaps += 1
            why.append(
                MatchExplanationItem(
                    status="warn",
                    text=f"Vacancy requires {req.minimum_percentage}%; user's percentage is unknown",
                )
            )
            missing.append(f"Percentage ≥ {req.minimum_percentage}% not confirmed")
        elif pct >= req.minimum_percentage:
            score += 5
            why.append(
                MatchExplanationItem(
                    status="ok",
                    text=f"Percentage requirement appears satisfied ({pct}% ≥ {req.minimum_percentage}%)",
                )
            )
        else:
            soft_gaps += 1
            why.append(
                MatchExplanationItem(
                    status="fail",
                    text=f"Percentage below stated minimum ({pct}% < {req.minimum_percentage}%)",
                )
            )
            missing.append(f"Need ≥ {req.minimum_percentage}%")

    score = max(0, min(100, score))

    # --- Category ---
    if hard_fail or (subj_rel == "unrelated" and vacancy_subject):
        category = "not_matched"
        recommendation = "low_qualification_match"
        summary = (
            "Not matched — clear mismatch between your qualifications "
            "and the stated vacancy requirements."
        )
        # Cap score on hard subject fail
        if subj_rel == "unrelated" and vacancy_subject:
            score = min(score, 25)
    elif soft_gaps > 0 or subject_match_type == "related" or not degree_ok:
        category = "possible"
        recommendation = "review_requirements"
        summary = (
            "Possible match — subject/degree appear relevant, but one or more "
            "requirements are missing, preferred, or unclear. "
            "Verify the official eligibility criteria."
        )
        score = min(score, 79) if score >= 80 else score
    else:
        category = "strong"
        recommendation = "recommended_to_check"
        summary = (
            "Your qualifications appear to match the stated requirements. "
            "Verify the official recruitment notification before applying."
        )
        if preferred_gaps:
            summary += " Some preferred (non-mandatory) items were not confirmed."
        score = max(score, 80)

    # School-specific: missing B.Ed with otherwise good match → possible
    if (
        institution_type == "school"
        and req.bed_required is True
        and not _has_additional(profile, "bed", "b.ed")
        and category != "not_matched"
    ):
        category = "possible"
        recommendation = "review_requirements"
        if score >= 80:
            score = 68

    return MatchResult(
        vacancy_id=vacancy.id,
        score=int(score),
        category=category,
        recommendation=recommendation,
        subject_match_type=subject_match_type,  # type: ignore[arg-type]
        summary=summary,
        why=why,
        missing=missing,
        details={
            "institution_type": institution_type,
            "degree_ok": degree_ok,
            "user_level": user_level,
        },
    )
