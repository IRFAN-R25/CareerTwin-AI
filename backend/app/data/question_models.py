"""Curated question bank models and assessment catalog definitions."""

from dataclasses import dataclass
from typing import Literal

DifficultyLevel = Literal["beginner", "intermediate", "advanced"]

CategorySlug = Literal[
    "python_programming",
    "web_development",
    "data_structures_algorithms",
    "database_management",
    "ai_machine_learning",
    "logical_reasoning",
    "quantitative_aptitude",
    "communication_skills",
]


@dataclass(frozen=True)
class QuestionItem:
    """Authoritative curated assessment question (never expose correct_index prematurely)."""

    id: str
    category: CategorySlug
    difficulty: DifficultyLevel
    prompt: str
    options: tuple[str, str, str, str]
    correct_index: int
    explanation: str
    skill_tags: tuple[str, ...]


@dataclass(frozen=True)
class CategoryDefinition:
    """Display metadata for a skill assessment category."""

    slug: CategorySlug
    label: str
    group: Literal["Technical", "AI & Data", "Aptitude & Communication"]
    description: str


@dataclass(frozen=True)
class AssessmentDefinition:
    """Selectable assessment blueprint."""

    id: str
    title: str
    category: CategorySlug | Literal["comprehensive"]
    description: str
    question_count: int
    estimated_minutes: int
    instructions: tuple[str, ...]


CATEGORY_DEFINITIONS: dict[CategorySlug, CategoryDefinition] = {
    "python_programming": CategoryDefinition(
        slug="python_programming",
        label="Python Programming",
        group="Technical",
        description="Core syntax, data structures, functions, OOP, and Pythonic problem solving.",
    ),
    "web_development": CategoryDefinition(
        slug="web_development",
        label="Web Development",
        group="Technical",
        description="HTML/CSS, HTTP semantics, REST APIs, React state, and web security.",
    ),
    "data_structures_algorithms": CategoryDefinition(
        slug="data_structures_algorithms",
        label="Data Structures and Algorithms",
        group="Technical",
        description="Complexity analysis, trees, graphs, hashing, sorting, and dynamic programming.",
    ),
    "database_management": CategoryDefinition(
        slug="database_management",
        label="Database Management",
        group="Technical",
        description="Relational modeling, SQL queries, indexing, normalization, and transactions.",
    ),
    "ai_machine_learning": CategoryDefinition(
        slug="ai_machine_learning",
        label="Artificial Intelligence and Machine Learning",
        group="AI & Data",
        description="Supervised learning, evaluation metrics, generalization, and LLM engineering.",
    ),
    "logical_reasoning": CategoryDefinition(
        slug="logical_reasoning",
        label="Logical Reasoning",
        group="Aptitude & Communication",
        description="Deductive inference, conditional logic, pattern sequences, and syllogisms.",
    ),
    "quantitative_aptitude": CategoryDefinition(
        slug="quantitative_aptitude",
        label="Quantitative Aptitude",
        group="Aptitude & Communication",
        description="Probability, ratios, rates, percentages, and combinatorics.",
    ),
    "communication_skills": CategoryDefinition(
        slug="communication_skills",
        label="Communication Skills",
        group="Aptitude & Communication",
        description="Technical clarity, stakeholder messaging, active listening, and workplace writing.",
    ),
}

STANDARD_INSTRUCTIONS: tuple[str, ...] = (
    "Select your starting experience level to calibrate Question 1 difficulty.",
    "Difficulty adapts deterministically based on consecutive correct or struggling responses.",
    "You may skip a question, but skipped items count toward total evaluated items without mastery credit.",
    "Correct answers and explanations remain hidden during the test and unlock upon completion.",
)

ASSESSMENT_CATALOG: tuple[AssessmentDefinition, ...] = (
    AssessmentDefinition(
        id="comprehensive_diagnostic",
        title="Full Multi-Domain Diagnostic",
        category="comprehensive",
        description=(
            "Cross-disciplinary adaptive diagnostic sampling all 8 technical, AI, aptitude, "
            "and communication categories to establish a baseline skill profile."
        ),
        question_count=8,
        estimated_minutes=12,
        instructions=STANDARD_INSTRUCTIONS,
    ),
    *(
        AssessmentDefinition(
            id=slug,
            title=defn.label,
            category=slug,
            description=defn.description,
            question_count=5,
            estimated_minutes=8,
            instructions=STANDARD_INSTRUCTIONS,
        )
        for slug, defn in CATEGORY_DEFINITIONS.items()
    ),
)
