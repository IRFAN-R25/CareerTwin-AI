"""Personalized Mock Interview selector and transparent deterministic rubric evaluator."""

import re
from typing import Any, Literal

from app.data.career_catalog import CareerProfileEntry
from app.data.interview_bank import INTERVIEW_QUESTION_BANK, InterviewQuestionEntry

INTERVIEW_DISCLAIMER = (
    "Practice rubric scores measure keyword and structural coverage against reference concepts; "
    "they are deterministic guidance (not semantic comprehension or hiring probability)."
)

DETERMINISTIC_LIMITATION_NOTE = (
    "Evaluated with the rule-based rubric baseline (checks expected technical/STAR concepts "
    "and structured depth; does not infer deep semantic reasoning without an external LLM)."
)


def select_interview_questions(
    *,
    career: CareerProfileEntry,
    gap_analysis: dict[str, Any],
    mode: Literal["technical", "hr"],
    limit: int = 3,
) -> list[dict[str, Any]]:
    """Select and order mock interview questions using career, strengths, and skill gaps."""
    skills_by_name = {
        str(s["skill"]).lower(): s
        for s in gap_analysis.get("skills", [])
        if isinstance(s, dict)
    }
    priority_skills = {
        str(p["skill"]).lower(): idx
        for idx, p in enumerate(gap_analysis.get("learning_priorities", []))
    }

    candidates = [
        q
        for q in INTERVIEW_QUESTION_BANK
        if q.mode == mode and career.id in q.career_ids
    ]
    if len(candidates) < limit:
        extras = [
            q
            for q in INTERVIEW_QUESTION_BANK
            if q.mode == mode and q not in candidates
        ]
        candidates.extend(extras)

    def _rank_key(q: InterviewQuestionEntry) -> tuple[int, int, str]:
        focus_l = q.skill_focus.lower()
        career_match = 0 if career.id in q.career_ids else 1
        prio_idx = priority_skills.get(focus_l, 99)
        return (career_match, prio_idx, q.id)

    selected = sorted(candidates, key=_rank_key)[:limit]
    result: list[dict[str, Any]] = []

    for order_idx, q in enumerate(selected, start=1):
        focus_l = q.skill_focus.lower()
        skill_meta = skills_by_name.get(focus_l)
        if q.mode == "hr":
            reason = (
                f"Behavioral readiness check aligned with {career.title} teamwork and execution."
            )
        elif skill_meta is not None:
            cls_label = str(skill_meta.get("classification_label", "Target Skill"))
            reason = (
                f"Prioritized for {career.title} because '{q.skill_focus}' is currently "
                f"classified as '{cls_label}'."
            )
        else:
            reason = f"Core domain prompt tailored for {career.title}."

        result.append(
            {
                "question_id": q.id,
                "order_index": order_idx,
                "mode": q.mode,
                "skill_focus": q.skill_focus,
                "difficulty": q.difficulty,
                "prompt": q.prompt,
                "personalization_reason": reason,
                "evaluation_criteria": list(q.evaluation_criteria),
                "answered": False,
            }
        )
    return result


# Controlled synonym & phrase map for deterministic rubric matching
CONCEPT_SYNONYMS: dict[str, tuple[str, ...]] = {
    "temporal": ("time-aware", "time aware", "time-based", "time based", "chronological"),
    "timeout": ("times out", "time out", "time-out", "timed out", "timeouts"),
    "sanitize": ("sanitizing", "sanitization", "sanitized", "scrub", "scrubbing"),
    "injection": ("sql injection", "prompt injection", "injections"),
    "prompt injection": ("prompt-injection", "prompt injections"),
    "fallback": ("fall back", "falls back", "graceful degradation", "degrade gracefully"),
    "cross-validation": ("cross validation", "k-fold", "cv split"),
    "parameterized": ("prepared statement", "prepared statements", "bound parameter"),
    "idempotent": ("idempotency", "idempotently"),
    "rate limit": ("rate-limit", "rate limiting", "throttling"),
    "validation": ("validate", "validating", "validated"),
    "pydantic": ("schema validation", "typed schema"),
    "leakage": ("data leakage", "target leakage", "train-test leakage"),
    "explain": ("explain analyze", "query plan", "execution plan"),
    "abortcontroller": ("abort controller", "abort signal"),
    "race condition": ("race conditions", "stale response"),
    "semantic": ("semantics", "semantic html"),
    "accessibility": ("a11y", "screen reader", "screen-reader"),
}

_NEGATION_WINDOW_PATTERN = (
    r"\b(?:not|never|avoid|don't|do not|doesn't|does not|won't|will not|"
    r"shouldn't|should not|skip|skipping|without|instead of)\b"
)


_RISK_CONCEPTS = frozenset(
    {
        "leakage",
        "injection",
        "prompt injection",
        "hallucination",
        "race condition",
        "overflow",
    }
)


def _match_phrase_with_negation(
    normalized_text: str, phrase: str, *, allow_avoidance: bool = False
) -> tuple[bool, bool]:
    """Return (positive_match, negated_match) using word boundaries & negation guard."""
    escaped = re.escape(phrase.lower())
    pattern = rf"(?<![a-z0-9]){escaped}(?![a-z0-9])"
    matches = list(re.finditer(pattern, normalized_text))
    if not matches:
        return False, False
    saw_negated = False
    for m in matches:
        if not allow_avoidance:
            prefix = normalized_text[max(0, m.start() - 36) : m.start()]
            if re.search(rf"{_NEGATION_WINDOW_PATTERN}\s+(?:\w+\s+){{0,3}}$", prefix):
                saw_negated = True
                continue
        return True, False
    return False, saw_negated


def _concept_matches(normalized_text: str, concept: str) -> tuple[bool, bool]:
    """Check canonical concept and controlled synonyms; returns (matched, negated_only)."""
    key = concept.lower().strip()
    allow_avoid = key in _RISK_CONCEPTS
    candidates = (key, *CONCEPT_SYNONYMS.get(key, ()))
    negated_only = False
    for cand in candidates:
        pos, neg = _match_phrase_with_negation(
            normalized_text, cand, allow_avoidance=allow_avoid
        )
        if pos:
            return True, False
        if neg:
            negated_only = True
    return False, negated_only


def evaluate_interview_answer(
    *,
    question: InterviewQuestionEntry,
    answer_text: str,
) -> dict[str, Any]:
    """Evaluate a student text answer deterministically with full concept & rubric transparency."""
    normalized = re.sub(r"\s+", " ", answer_text.strip().lower())
    words = [w for w in re.split(r"\s+", answer_text.strip()) if w]
    word_count = len(words)
    unique_word_ratio = (
        len({re.sub(r"[^a-z0-9]+", "", w.lower()) for w in words if w}) / word_count
        if word_count > 0
        else 0.0
    )
    is_keyword_stuffed = word_count >= 12 and unique_word_ratio < 0.45

    matched_concepts: list[str] = []
    missing_concepts: list[str] = []
    negated_concepts: list[str] = []
    for concept in question.reference_concepts:
        pos, neg_only = _concept_matches(normalized, concept)
        if pos:
            matched_concepts.append(concept)
        else:
            missing_concepts.append(concept)
            if neg_only:
                negated_concepts.append(concept)

    concept_ratio = (
        len(matched_concepts) / len(question.reference_concepts)
        if question.reference_concepts
        else 0.0
    )

    has_sufficient_depth = word_count >= 35 and not is_keyword_stuffed
    has_reasoning_structure = bool(
        re.search(
            r"\b(because|therefore|so that|for example|trade-off|tradeoff|"
            r"first|then|result|metric|test|since|when)\b",
            normalized,
        )
    )
    has_concrete_signals = bool(matched_concepts) and not is_keyword_stuffed

    criterion_breakdown = [
        {
            "criterion": question.evaluation_criteria[0]
            if len(question.evaluation_criteria) > 0
            else "Key concept alignment",
            "met": concept_ratio >= 0.35 and not is_keyword_stuffed,
            "detail": (
                f"Matched {len(matched_concepts)} of {len(question.reference_concepts)} "
                "reference concepts"
                + (
                    f" (negated mentions excluded: {', '.join(negated_concepts[:3])})."
                    if negated_concepts
                    else "."
                )
            ),
        },
        {
            "criterion": question.evaluation_criteria[1]
            if len(question.evaluation_criteria) > 1
            else "Structured explanation & trade-offs",
            "met": has_reasoning_structure and has_sufficient_depth,
            "detail": (
                f"Response length: {word_count} words "
                f"(depth {'met' if has_sufficient_depth else 'below target'}); "
                "causal/trade-off framing "
                + ("detected." if has_reasoning_structure else "not clearly explicit.")
            ),
        },
        {
            "criterion": question.evaluation_criteria[2]
            if len(question.evaluation_criteria) > 2
            else "Actionable implementation / STAR outcome",
            "met": has_concrete_signals and word_count >= 20,
            "detail": (
                "Repeated keyword stuffing detected; explain concepts in complete sentences."
                if is_keyword_stuffed
                else (
                    "Includes concrete technical/STAR terms."
                    if has_concrete_signals
                    else "Lacks specific reference terminology from the target rubric."
                )
            ),
        },
    ]

    # Transparent weighted rubric: 65% concept coverage + 20% depth + 15% structured reasoning
    effective_depth_words = (
        int(word_count * unique_word_ratio) if is_keyword_stuffed else word_count
    )
    depth_score = min(1.0, effective_depth_words / 55.0)
    structure_score = 1.0 if (has_reasoning_structure and not is_keyword_stuffed) else 0.35
    raw_score = (concept_ratio * 65.0) + (depth_score * 20.0) + (structure_score * 15.0)
    if is_keyword_stuffed:
        raw_score = min(raw_score, 35.0)
    rubric_score = round(raw_score, 1)

    suggestions: list[str] = []
    if is_keyword_stuffed:
        suggestions.append(
            "Avoid repeating isolated keywords; write concise, structured explanations."
        )
    if negated_concepts:
        suggestions.append(
            "Clarify your stance on negated concepts ("
            + ", ".join(negated_concepts[:3])
            + ") and explain the safe practice."
        )
    if missing_concepts:
        suggestions.append(
            "Explicitly address missing rubric concepts: "
            + ", ".join(missing_concepts[:4])
            + "."
        )
    if word_count < 35:
        suggestions.append(
            f"Expand your answer beyond {word_count} words with concrete examples or edge cases."
        )
    if not has_reasoning_structure:
        if question.mode == "hr":
            suggestions.append(
                "Structure your story around Situation -> Task -> Action -> measurable Result."
            )
        else:
            suggestions.append(
                "Explain the 'why' behind design choices, trade-offs, and failure handling."
            )
    if not suggestions:
        suggestions.append(
            "Strong rubric coverage; practice delivering this response aloud within 90 seconds."
        )

    feedback_summary = (
        f"Covered {len(matched_concepts)}/{len(question.reference_concepts)} expected rubric "
        f"concepts across {word_count} words (deterministic rubric score: {rubric_score}%)."
    )

    return {
        "question_id": question.id,
        "skill_focus": question.skill_focus,
        "prompt": question.prompt,
        "answer_word_count": word_count,
        "rubric_score": rubric_score,
        "matched_concepts": matched_concepts,
        "missing_concepts": missing_concepts,
        "criterion_breakdown": criterion_breakdown,
        "feedback_summary": feedback_summary,
        "suggested_improvements": suggestions,
        "reference_answer": question.reference_answer,
        "limitation_note": DETERMINISTIC_LIMITATION_NOTE,
    }
