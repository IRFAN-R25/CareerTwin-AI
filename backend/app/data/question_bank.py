"""Curated question bank registry and structural integrity validation."""

from app.data.question_models import (
    ASSESSMENT_CATALOG,
    CATEGORY_DEFINITIONS,
    AssessmentDefinition,
    CategoryDefinition,
    CategorySlug,
    DifficultyLevel,
    QuestionItem,
)
from app.data.questions_ai_aptitude import AI_AND_APTITUDE_QUESTIONS
from app.data.questions_engineering import ENGINEERING_QUESTIONS

ALL_QUESTIONS: tuple[QuestionItem, ...] = ENGINEERING_QUESTIONS + AI_AND_APTITUDE_QUESTIONS

QUESTIONS_BY_ID: dict[str, QuestionItem] = {q.id: q for q in ALL_QUESTIONS}

ASSESSMENTS_BY_ID: dict[str, AssessmentDefinition] = {a.id: a for a in ASSESSMENT_CATALOG}


def validate_question_bank() -> None:
    """Verify every question and category meets strict quality and completeness invariants."""
    seen_ids: set[str] = set()
    coverage: dict[tuple[CategorySlug, DifficultyLevel], int] = {}

    for item in ALL_QUESTIONS:
        if not item.id or item.id in seen_ids:
            raise ValueError(f"Duplicate or empty question ID detected: {item.id!r}")
        seen_ids.add(item.id)

        if len(item.options) != 4 or any(not opt.strip() for opt in item.options):
            raise ValueError(f"Question {item.id} must have 4 non-empty options.")
        if len(set(item.options)) != 4:
            raise ValueError(f"Question {item.id} contains duplicate answer choices.")
        if not (0 <= item.correct_index < 4):
            raise ValueError(f"Question {item.id} has invalid correct_index {item.correct_index}.")
        if not item.explanation.strip():
            raise ValueError(f"Question {item.id} is missing an explanation.")
        if not item.skill_tags:
            raise ValueError(f"Question {item.id} must include at least one skill tag.")

        key = (item.category, item.difficulty)
        coverage[key] = coverage.get(key, 0) + 1

    difficulties: tuple[DifficultyLevel, ...] = ("beginner", "intermediate", "advanced")
    for category in CATEGORY_DEFINITIONS:
        for difficulty in difficulties:
            if coverage.get((category, difficulty), 0) < 3:
                raise ValueError(
                    f"Category {category} difficulty {difficulty} requires at least 3 questions."
                )


def get_category_definition(slug: CategorySlug) -> CategoryDefinition:
    """Return display definition for a category slug."""
    return CATEGORY_DEFINITIONS[slug]


def get_questions_for_assessment(assessment_id: str) -> list[QuestionItem]:
    """Return all eligible questions for a given assessment definition."""
    assessment = ASSESSMENTS_BY_ID[assessment_id]
    if assessment.category == "comprehensive":
        return list(ALL_QUESTIONS)
    return [q for q in ALL_QUESTIONS if q.category == assessment.category]


validate_question_bank()
