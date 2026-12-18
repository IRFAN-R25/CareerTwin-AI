"""Lightweight structured knowledge retrieval and anti-hallucination validation."""

from typing import Any

from app.data.career_catalog import CAREER_CATALOG, CAREERS_BY_ID
from app.data.interview_bank import INTERVIEW_QUESTION_BANK
from app.data.question_models import CATEGORY_DEFINITIONS
from app.services.ai_provider import RoadmapTaskSuggestionAI


def retrieve_grounded_catalog_context(
    *,
    career_id: str | None = None,
    allowed_evidence_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Retrieve structured internal catalog, assessment, and taxonomy constraints."""
    career = CAREERS_BY_ID.get(career_id or "")
    allowed_career_ids = [c.id for c in CAREER_CATALOG]
    allowed_skills: list[str] = []
    if career is not None:
        allowed_skills = [req.skill for req in career.required_technical_skills]
    else:
        seen: set[str] = set()
        for entry in CAREER_CATALOG:
            for req in entry.required_technical_skills:
                if req.skill not in seen:
                    seen.add(req.skill)
                    allowed_skills.append(req.skill)

    interview_refs = [
        {"id": q.id, "mode": q.mode, "skill_focus": q.skill_focus}
        for q in INTERVIEW_QUESTION_BANK
        if not career_id or career_id in q.career_ids
    ][:6]

    return {
        "allowed_career_ids": allowed_career_ids,
        "allowed_skills": allowed_skills,
        "assessment_categories": [
            {"id": slug, "label": info.label} for slug, info in CATEGORY_DEFINITIONS.items()
        ],
        "interview_bank_refs": interview_refs,
        "allowed_evidence_ids": list(allowed_evidence_ids or []),
    }


def validate_cited_evidence_ids(
    cited_ids: list[str],
    allowed_evidence_ids: set[str],
) -> tuple[list[str], list[str]]:
    """Filter cited evidence IDs against authorized retrieved IDs, returning (valid, rejected)."""
    valid: list[str] = []
    rejected: list[str] = []
    for eid in cited_ids:
        clean = str(eid).strip()
        if clean in allowed_evidence_ids:
            if clean not in valid:
                valid.append(clean)
        elif clean:
            rejected.append(clean)
    return valid, rejected


def validate_alternative_careers(
    career_ids: list[str],
    primary_career_id: str,
) -> list[str]:
    """Restrict suggested alternative careers strictly to the curated 15-career catalog."""
    return [
        cid
        for cid in career_ids
        if cid in CAREERS_BY_ID and cid != primary_career_id
    ]


def validate_ai_roadmap_suggestions(
    *,
    suggestions: list[RoadmapTaskSuggestionAI],
    career_id: str,
    existing_titles: set[str],
    daily_learning_minutes: int,
) -> list[dict[str, Any]]:
    """Validate AI-proposed roadmap tasks against career catalog, bounds, cycles, and duplicates."""
    career = CAREERS_BY_ID.get(career_id)
    if career is None:
        return []

    allowed_skills = {req.skill.lower(): req.skill for req in career.required_technical_skills}
    accepted: list[dict[str, Any]] = []
    seen_titles = {t.lower().strip() for t in existing_titles}
    max_single_task = max(60, min(180, daily_learning_minutes * 2))

    # Track directed skill -> prerequisite edges to forbid cycles
    prereq_edges: dict[str, set[str]] = {}
    for req in career.required_technical_skills:
        prereq_edges[req.skill.lower()] = {p.lower() for p in req.prerequisites}

    def _creates_cycle(skill_l: str, prereq_l: str) -> bool:
        if skill_l == prereq_l:
            return True
        visited: set[str] = set()
        stack = [prereq_l]
        while stack:
            cur = stack.pop()
            if cur == skill_l:
                return True
            if cur not in visited:
                visited.add(cur)
                stack.extend(prereq_edges.get(cur, set()))
        return False

    for item in suggestions:
        skill_l = item.skill.strip().lower()
        canonical_skill = allowed_skills.get(skill_l)
        if canonical_skill is None:
            continue

        title_clean = item.title.strip()
        if title_clean.lower() in seen_titles:
            continue

        if item.estimated_minutes <= 0 or item.estimated_minutes > max_single_task:
            continue

        if item.prerequisite_skill:
            p_l = item.prerequisite_skill.strip().lower()
            if _creates_cycle(skill_l, p_l):
                continue

        seen_titles.add(title_clean.lower())
        accepted.append(
            {
                "skill": canonical_skill,
                "title": title_clean,
                "task_type": item.task_type,
                "estimated_minutes": int(item.estimated_minutes),
                "completion_criterion": item.completion_criterion.strip(),
            }
        )
    return accepted
