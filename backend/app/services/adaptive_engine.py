"""Deterministic, rule-based adaptive skill assessment engine (Phase 2).

Note: This engine uses explicit, auditable pedagogical rules rather than a trained ML
model or LLM. Optional LLM explanations may layer onto AIProviderPort in Phase 3+.
"""

from dataclasses import dataclass
from typing import Literal

from app.data.question_bank import (
    ASSESSMENTS_BY_ID,
    CATEGORY_DEFINITIONS,
    QUESTIONS_BY_ID,
    get_questions_for_assessment,
)
from app.data.question_models import CategorySlug, DifficultyLevel, QuestionItem

DIFFICULTY_ORDER: tuple[DifficultyLevel, ...] = ("beginner", "intermediate", "advanced")

DIFFICULTY_WEIGHTS: dict[DifficultyLevel, float] = {
    "beginner": 1.0,
    "intermediate": 1.5,
    "advanced": 2.0,
}

ASSESSMENT_DISCLAIMER = (
    "Scores are calculated by a deterministic rule-based diagnostic over curated sample "
    "questions. They highlight current strengths and study priorities and are not a "
    "guarantee of employability or job placement."
)


@dataclass(frozen=True)
class AdaptiveTransition:
    """Result of applying adaptive difficulty rules after a single response."""

    previous_difficulty: DifficultyLevel
    next_difficulty: DifficultyLevel
    difficulty_changed: bool
    consecutive_correct: int
    consecutive_struggle: int
    reason: str


@dataclass(frozen=True)
class RecordedAnswerRecord:
    """Authoritative server-side record of a submitted or skipped answer."""

    question_id: str
    category: CategorySlug
    difficulty: DifficultyLevel
    selected_index: int | None
    skipped: bool
    is_correct: bool
    question_order: int


def step_difficulty(
    current_difficulty: DifficultyLevel,
    consecutive_correct: int,
    consecutive_struggle: int,
    *,
    is_correct: bool,
    skipped: bool,
) -> AdaptiveTransition:
    """Adjust assessment difficulty using deterministic 2-up / 2-down progression rules."""
    idx = DIFFICULTY_ORDER.index(current_difficulty)

    if is_correct:
        next_correct = consecutive_correct + 1
        next_struggle = 0
        if next_correct >= 2 and idx < len(DIFFICULTY_ORDER) - 1:
            next_diff = DIFFICULTY_ORDER[idx + 1]
            return AdaptiveTransition(
                previous_difficulty=current_difficulty,
                next_difficulty=next_diff,
                difficulty_changed=True,
                consecutive_correct=0,
                consecutive_struggle=0,
                reason=(
                    f"Increased difficulty from {current_difficulty} to {next_diff} "
                    "after 2 consecutive correct answers."
                ),
            )
        if current_difficulty == "advanced" and next_correct >= 2:
            return AdaptiveTransition(
                previous_difficulty=current_difficulty,
                next_difficulty=current_difficulty,
                difficulty_changed=False,
                consecutive_correct=next_correct,
                consecutive_struggle=0,
                reason="Maintained advanced difficulty due to sustained strong performance.",
            )
        return AdaptiveTransition(
            previous_difficulty=current_difficulty,
            next_difficulty=current_difficulty,
            difficulty_changed=False,
            consecutive_correct=next_correct,
            consecutive_struggle=0,
            reason="Maintained current difficulty while confirming consistent understanding.",
        )

    next_correct = 0
    next_struggle = consecutive_struggle + 1
    outcome_label = "skipped or incorrect" if skipped else "incorrect"

    if next_struggle >= 2 and idx > 0:
        next_diff = DIFFICULTY_ORDER[idx - 1]
        return AdaptiveTransition(
            previous_difficulty=current_difficulty,
            next_difficulty=next_diff,
            difficulty_changed=True,
            consecutive_correct=0,
            consecutive_struggle=0,
            reason=(
                f"Reduced difficulty from {current_difficulty} to {next_diff} "
                f"after 2 consecutive {outcome_label} responses."
            ),
        )
    if current_difficulty == "beginner" and next_struggle >= 2:
        return AdaptiveTransition(
            previous_difficulty=current_difficulty,
            next_difficulty=current_difficulty,
            difficulty_changed=False,
            consecutive_correct=0,
            consecutive_struggle=next_struggle,
            reason="Maintained beginner difficulty to reinforce foundational concepts.",
        )
    return AdaptiveTransition(
        previous_difficulty=current_difficulty,
        next_difficulty=current_difficulty,
        difficulty_changed=False,
        consecutive_correct=0,
        consecutive_struggle=next_struggle,
        reason="Maintained current difficulty; monitoring next response before adjusting.",
    )


def _difficulty_fallback_order(target: DifficultyLevel) -> list[DifficultyLevel]:
    if target == "beginner":
        return ["beginner", "intermediate", "advanced"]
    if target == "intermediate":
        return ["intermediate", "beginner", "advanced"]
    return ["advanced", "intermediate", "beginner"]


def select_next_question(
    assessment_id: str,
    target_difficulty: DifficultyLevel,
    asked_question_ids: list[str],
) -> QuestionItem | None:
    """Select the next unasked question matching target difficulty and coverage rules."""
    assessment = ASSESSMENTS_BY_ID[assessment_id]
    asked_set = set(asked_question_ids)
    eligible = [q for q in get_questions_for_assessment(assessment_id) if q.id not in asked_set]
    if not eligible:
        return None

    if assessment.category == "comprehensive":
        counts_by_cat: dict[CategorySlug, int] = {slug: 0 for slug in CATEGORY_DEFINITIONS}
        for qid in asked_question_ids:
            q_item = QUESTIONS_BY_ID.get(qid)
            if q_item is not None:
                counts_by_cat[q_item.category] = counts_by_cat.get(q_item.category, 0) + 1

        # Prioritize categories with fewest delivered items so all 8 domains get sampled
        ordered_categories = sorted(
            CATEGORY_DEFINITIONS.keys(),
            key=lambda slug: (counts_by_cat.get(slug, 0), slug),
        )
        for difficulty in _difficulty_fallback_order(target_difficulty):
            for category in ordered_categories:
                matches = [
                    q for q in eligible if q.category == category and q.difficulty == difficulty
                ]
                if matches:
                    return matches[0]

    for difficulty in _difficulty_fallback_order(target_difficulty):
        matches = [q for q in eligible if q.difficulty == difficulty]
        if matches:
            return matches[0]

    return eligible[0]


def evaluate_assessment_session(
    *,
    assessment_id: str,
    starting_level: DifficultyLevel,
    total_planned_questions: int,
    answers: list[RecordedAnswerRecord],
    difficulty_history: list[dict[str, str | int | bool]],
) -> dict[str, object]:
    """Compute authoritative scores, topic breakdown, evidence limits, and recommendations."""
    assessment = ASSESSMENTS_BY_ID[assessment_id]
    delivered_count = len(answers)
    skipped_count = sum(1 for a in answers if a.skipped)
    answered_count = delivered_count - skipped_count
    correct_count = sum(1 for a in answers if a.is_correct)

    earned_weight = sum(DIFFICULTY_WEIGHTS[a.difficulty] for a in answers if a.is_correct)
    possible_weight = sum(DIFFICULTY_WEIGHTS[a.difficulty] for a in answers)

    overall_score = (
        round((earned_weight / possible_weight) * 100.0, 1) if possible_weight > 0 else 0.0
    )
    raw_accuracy = round((correct_count / answered_count) * 100.0, 1) if answered_count > 0 else 0.0
    completion_rate = (
        round((delivered_count / total_planned_questions) * 100.0, 1)
        if total_planned_questions > 0
        else 0.0
    )
    is_incomplete = delivered_count < total_planned_questions or skipped_count > 0

    low_answer_ratio = (
        total_planned_questions > 0
        and answered_count / total_planned_questions < 0.5
    )
    if answered_count < 3 or low_answer_ratio:
        evidence_sufficiency: Literal["insufficient", "moderate", "sufficient"] = "insufficient"
    elif answered_count < 5:
        evidence_sufficiency = "moderate"
    else:
        evidence_sufficiency = "sufficient"

    advanced_correct = sum(
        1 for a in answers if a.is_correct and a.difficulty == "advanced"
    )
    if evidence_sufficiency == "insufficient":
        demonstrated_level = "Insufficient Evidence"
    elif overall_score >= 80.0 and (advanced_correct >= 1 or overall_score >= 85.0):
        demonstrated_level = "Advanced"
    elif overall_score >= 55.0:
        demonstrated_level = "Intermediate"
    else:
        demonstrated_level = "Beginner"

    # Topic-wise aggregation
    answers_by_category: dict[CategorySlug, list[RecordedAnswerRecord]] = {}
    for record in answers:
        answers_by_category.setdefault(record.category, []).append(record)

    topic_breakdown: list[dict[str, object]] = []
    strongest_skills: list[dict[str, object]] = []
    weakest_skills: list[dict[str, object]] = []
    recommended_topics: list[dict[str, object]] = []

    for slug, records in sorted(answers_by_category.items()):
        cat_label = CATEGORY_DEFINITIONS[slug].label
        cat_total = len(records)
        cat_skipped = sum(1 for r in records if r.skipped)
        cat_answered = cat_total - cat_skipped
        cat_correct = sum(1 for r in records if r.is_correct)
        cat_earned = sum(DIFFICULTY_WEIGHTS[r.difficulty] for r in records if r.is_correct)
        cat_possible = sum(DIFFICULTY_WEIGHTS[r.difficulty] for r in records)
        cat_weighted_score = (
            round((cat_earned / cat_possible) * 100.0, 1) if cat_possible > 0 else 0.0
        )
        cat_accuracy = round((cat_correct / cat_answered) * 100.0, 1) if cat_answered > 0 else 0.0

        cleared_diffs = [
            DIFFICULTY_ORDER.index(r.difficulty) for r in records if r.is_correct
        ]
        highest_cleared = (
            DIFFICULTY_ORDER[max(cleared_diffs)] if cleared_diffs else "none"
        )

        if cat_answered == 0:
            topic_status = "Unverified (All Skipped)"
        elif cat_weighted_score >= 75.0:
            topic_status = "Strong"
        elif cat_weighted_score >= 50.0:
            topic_status = "Developing"
        else:
            topic_status = "Needs Focus"

        topic_breakdown.append(
            {
                "category": slug,
                "category_label": cat_label,
                "attempted": cat_total,
                "answered": cat_answered,
                "correct": cat_correct,
                "skipped": cat_skipped,
                "accuracy": cat_accuracy,
                "weighted_score": cat_weighted_score,
                "highest_difficulty_cleared": highest_cleared,
                "status": topic_status,
            }
        )

        if cat_answered >= 1 and cat_weighted_score >= 70.0 and cat_correct >= 1:
            strongest_skills.append(
                {
                    "skill": cat_label,
                    "category": slug,
                    "score": cat_weighted_score,
                    "evidence": (
                        f"Answered {cat_correct} of {cat_answered} evaluated item(s) correctly "
                        f"(highest difficulty cleared: {highest_cleared})."
                    ),
                }
            )
        elif cat_total >= 1 and (cat_weighted_score < 65.0 or cat_skipped > 0):
            missed_tags: list[str] = []
            for r in records:
                if not r.is_correct:
                    q_item = QUESTIONS_BY_ID.get(r.question_id)
                    if q_item:
                        for tag in q_item.skill_tags:
                            if tag not in missed_tags:
                                missed_tags.append(tag)
            weakest_skills.append(
                {
                    "skill": cat_label,
                    "category": slug,
                    "score": cat_weighted_score,
                    "evidence": (
                        f"Scored {cat_correct}/{cat_total} across delivered items "
                        f"({cat_skipped} skipped)."
                    ),
                }
            )
            tag_text = ", ".join(missed_tags[:3]) if missed_tags else "core concepts"
            recommended_topics.append(
                {
                    "topic": f"{cat_label}: {tag_text}",
                    "category": slug,
                    "priority": "High" if cat_weighted_score < 50.0 else "Medium",
                    "reason": (
                        f"Recommended because {cat_total - cat_correct} of {cat_total} question(s) "
                        f"in {cat_label} were missed or skipped, specifically touching {tag_text}."
                    ),
                }
            )

    # If the student scored strongly across all assessed categories, recommend next stretch tier
    if not recommended_topics and evidence_sufficiency != "insufficient":
        for entry in topic_breakdown:
            slug_val = str(entry["category"])
            cat_label = str(entry["category_label"])
            highest = str(entry["highest_difficulty_cleared"])
            if highest != "advanced":
                recommended_topics.append(
                    {
                        "topic": f"{cat_label}: Advanced Problem Solving",
                        "category": slug_val,
                        "priority": "Growth",
                        "reason": (
                            f"Strong baseline in {cat_label} (highest cleared: {highest}). "
                            "Advance to higher-complexity scenarios to verify mastery."
                        ),
                    }
                )
            else:
                recommended_topics.append(
                    {
                        "topic": f"{cat_label}: Applied System Projects",
                        "category": slug_val,
                        "priority": "Maintenance",
                        "reason": (
                            f"Cleared advanced items in {cat_label} "
                            f"({entry['weighted_score']}% weighted). "
                            "Apply concepts in end-to-end projects rather than basic drills."
                        ),
                    }
                )

    unassessed_categories: list[str] = []
    if assessment.category == "comprehensive":
        assessed_slugs = set(answers_by_category.keys())
        unassessed_categories = [
            defn.label for slug, defn in CATEGORY_DEFINITIONS.items() if slug not in assessed_slugs
        ]

    evidence_and_limitations: list[str] = [
        (
            "Evaluated using deterministic rule-based adaptive scoring over "
            f"{answered_count} answered and {skipped_count} skipped questions "
            f"(out of {total_planned_questions} planned)."
        ),
        (
            f"Evidence sufficiency: {evidence_sufficiency.upper()} — "
            + (
                "Too few questions were answered to reliably classify skill mastery; "
                "retake and complete more questions."
                if evidence_sufficiency == "insufficient"
                else "Results reflect observed responses in this session only."
            )
        ),
    ]
    if is_incomplete:
        evidence_and_limitations.append(
            "Session finished with incomplete or skipped items; "
            "unattempted potential cannot be assumed."
        )
    if unassessed_categories:
        evidence_and_limitations.append(
            f"Not covered due to early completion: {', '.join(unassessed_categories)}."
        )

    question_reviews: list[dict[str, object]] = []
    for r in answers:
        q_item = QUESTIONS_BY_ID[r.question_id]
        question_reviews.append(
            {
                "question_id": q_item.id,
                "question_order": r.question_order,
                "category": q_item.category,
                "category_label": CATEGORY_DEFINITIONS[q_item.category].label,
                "difficulty": q_item.difficulty,
                "prompt": q_item.prompt,
                "options": list(q_item.options),
                "selected_index": r.selected_index,
                "skipped": r.skipped,
                "is_correct": r.is_correct,
                "correct_index": q_item.correct_index,
                "explanation": q_item.explanation,
                "skill_tags": list(q_item.skill_tags),
            }
        )

    return {
        "assessment_id": assessment_id,
        "assessment_title": assessment.title,
        "starting_level": starting_level,
        "overall_score": overall_score,
        "raw_accuracy": raw_accuracy,
        "completion_rate": completion_rate,
        "questions_planned": total_planned_questions,
        "questions_delivered": delivered_count,
        "questions_answered": answered_count,
        "questions_correct": correct_count,
        "questions_skipped": skipped_count,
        "is_incomplete": is_incomplete,
        "demonstrated_level": demonstrated_level,
        "evidence_sufficiency": evidence_sufficiency,
        "evaluation_method": "Rule-based deterministic adaptive engine (non-ML)",
        "topic_breakdown": topic_breakdown,
        "strongest_skills": strongest_skills,
        "weakest_skills": weakest_skills,
        "recommended_topics": recommended_topics,
        "evidence_and_limitations": evidence_and_limitations,
        "difficulty_progression": difficulty_history,
        "question_reviews": question_reviews,
        "disclaimer": ASSESSMENT_DISCLAIMER,
    }


def aggregate_skill_profile(
    client_id: str,
    completed_results: list[dict[str, object]],
) -> dict[str, object]:
    """Build a structured student skill profile across all persisted completed assessments."""
    category_stats: dict[str, dict[str, object]] = {}

    for result in completed_results:
        breakdown = result.get("topic_breakdown", [])
        if not isinstance(breakdown, list):
            continue
        for item in breakdown:
            if not isinstance(item, dict):
                continue
            slug = str(item["category"])
            entry = category_stats.setdefault(
                slug,
                {
                    "category": slug,
                    "category_label": str(item["category_label"]),
                    "attempts": 0,
                    "total_questions": 0,
                    "total_answered": 0,
                    "total_correct": 0,
                    "weighted_scores": [],
                },
            )
            entry["attempts"] = int(entry["attempts"]) + 1  # type: ignore[arg-type]
            entry["total_questions"] = int(entry["total_questions"]) + int(item["attempted"])  # type: ignore[arg-type]
            entry["total_answered"] = int(entry["total_answered"]) + int(item["answered"])  # type: ignore[arg-type]
            entry["total_correct"] = int(entry["total_correct"]) + int(item["correct"])  # type: ignore[arg-type]
            scores_list = entry["weighted_scores"]
            if isinstance(scores_list, list):
                scores_list.append(float(item["weighted_score"]))

    skills: list[dict[str, object]] = []
    for slug, defn in CATEGORY_DEFINITIONS.items():
        stat = category_stats.get(slug)
        if not stat or int(stat["total_answered"]) == 0:  # type: ignore[arg-type]
            skills.append(
                {
                    "category": slug,
                    "category_label": defn.label,
                    "group": defn.group,
                    "status": "Not Assessed",
                    "proficiency_score": None,
                    "assessments_count": 0,
                    "questions_answered": 0,
                    "questions_correct": 0,
                }
            )
        else:
            scores_list = stat["weighted_scores"]
            if isinstance(scores_list, list) and scores_list:
                # results are ordered newest-first; weight recent reassessments highest
                weights = [0.25**idx for idx in range(len(scores_list))]
                avg_score = round(
                    sum(s * w for s, w in zip(scores_list, weights, strict=True))
                    / sum(weights),
                    1,
                )
                latest_score: float | None = round(float(scores_list[0]), 1)
                historical_mean: float | None = round(
                    sum(float(s) for s in scores_list) / len(scores_list), 1
                )
            else:
                avg_score = 0.0
                latest_score = 0.0
                historical_mean = 0.0
            answered = int(stat["total_answered"])  # type: ignore[arg-type]
            correct = int(stat["total_correct"])  # type: ignore[arg-type]
            combined_raw_accuracy = (
                round((correct / answered) * 100.0, 1) if answered > 0 else 0.0
            )
            if answered < 2:
                status_label = "Insufficient Evidence"
            elif avg_score >= 75.0:
                status_label = "Strong"
            elif avg_score >= 50.0:
                status_label = "Developing"
            else:
                status_label = "Needs Focus"

            skills.append(
                {
                    "category": slug,
                    "category_label": defn.label,
                    "group": defn.group,
                    "status": status_label,
                    "proficiency_score": avg_score,
                    "recency_weighted_score": avg_score,
                    "latest_score": latest_score,
                    "historical_mean_score": historical_mean,
                    "raw_accuracy": combined_raw_accuracy,
                    "assessments_count": int(stat["attempts"]),  # type: ignore[arg-type]
                    "questions_answered": answered,
                    "questions_correct": correct,
                }
            )

    assessed_scores = [
        float(s["proficiency_score"])
        for s in skills
        if s["proficiency_score"] is not None
    ]
    overall_mastery = (
        round(sum(assessed_scores) / len(assessed_scores), 1) if assessed_scores else None
    )

    strongest = [
        str(s["category_label"])
        for s in skills
        if s["proficiency_score"] is not None and float(s["proficiency_score"]) >= 70.0
    ]
    focus_areas = [
        str(s["category_label"])
        for s in skills
        if s["proficiency_score"] is not None and float(s["proficiency_score"]) < 65.0
    ]

    return {
        "client_id": client_id,
        "assessments_completed": len(completed_results),
        "categories_assessed": len(assessed_scores),
        "total_categories": len(CATEGORY_DEFINITIONS),
        "overall_mastery_score": overall_mastery,
        "strongest_categories": strongest,
        "focus_categories": focus_areas,
        "skills": skills,
        "evaluation_method": (
            "Rule-based deterministic recency-weighted aggregation "
            "(exponential decay=0.25; latest attempt weighted highest)"
        ),
        "disclaimer": ASSESSMENT_DISCLAIMER,
    }
