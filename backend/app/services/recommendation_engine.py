"""Explainable hybrid career recommendation engine (Phase 3).

Combines Phase 2 assessment-verified skill scores with Phase 3 student interests,
preferred job roles, self-reported skills, and prerequisite coverage using transparent,
configurable weights. Clearly distinguishes deterministic rule-based alignment from
job readiness or trained ML predictions.
"""

import re
from dataclasses import dataclass
from typing import Any, Literal

from app.data.career_catalog import CAREER_CATALOG, CareerProfileEntry
from app.data.question_models import CATEGORY_DEFINITIONS, DifficultyLevel

RECOMMENDATION_DISCLAIMER = (
    "Alignment scores reflect deterministic rule-based compatibility across your "
    "verified assessments, interests, and self-reported profile. They are learning "
    "guidance—not employability guarantees or job placement probabilities."
)

TOKEN_PATTERN = re.compile(r"[a-z0-9]+")


@dataclass(frozen=True)
class RecommendationWeights:
    """Configurable, normalized scoring weights summing to 1.0."""

    assessment: float = 0.40
    interest: float = 0.25
    preference: float = 0.15
    experience: float = 0.10
    prerequisite: float = 0.10

    def as_dict(self) -> dict[str, float]:
        """Serialize weights for transparent API breakdown responses."""
        return {
            "assessment": self.assessment,
            "interest": self.interest,
            "preference": self.preference,
            "experience": self.experience,
            "prerequisite": self.prerequisite,
        }


DEFAULT_WEIGHTS = RecommendationWeights()


def _tokenize(text: str) -> set[str]:
    return {tok for tok in TOKEN_PATTERN.findall(text.lower()) if len(tok) >= 2}


def _phrase_match_score(user_phrases: list[str], target_texts: list[str]) -> float:
    """Compute normalized 0..100 overlap between user phrases and career descriptors."""
    if not user_phrases:
        return 0.0

    target_lower = [t.lower() for t in target_texts]
    target_tokens: set[str] = set()
    for text in target_lower:
        target_tokens.update(_tokenize(text))

    matched_score = 0.0
    for phrase in user_phrases:
        p_low = phrase.lower().strip()
        if not p_low:
            continue
        if any(p_low in t or t in p_low for t in target_lower):
            matched_score += 1.0
            continue
        p_tokens = _tokenize(p_low)
        if p_tokens and (p_tokens & target_tokens):
            overlap_ratio = len(p_tokens & target_tokens) / len(p_tokens)
            matched_score += min(1.0, overlap_ratio)

    return round(min(100.0, (matched_score / max(1, min(len(user_phrases), 2))) * 100.0), 1)


def _skill_text_matches(self_skills: list[str], requirement_text: str) -> bool:
    req_low = requirement_text.lower()
    req_tokens = _tokenize(req_low)
    for skill in self_skills:
        s_low = skill.lower().strip()
        if not s_low:
            continue
        if s_low in req_low or req_low in s_low:
            return True
        s_tokens = _tokenize(s_low)
        if s_tokens and (s_tokens & req_tokens):
            return True
    return False


def _compute_assessment_alignment(
    career: CareerProfileEntry,
    skill_map: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    assessed_weight = 0.0
    weighted_sum = 0.0
    relevant_answered = 0
    verified_matched: list[str] = []
    missing_skills: list[str] = []
    unassessed_skills: list[str] = []
    next_assessments: list[str] = []
    seen_next_cats: set[str] = set()

    for req in career.required_technical_skills:
        cat_slug = req.assessment_category
        entry = skill_map.get(cat_slug) if cat_slug else None
        proficiency = entry.get("proficiency_score") if entry else None
        answered = int(entry.get("questions_answered", 0)) if entry else 0

        if proficiency is not None and answered > 0:
            score_val = float(proficiency)
            assessed_weight += req.weight
            weighted_sum += req.weight * score_val
            relevant_answered += answered
            if score_val >= 70.0:
                verified_matched.append(req.skill)
            elif score_val < 60.0:
                cat_label = CATEGORY_DEFINITIONS[cat_slug].label if cat_slug else req.skill
                missing_skills.append(f"{req.skill} ({cat_label}: {score_val}%)")
        else:
            unassessed_skills.append(req.skill)
            if cat_slug and cat_slug not in seen_next_cats:
                seen_next_cats.add(cat_slug)
                next_assessments.append(CATEGORY_DEFINITIONS[cat_slug].label)

    # Also suggest preferred assessment categories if unassessed
    for pref_cat in career.preferred_assessment_categories:
        entry = skill_map.get(pref_cat)
        if (not entry or entry.get("proficiency_score") is None) and pref_cat not in seen_next_cats:
            seen_next_cats.add(pref_cat)
            next_assessments.append(CATEGORY_DEFINITIONS[pref_cat].label)

    evidence_coverage = round(min(100.0, assessed_weight * 100.0), 1)

    if assessed_weight <= 0.0 or relevant_answered == 0:
        return {
            "assessment_alignment": 0.0,
            "evidence_coverage": 0.0,
            "evidence_status": "insufficient",
            "verified_matched": verified_matched,
            "missing_skills": missing_skills,
            "unassessed_skills": unassessed_skills,
            "next_assessments": next_assessments,
            "observed_avg": None,
            "relevant_answered": 0,
        }

    observed_avg = weighted_sum / assessed_weight
    question_confidence = min(1.0, relevant_answered / 5.0)
    coverage_confidence = min(1.0, assessed_weight / 0.65)
    confidence = 0.55 * question_confidence + 0.45 * coverage_confidence

    # Bayesian shrinkage toward neutral 50% prevents overconfidence on short tests
    dampened_score = round(confidence * observed_avg + (1.0 - confidence) * 50.0, 1)

    if evidence_coverage >= 60.0 and relevant_answered >= 5:
        evidence_status: Literal["insufficient", "partial", "strong"] = "strong"
    elif evidence_coverage >= 25.0 and relevant_answered >= 2:
        evidence_status = "partial"
    else:
        evidence_status = "insufficient"

    return {
        "assessment_alignment": dampened_score,
        "evidence_coverage": evidence_coverage,
        "evidence_status": evidence_status,
        "verified_matched": verified_matched,
        "missing_skills": missing_skills,
        "unassessed_skills": unassessed_skills,
        "next_assessments": next_assessments,
        "observed_avg": round(observed_avg, 1),
        "relevant_answered": relevant_answered,
    }


def _compute_preference_alignment(
    career: CareerProfileEntry,
    preferred_roles: list[str],
) -> float:
    if not preferred_roles:
        return 0.0

    best = 0.0
    title_low = career.title.lower()
    domain_low = career.domain.lower()
    for role in preferred_roles:
        r_low = role.lower().strip()
        if not r_low:
            continue
        if r_low == career.id or r_low == title_low or title_low in r_low or r_low in title_low:
            return 100.0
        if domain_low in r_low or r_low in domain_low:
            best = max(best, 55.0)
        elif _tokenize(r_low) & _tokenize(title_low):
            best = max(best, 65.0)
    return best


def _compute_experience_alignment(
    career: CareerProfileEntry,
    self_reported_skills: list[str],
    experience_level: DifficultyLevel,
    *,
    profile_configured: bool,
) -> tuple[float, list[str]]:
    if not profile_configured:
        return 0.0, []

    matched_reqs: list[str] = []
    matched_weight = 0.0
    for req in career.required_technical_skills:
        if _skill_text_matches(self_reported_skills, req.skill):
            matched_reqs.append(req.skill)
            matched_weight += req.weight

    skill_overlap_score = min(100.0, matched_weight * 100.0)
    exp_base = {"beginner": 45.0, "intermediate": 75.0, "advanced": 100.0}[experience_level]
    combined = round(0.75 * skill_overlap_score + 0.25 * exp_base, 1)
    return combined, matched_reqs


def _compute_prerequisite_alignment(
    career: CareerProfileEntry,
    skill_map: dict[str, dict[str, Any]],
    self_reported_skills: list[str],
    department: str,
    *,
    profile_configured: bool,
) -> float:
    prereqs = career.foundational_prerequisites
    if not prereqs:
        return 0.0

    verified_cats_passed = sum(
        1
        for cat in career.preferred_assessment_categories
        if (skill_map.get(cat) or {}).get("proficiency_score") is not None
        and float((skill_map.get(cat) or {}).get("proficiency_score", 0.0)) >= 55.0
    )

    if not profile_configured and verified_cats_passed == 0:
        return 0.0

    hits = 0.0
    dept_tokens = _tokenize(department)
    for prereq in prereqs:
        if _skill_text_matches(self_reported_skills, prereq):
            hits += 1.0
        elif dept_tokens and (dept_tokens & _tokenize(prereq)):
            hits += 0.5
        elif verified_cats_passed > 0:
            hits += 0.6

    return round(min(100.0, (hits / len(prereqs)) * 100.0), 1)


def _build_readiness_note(
    evidence_status: Literal["insufficient", "partial", "strong"],
    alignment_score: float,
) -> str:
    if evidence_status == "insufficient":
        return (
            "Early directional alignment only — limited or no relevant assessment evidence yet. "
            "Complete the suggested assessments before treating this as technical readiness."
        )
    if evidence_status == "partial":
        return (
            "Partial diagnostic alignment — some required domains are verified while unassessed "
            "areas remain unknown rather than weak."
        )
    if alignment_score >= 70.0:
        return (
            "Strong diagnostic alignment on evaluated fundamentals. Practical project work and "
            "interview prep are still required for job readiness."
        )
    return (
        "Evaluated alignment shows foundational gaps to address before targeting this role "
        "in applications."
    )


def score_career_for_student(
    career: CareerProfileEntry,
    *,
    profile: dict[str, Any] | None,
    skill_profile: dict[str, Any],
    weights: RecommendationWeights = DEFAULT_WEIGHTS,
) -> dict[str, Any]:
    """Evaluate a single career transparently against student profile and assessments."""
    skills_list = skill_profile.get("skills", [])
    skill_map: dict[str, dict[str, Any]] = {
        str(item["category"]): item
        for item in skills_list
        if isinstance(item, dict) and "category" in item
    }

    profile_configured = bool(profile)
    career_interests: list[str] = list(profile.get("career_interests", [])) if profile else []
    preferred_roles: list[str] = list(profile.get("preferred_roles", [])) if profile else []
    self_skills: list[str] = list(profile.get("self_reported_skills", [])) if profile else []
    department = str(profile.get("department", "")) if profile else ""
    exp_level: DifficultyLevel = (
        profile.get("experience_level", "beginner") if profile else "beginner"
    )

    assess_info = _compute_assessment_alignment(career, skill_map)
    interest_score = _phrase_match_score(
        career_interests,
        [career.title, career.domain, *career.interest_tags],
    )
    preference_score = _compute_preference_alignment(career, preferred_roles)
    experience_score, self_matched = _compute_experience_alignment(
        career,
        self_skills,
        exp_level,
        profile_configured=profile_configured,
    )
    prerequisite_score = _compute_prerequisite_alignment(
        career,
        skill_map,
        self_skills,
        department,
        profile_configured=profile_configured,
    )

    composite = round(
        weights.assessment * float(assess_info["assessment_alignment"])
        + weights.interest * interest_score
        + weights.preference * preference_score
        + weights.experience * experience_score
        + weights.prerequisite * prerequisite_score,
        1,
    )

    reasons: list[str] = []
    if assess_info["observed_avg"] is not None:
        reasons.append(
            f"Assessment evidence covers {assess_info['evidence_coverage']}% of weighted "
            f"technical skills ({assess_info['observed_avg']}% observed average across "
            f"{assess_info['relevant_answered']} answered question(s); confidence-adjusted to "
            f"{assess_info['assessment_alignment']}%)."
        )
    else:
        reasons.append(
            "No relevant Phase 2 skill assessments completed yet; unassessed skills are treated "
            "as unknown rather than weak."
        )

    if interest_score > 0:
        reasons.append(
            f"Interest alignment ({interest_score}%) matches your stated focus areas in "
            f"{career.domain}."
        )
    if preference_score >= 55.0:
        reasons.append(
            f"Preferred role alignment ({preference_score}%) reflects your target job preferences."
        )
    if self_matched:
        reasons.append(
            f"Self-reported skills overlap with: {', '.join(self_matched[:3])} "
            "(distinct from assessment-verified mastery)."
        )
    if assess_info["next_assessments"]:
        reasons.append(
            "Take "
            + ", ".join(assess_info["next_assessments"][:2])
            + " to verify unknown skill requirements."
        )

    return {
        "career_id": career.id,
        "title": career.title,
        "domain": career.domain,
        "description": career.description,
        "alignment_score": composite,
        "evidence_coverage": float(assess_info["evidence_coverage"]),
        "evidence_status": assess_info["evidence_status"],
        "readiness_note": _build_readiness_note(assess_info["evidence_status"], composite),
        "score_breakdown": {
            "assessment_alignment": float(assess_info["assessment_alignment"]),
            "interest_alignment": interest_score,
            "preference_alignment": preference_score,
            "experience_alignment": experience_score,
            "prerequisite_alignment": prerequisite_score,
            "weights_used": weights.as_dict(),
        },
        "verified_matched_skills": assess_info["verified_matched"],
        "self_reported_matched_skills": self_matched,
        "unassessed_skills": assess_info["unassessed_skills"],
        "missing_skills": assess_info["missing_skills"],
        "recommended_next_assessments": assess_info["next_assessments"],
        "explanation_reasons": reasons,
        "ai_personalized_explanation": None,
    }


def generate_ranked_recommendations(
    *,
    profile: dict[str, Any] | None,
    skill_profile: dict[str, Any],
    saved_career_ids: set[str],
    weights: RecommendationWeights = DEFAULT_WEIGHTS,
) -> list[dict[str, Any]]:
    """Rank all 15 curated careers deterministically and attach saved status."""
    scored = [
        score_career_for_student(
            career,
            profile=profile,
            skill_profile=skill_profile,
            weights=weights,
        )
        for career in CAREER_CATALOG
    ]
    scored.sort(
        key=lambda item: (
            -float(item["alignment_score"]),
            -float(item["evidence_coverage"]),
            str(item["title"]),
        )
    )
    for idx, item in enumerate(scored, start=1):
        item["rank"] = idx
        item["is_saved"] = item["career_id"] in saved_career_ids
    return scored
