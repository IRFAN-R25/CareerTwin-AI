"""Deterministic, explainable Skill Gap Analysis Engine (Phase 4).

Compares a student's verified assessment profile and self-reported skills against any
of the 15 curated careers, strictly distinguishing verified weaknesses from unassessed
skills and framework-specific competencies.
"""

import re
from dataclasses import dataclass
from typing import Any, Literal

from app.data.career_catalog import CareerProfileEntry, CareerSkillRequirement
from app.data.question_models import CATEGORY_DEFINITIONS
from app.schemas.skill_gaps import LearningPriorityLevel, SkillGapClassification

SKILL_GAP_DISCLAIMER = (
    "Skill gap metrics reflect deterministic comparisons against curated domain diagnostics "
    "and career requirements. Unassessed and framework-specific skills are flagged as "
    "unverified rather than treated as weaknesses, and scores do not guarantee employment."
)

CLASSIFICATION_LABELS: dict[SkillGapClassification, str] = {
    "demonstrated_strength": "Demonstrated Strength",
    "developing_skill": "Developing Skill",
    "verified_skill_gap": "Verified Skill Gap",
    "self_reported_unverified": "Self-Reported (Unverified)",
    "unassessed": "Unassessed",
}

TOKEN_PATTERN = re.compile(r"[a-z0-9]+")


@dataclass(frozen=True)
class GapConfig:
    """Configurable thresholds for deterministic skill gap classification."""

    min_questions_for_certainty: int = 2
    verified_gap_threshold: float = 55.0
    framework_domain_progress_cap: float = 0.35


DEFAULT_GAP_CONFIG = GapConfig()


def _tokenize(text: str) -> set[str]:
    return {tok for tok in TOKEN_PATTERN.findall(text.lower()) if len(tok) >= 2}


def _matches_self_reported(self_skills: list[str], target_phrase: str) -> bool:
    t_low = target_phrase.lower()
    t_tokens = _tokenize(t_low)
    for skill in self_skills:
        s_low = skill.lower().strip()
        if not s_low:
            continue
        if s_low in t_low or t_low in s_low:
            return True
        s_tokens = _tokenize(s_low)
        if s_tokens and (s_tokens & t_tokens):
            return True
    return False


def _classify_requirement(
    req: CareerSkillRequirement,
    *,
    skill_map: dict[str, dict[str, Any]],
    self_reported_skills: list[str],
    config: GapConfig,
) -> dict[str, Any]:
    cat_slug = req.assessment_category
    cat_label = CATEGORY_DEFINITIONS[cat_slug].label if cat_slug else None
    cat_entry = skill_map.get(cat_slug) if cat_slug else None

    raw_domain_score: float | None = (
        float(cat_entry["proficiency_score"])
        if cat_entry and cat_entry.get("proficiency_score") is not None
        else None
    )
    answered = int(cat_entry.get("questions_answered", 0)) if cat_entry else 0
    is_self_reported = _matches_self_reported(self_reported_skills, req.skill)

    # 1. Framework-specific skills must NOT automatically inherit general domain mastery
    if req.is_framework_specific:
        if (
            raw_domain_score is not None
            and answered >= config.min_questions_for_certainty
            and raw_domain_score < config.verified_gap_threshold
        ):
            classification: SkillGapClassification = "verified_skill_gap"
            current_proficiency: float | None = raw_domain_score
            gap_points: float | None = round(
                max(0.0, req.required_proficiency - raw_domain_score), 1
            )
            uncertainty_flag = True
            evidence_note = (
                f"Foundational {cat_label} score ({raw_domain_score}% across {answered} items) "
                "is below baseline, blocking framework readiness."
            )
        elif is_self_reported:
            classification = "self_reported_unverified"
            current_proficiency = None
            gap_points = None
            uncertainty_flag = True
            if raw_domain_score is not None and answered > 0:
                evidence_note = (
                    f"Self-reported by student. General {cat_label} assessment "
                    f"({raw_domain_score}%) supports fundamentals only and does not "
                    "automatically verify framework-specific mastery."
                )
            else:
                evidence_note = (
                    f"Self-reported by student; no {cat_label} or framework-specific assessment "
                    "evidence collected yet."
                )
        else:
            classification = "unassessed"
            current_proficiency = None
            gap_points = None
            uncertainty_flag = True
            if raw_domain_score is not None and answered > 0:
                evidence_note = (
                    f"General {cat_label} score ({raw_domain_score}%) provides foundational "
                    "context only; framework-specific proficiency remains unverified rather "
                    "than weak."
                )
            else:
                evidence_note = (
                    "Not yet assessed; treated as unknown rather than a confirmed weakness."
                )

        relevant_reassessment = (
            f"{cat_label} (Foundational check) + Practical framework exercise"
            if cat_label
            else "Practical framework exercise"
        )
        return {
            "skill": req.skill,
            "weight": req.weight,
            "tier": req.tier,
            "classification": classification,
            "classification_label": CLASSIFICATION_LABELS[classification],
            "current_proficiency": current_proficiency,
            "target_proficiency": req.required_proficiency,
            "gap_points": gap_points,
            "domain_context_score": raw_domain_score,
            "is_framework_specific": True,
            "assessment_category": cat_slug,
            "assessment_category_label": cat_label,
            "questions_answered": answered,
            "uncertainty_flag": uncertainty_flag,
            "prerequisites": list(req.prerequisites),
            "why_it_matters": req.why_it_matters,
            "evidence_note": evidence_note,
            "recommended_action": req.recommended_action,
            "practical_exercise": req.practical_exercise,
            "relevant_reassessment": relevant_reassessment,
        }

    # 2. General domain-mapped skill with no assessment evidence yet
    if raw_domain_score is None or answered == 0:
        classification = "self_reported_unverified" if is_self_reported else "unassessed"
        evidence_note = (
            f"Self-reported by student; take {cat_label} assessment to verify proficiency."
            if is_self_reported
            else f"No {cat_label} assessment completed yet; treated as unknown, not weak."
        )
        return {
            "skill": req.skill,
            "weight": req.weight,
            "tier": req.tier,
            "classification": classification,
            "classification_label": CLASSIFICATION_LABELS[classification],
            "current_proficiency": None,
            "target_proficiency": req.required_proficiency,
            "gap_points": None,
            "domain_context_score": None,
            "is_framework_specific": False,
            "assessment_category": cat_slug,
            "assessment_category_label": cat_label,
            "questions_answered": 0,
            "uncertainty_flag": True,
            "prerequisites": list(req.prerequisites),
            "why_it_matters": req.why_it_matters,
            "evidence_note": evidence_note,
            "recommended_action": (
                f"Complete the {cat_label} assessment first to establish a verified baseline."
                if cat_label
                else req.recommended_action
            ),
            "practical_exercise": req.practical_exercise,
            "relevant_reassessment": cat_label,
        }

    # 3. Short assessment (< min_questions_for_certainty) -> prevent overconfidence
    if answered < config.min_questions_for_certainty:
        classification = "developing_skill"
        gap_points = round(max(0.0, req.required_proficiency - raw_domain_score), 1)
        return {
            "skill": req.skill,
            "weight": req.weight,
            "tier": req.tier,
            "classification": classification,
            "classification_label": CLASSIFICATION_LABELS[classification],
            "current_proficiency": raw_domain_score,
            "target_proficiency": req.required_proficiency,
            "gap_points": gap_points,
            "domain_context_score": raw_domain_score,
            "is_framework_specific": False,
            "assessment_category": cat_slug,
            "assessment_category_label": cat_label,
            "questions_answered": answered,
            "uncertainty_flag": True,
            "prerequisites": list(req.prerequisites),
            "why_it_matters": req.why_it_matters,
            "evidence_note": (
                f"Preliminary {cat_label} score ({raw_domain_score}% from {answered} item); "
                "insufficient evidence to confirm strength or gap—complete a full assessment."
            ),
            "recommended_action": (
                f"Retake {cat_label} (5 questions) to confirm mastery before advancing."
            ),
            "practical_exercise": req.practical_exercise,
            "relevant_reassessment": cat_label,
        }

    # 4. Sufficient assessment evidence (>= min_questions_for_certainty)
    gap_points = round(max(0.0, req.required_proficiency - raw_domain_score), 1)
    if raw_domain_score >= req.required_proficiency:
        classification = "demonstrated_strength"
        evidence_note = (
            f"Verified by {cat_label} assessment ({raw_domain_score}% across {answered} items), "
            f"meeting the {req.required_proficiency}% target."
        )
    elif raw_domain_score >= config.verified_gap_threshold:
        classification = "developing_skill"
        evidence_note = (
            f"Verified {cat_label} score ({raw_domain_score}% across {answered} items) shows "
            f"progress, {gap_points} points below the {req.required_proficiency}% target."
        )
    else:
        classification = "verified_skill_gap"
        evidence_note = (
            f"Verified {cat_label} score ({raw_domain_score}% across {answered} items) is "
            f"{gap_points} points below the {req.required_proficiency}% role requirement."
        )

    return {
        "skill": req.skill,
        "weight": req.weight,
        "tier": req.tier,
        "classification": classification,
        "classification_label": CLASSIFICATION_LABELS[classification],
        "current_proficiency": raw_domain_score,
        "target_proficiency": req.required_proficiency,
        "gap_points": gap_points,
        "domain_context_score": raw_domain_score,
        "is_framework_specific": False,
        "assessment_category": cat_slug,
        "assessment_category_label": cat_label,
        "questions_answered": answered,
        "uncertainty_flag": False,
        "prerequisites": list(req.prerequisites),
        "why_it_matters": req.why_it_matters,
        "evidence_note": evidence_note,
        "recommended_action": req.recommended_action,
        "practical_exercise": req.practical_exercise,
        "relevant_reassessment": cat_label,
    }


def _compute_priority_and_prerequisites(
    classified_skills: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    by_name = {item["skill"]: item for item in classified_skills}
    missing_prereqs_map: dict[str, dict[str, Any]] = {}

    severity_base: dict[SkillGapClassification, float] = {
        "verified_skill_gap": 1.0,
        "developing_skill": 0.65,
        "unassessed": 0.48,
        "self_reported_unverified": 0.45,
        "demonstrated_strength": 0.08,
    }
    tier_boost: dict[str, float] = {
        "foundational": 14.0,
        "core": 6.0,
        "advanced": 0.0,
    }

    for item in classified_skills:
        blocked = False
        for prereq_name in item["prerequisites"]:
            prereq_item = by_name.get(prereq_name)
            if not prereq_item:
                continue
            p_cls = prereq_item["classification"]
            if p_cls != "demonstrated_strength":
                blocked = True
                if p_cls == "verified_skill_gap":
                    p_status: Literal["verified_gap", "unverified", "partially_met"] = (
                        "verified_gap"
                    )
                elif p_cls == "developing_skill":
                    p_status = "partially_met"
                else:
                    p_status = "unverified"

                entry = missing_prereqs_map.setdefault(
                    prereq_name,
                    {
                        "prerequisite": prereq_name,
                        "status": p_status,
                        "impacted_skills": [],
                        "reason": (
                            f"{prereq_name} is currently '{CLASSIFICATION_LABELS[p_cls]}' "
                            "and is a prerequisite for downstream career skills."
                        ),
                    },
                )
                entry["impacted_skills"].append(item["skill"])

        item["prerequisite_blocked"] = blocked
        cls_val: SkillGapClassification = item["classification"]
        base_points = float(item["weight"]) * 100.0 * severity_base[cls_val]
        if cls_val != "demonstrated_strength":
            base_points += tier_boost.get(str(item["tier"]), 0.0)
            if blocked:
                base_points += 8.0
        priority_score = round(min(100.0, base_points), 1)
        item["priority_score"] = priority_score

        if cls_val == "demonstrated_strength":
            prio: LearningPriorityLevel = "low"
        elif cls_val == "verified_skill_gap" or priority_score >= 28.0:
            prio = "high"
        elif (
            priority_score >= 16.0
            or cls_val in ("developing_skill", "unassessed", "self_reported_unverified")
        ):
            prio = "medium"
        else:
            prio = "low"

        item["priority"] = prio

    return classified_skills, list(missing_prereqs_map.values())


def evaluate_career_skill_gap(
    career: CareerProfileEntry,
    *,
    profile: dict[str, Any] | None,
    skill_profile: dict[str, Any],
    config: GapConfig = DEFAULT_GAP_CONFIG,
) -> dict[str, Any]:
    """Perform authoritative Phase 4 skill gap analysis for one career path."""
    skills_list = skill_profile.get("skills", [])
    skill_map: dict[str, dict[str, Any]] = {
        str(item["category"]): item
        for item in skills_list
        if isinstance(item, dict) and "category" in item
    }
    self_reported_skills: list[str] = (
        list(profile.get("self_reported_skills", [])) if profile else []
    )
    daily_minutes = int(profile.get("daily_learning_minutes", 60)) if profile else 60

    raw_items = [
        _classify_requirement(
            req,
            skill_map=skill_map,
            self_reported_skills=self_reported_skills,
            config=config,
        )
        for req in career.required_technical_skills
    ]
    classified_items, missing_prerequisites = _compute_priority_and_prerequisites(raw_items)

    # Evidence coverage & career preparation progress
    verified_weight = 0.0
    preparation_sum = 0.0
    total_weight = sum(float(item["weight"]) for item in classified_items) or 1.0

    for item in classified_items:
        w = float(item["weight"])
        answered = int(item["questions_answered"])
        target = float(item["target_proficiency"])
        domain_score = item["domain_context_score"]

        if item["is_framework_specific"]:
            # Domain assessment gives partial foundational evidence (capped) but not framework proof
            if domain_score is not None and answered >= config.min_questions_for_certainty:
                verified_weight += w * 0.4
                ratio = min(1.0, float(domain_score) / target)
                preparation_sum += w * ratio * config.framework_domain_progress_cap
        elif item["current_proficiency"] is not None and answered > 0:
            certainty = (
                1.0 if answered >= config.min_questions_for_certainty else 0.5
            )
            verified_weight += w * certainty
            ratio = min(1.0, float(item["current_proficiency"]) / target)
            preparation_sum += w * ratio * certainty

    evidence_coverage = round(min(100.0, (verified_weight / total_weight) * 100.0), 1)
    preparation_progress = round(min(100.0, (preparation_sum / total_weight) * 100.0), 1)

    if evidence_coverage >= 60.0:
        evidence_sufficiency: Literal["insufficient", "partial", "strong"] = "strong"
    elif evidence_coverage >= 25.0:
        evidence_sufficiency = "partial"
    else:
        evidence_sufficiency = "insufficient"

    counts: dict[str, int] = {key: 0 for key in CLASSIFICATION_LABELS}
    for item in classified_items:
        cls_key = str(item["classification"])
        counts[cls_key] = counts.get(cls_key, 0) + 1

    # Ordered actionable priorities (excluding confirmed strengths unless everything is strong)
    priority_candidates = [
        item for item in classified_items if item["classification"] != "demonstrated_strength"
    ]
    priority_candidates.sort(
        key=lambda x: (
            {"high": 0, "medium": 1, "low": 2}[str(x["priority"])],
            0 if x["tier"] == "foundational" else (1 if x["tier"] == "core" else 2),
            -float(x["priority_score"]),
        )
    )

    learning_priorities: list[dict[str, Any]] = []
    for idx, item in enumerate(priority_candidates, start=1):
        rationale_parts = [item["evidence_note"]]
        if item["prerequisite_blocked"]:
            rationale_parts.append(
                f"Blocked until prerequisite(s) complete: {', '.join(item['prerequisites'])}."
            )
        learning_priorities.append(
            {
                "rank": idx,
                "skill": item["skill"],
                "priority": item["priority"],
                "priority_score": item["priority_score"],
                "classification": item["classification"],
                "target_proficiency": item["target_proficiency"],
                "current_proficiency": item["current_proficiency"],
                "recommended_action": item["recommended_action"],
                "practical_exercise": item["practical_exercise"],
                "relevant_reassessment": item["relevant_reassessment"],
                "rationale": " ".join(rationale_parts),
            }
        )

    # Collect recommended next assessments for unassessed/uncertain categories
    next_assessments: list[str] = []
    for item in classified_items:
        cat_label = item.get("assessment_category_label")
        if cat_label and (
            item["classification"] in ("unassessed", "self_reported_unverified")
            or item["uncertainty_flag"]
        ):
            if not item["is_framework_specific"] or int(item["questions_answered"]) == 0:
                if cat_label not in next_assessments:
                    next_assessments.append(str(cat_label))

    # Also check career foundational prerequisites against profile
    for prereq_text in career.foundational_prerequisites:
        if (
            profile is not None
            and not _matches_self_reported(self_reported_skills, prereq_text)
            and counts["demonstrated_strength"] == 0
        ):
            missing_prerequisites.append(
                {
                    "prerequisite": prereq_text,
                    "status": "unverified",
                    "impacted_skills": [career.title],
                    "reason": (
                        "Listed in career foundational prerequisites and not yet confirmed "
                        "in self-reported skills or verified assessments."
                    ),
                }
            )

    uncertainty_notes: list[str] = [
        (
            f"Assessment evidence covers {evidence_coverage}% of weighted technical skills "
            f"for {career.title}."
        ),
    ]
    if counts["unassessed"] > 0 or counts["self_reported_unverified"] > 0:
        unverified_total = counts["unassessed"] + counts["self_reported_unverified"]
        uncertainty_notes.append(
            f"{unverified_total} skill requirement(s) lack verified assessment evidence and "
            "are treated as unknown rather than confirmed weaknesses."
        )
    if any(item["is_framework_specific"] for item in classified_items):
        uncertainty_notes.append(
            "Framework-specific skills (e.g., React, FastAPI, Flutter) are never assumed from "
            "general domain assessment scores alone."
        )

    ordered_categories: list[str] = []
    foundational_first: list[str] = []
    for p_item in learning_priorities:
        skill_obj = next(s for s in classified_items if s["skill"] == p_item["skill"])
        cat_slug = skill_obj.get("assessment_category")
        if cat_slug and cat_slug not in ordered_categories:
            ordered_categories.append(str(cat_slug))
        if skill_obj["tier"] == "foundational":
            foundational_first.append(str(skill_obj["skill"]))

    return {
        "career_id": career.id,
        "career_title": career.title,
        "domain": career.domain,
        "assessment_evidence_coverage": evidence_coverage,
        "career_preparation_progress": preparation_progress,
        "evidence_sufficiency": evidence_sufficiency,
        "counts_by_classification": counts,
        "skills": classified_items,
        "missing_prerequisites": missing_prerequisites,
        "learning_priorities": learning_priorities,
        "recommended_next_assessments": next_assessments,
        "evidence_and_uncertainty_notes": uncertainty_notes,
        "roadmap_handoff": {
            "target_career_id": career.id,
            "target_career_title": career.title,
            "daily_learning_minutes": daily_minutes,
            "ordered_focus_categories": ordered_categories,
            "foundational_first_skills": foundational_first,
            "assessments_needed_first": next_assessments,
        },
        "disclaimer": SKILL_GAP_DISCLAIMER,
    }
