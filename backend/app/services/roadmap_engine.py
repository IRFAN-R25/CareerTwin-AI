"""Deterministic, explainable Adaptive Learning Roadmap Engine (Phase 5).

Consumes Phase 4 Skill Gap Analysis (`evaluate_career_skill_gap`) and student daily
study time to generate structured weekly/daily milestones across all 15 careers.
No resource URLs are invented; curated official topic titles/search references are
used instead.
"""

import hashlib
from typing import Any

from app.data.career_catalog import CareerProfileEntry
from app.data.question_models import CATEGORY_DEFINITIONS

ROADMAP_DISCLAIMER = (
    "Roadmaps are generated deterministically from your current skill gap analysis, "
    "prerequisites, and daily study time. Reassessing skills dynamically adapts future "
    "uncompleted tasks while preserving completed progress."
)

# Curated official/reference topic guides (no fabricated URLs)
CATEGORY_RESOURCE_GUIDANCE: dict[str, tuple[str, ...]] = {
    "python_programming": (
        "Python Official Documentation: Data Structures, Typing & Context Managers",
        "Python Asyncio & Functools Reference Guides",
    ),
    "web_development": (
        "MDN Web Docs: Semantic HTML, Responsive CSS Grid & Fetch/CORS",
        "React Official Docs & TypeScript Handbook",
    ),
    "data_structures_algorithms": (
        "Algorithms Reference: Hash Tables, Trees, Graph BFS/DFS & Dynamic Programming",
        "Big-O Complexity & Problem-Solving Pattern Guides",
    ),
    "database_management": (
        "PostgreSQL & SQLite Documentation: Normalization, Indexing & Transactions",
        "OWASP SQL Injection Prevention Cheat Sheet",
    ),
    "ai_machine_learning": (
        "Scikit-Learn User Guide: Cross-Validation, Metrics & Regularization",
        "Applied LLM Engineering Guide: RAG Grounding & Schema Validation",
    ),
    "logical_reasoning": (
        "Discrete Logic Reference: Conditionals, Contrapositives & Invariants",
        "Deductive Problem Solving & Boundary Analysis Workbook",
    ),
    "quantitative_aptitude": (
        "Probability & Statistics Primer: Bayes Theorem, Rates & Weighted Means",
        "Quantitative Metric Validation & Experimental Math Notes",
    ),
    "communication_skills": (
        "Technical Writing Guide: Clear PR Reviews, Blocker Updates & STAR Framing",
        "Stakeholder Alignment & Ethical AI Reporting Checklist",
    ),
}


def _stable_task_id(career_id: str, kind: str, key: str) -> str:
    digest = hashlib.sha256(f"{career_id}:{kind}:{key}".encode()).hexdigest()[:10]
    return f"task_{kind}_{digest}"


def generate_adaptive_roadmap(
    *,
    career: CareerProfileEntry,
    gap_analysis: dict[str, Any],
    daily_learning_minutes: int,
    completed_task_records: dict[str, dict[str, Any]],
    previous_roadmap: dict[str, Any] | None,
    trigger_source: str,
) -> dict[str, Any]:
    """Build or adapt a personalized weekly/daily roadmap preserving completed tasks."""
    skills_by_name = {
        str(s["skill"]): s for s in gap_analysis.get("skills", []) if isinstance(s, dict)
    }
    priorities: list[dict[str, Any]] = list(gap_analysis.get("learning_priorities", []))

    candidate_tasks: list[dict[str, Any]] = []
    demonstrated_skills: list[str] = []
    unassessed_categories_added: set[str] = set()

    for item in gap_analysis.get("skills", []):
        if item.get("classification") == "demonstrated_strength":
            demonstrated_skills.append(str(item["skill"]))

    # 1. Build adaptive tasks from ordered learning priorities (foundational & verified gaps first)
    for p_item in priorities:
        skill_name = str(p_item["skill"])
        skill_detail = skills_by_name.get(skill_name, {})
        cls_val = str(skill_detail.get("classification", "unassessed"))
        cat_slug = skill_detail.get("assessment_category")
        cat_label = skill_detail.get("assessment_category_label")
        is_framework = bool(skill_detail.get("is_framework_specific", False))
        resources = list(
            CATEGORY_RESOURCE_GUIDANCE.get(
                str(cat_slug or ""),
                ("Curated Career Blueprint Study Notes",),
            )
        )

        # Recommend an assessment task for unassessed/uncertain categories (deduplicated)
        if (
            cls_val in ("unassessed", "self_reported_unverified")
            or bool(skill_detail.get("uncertainty_flag"))
        ) and cat_slug and str(cat_slug) not in unassessed_categories_added:
            unassessed_categories_added.add(str(cat_slug))
            assess_tid = _stable_task_id(career.id, "assess", str(cat_slug))
            candidate_tasks.append(
                {
                    "task_id": assess_tid,
                    "title": f"Verify baseline: Complete {cat_label} assessment",
                    "skill": skill_name,
                    "task_type": "Assessment",
                    "estimated_minutes": min(25, max(15, daily_learning_minutes // 2)),
                    "priority": str(p_item["priority"]),
                    "learning_objectives": [
                        f"Verify {cat_label} baseline with diagnostic evidence",
                        f"Calibrate whether {skill_name} needs foundation review",
                    ],
                    "practical_exercise": (
                        f"Complete the 5-question {cat_label} diagnostic in Skill Assessment."
                    ),
                    "resource_guidance": [
                        f"CareerTwin AI Adaptive Diagnostic: {cat_label}",
                        *resources[:1],
                    ],
                    "reassessment_category": str(cat_slug),
                    "adaptation_note": (
                        "Scheduled assessment first because this skill is currently unverified."
                    ),
                }
            )

        # For verified gaps or developing skills, schedule targeted Concept + Practice
        if cls_val in ("verified_skill_gap", "developing_skill"):
            concept_tid = _stable_task_id(career.id, "concept", skill_name)
            concept_minutes = min(45, max(20, int(daily_learning_minutes * 0.6)))
            candidate_tasks.append(
                {
                    "task_id": concept_tid,
                    "title": f"Close gap: {skill_name} core concepts",
                    "skill": skill_name,
                    "task_type": "Concept",
                    "estimated_minutes": concept_minutes,
                    "priority": str(p_item["priority"]),
                    "learning_objectives": [
                        str(skill_detail.get("why_it_matters", "")),
                        (
                            f"Raise {skill_name} toward "
                            f"{skill_detail.get('target_proficiency', 75)}% readiness"
                        ),
                    ],
                    "practical_exercise": str(p_item["recommended_action"]),
                    "resource_guidance": resources,
                    "reassessment_category": str(cat_slug) if cat_slug else None,
                    "adaptation_note": (
                        "Prioritized early due to verified gap"
                        if cls_val == "verified_skill_gap"
                        else "Scheduled to advance developing mastery"
                    ),
                }
            )

            practice_tid = _stable_task_id(career.id, "practice", skill_name)
            practice_minutes = min(60, max(25, daily_learning_minutes))
            candidate_tasks.append(
                {
                    "task_id": practice_tid,
                    "title": f"Hands-on drill: {skill_name}",
                    "skill": skill_name,
                    "task_type": "Practice",
                    "estimated_minutes": practice_minutes,
                    "priority": str(p_item["priority"]),
                    "learning_objectives": [
                        f"Apply {skill_name} in a verifiable code or analysis exercise",
                        "Prepare to demonstrate improvement on reassessment",
                    ],
                    "practical_exercise": str(p_item["practical_exercise"]),
                    "resource_guidance": resources,
                    "reassessment_category": str(cat_slug) if cat_slug else None,
                    "adaptation_note": None,
                }
            )
        elif is_framework:
            # Framework-specific hands-on task without pretending general web score verified it
            fw_tid = _stable_task_id(career.id, "practice", skill_name)
            candidate_tasks.append(
                {
                    "task_id": fw_tid,
                    "title": f"Framework lab: {skill_name}",
                    "skill": skill_name,
                    "task_type": "Practice",
                    "estimated_minutes": min(60, max(30, daily_learning_minutes)),
                    "priority": str(p_item["priority"]),
                    "learning_objectives": [
                        f"Build direct framework fluency in {skill_name} beyond general theory",
                        *list(career.learning_objectives[:1]),
                    ],
                    "practical_exercise": str(p_item["practical_exercise"]),
                    "resource_guidance": resources,
                    "reassessment_category": str(cat_slug) if cat_slug else None,
                    "adaptation_note": (
                        "Framework-specific practice scheduled because domain scores do "
                        "not automatically verify framework mastery."
                    ),
                }
            )

    # 2. Preserve previously completed tasks for skills that became Demonstrated Strength.
    # preserve those completed tasks in the roadmap timeline!
    candidate_ids = {t["task_id"] for t in candidate_tasks}
    preserved_completed_extras: list[dict[str, Any]] = []
    for tid, completed_meta in completed_task_records.items():
        if tid not in candidate_ids and completed_meta.get("completed"):
            snap = dict(completed_meta.get("task_snapshot", {}))
            if snap:
                snap["completed"] = True
                snap["completed_at"] = completed_meta.get("completed_at")
                snap["preserved_from_previous"] = True
                snap["adaptation_note"] = (
                    "Preserved completed task from earlier milestone; uncompleted remedial drills "
                    "for now-demonstrated skills were trimmed."
                )
                preserved_completed_extras.append(snap)

    # 3. Always include career capstone beginner project milestone
    project_desc = (
        career.beginner_projects[0]
        if career.beginner_projects
        else f"Build a portfolio project for {career.title}"
    )
    proj_tid = _stable_task_id(career.id, "project", career.id)
    candidate_tasks.append(
        {
            "task_id": proj_tid,
            "title": f"Capstone milestone: {career.title} starter project",
            "skill": career.title,
            "task_type": "Project",
            "estimated_minutes": min(90, max(45, daily_learning_minutes)),
            "priority": "medium",
            "learning_objectives": list(career.learning_objectives[:3]),
            "practical_exercise": project_desc,
            "resource_guidance": [
                f"{career.title} Blueprint: Starter Project & Testing Checklist",
                "Local Git & Automated Test Verification Guide",
            ],
            "reassessment_category": (
                str(career.preferred_assessment_categories[0])
                if career.preferred_assessment_categories
                else None
            ),
            "adaptation_note": (
                f"Consolidates demonstrated strengths ({len(demonstrated_skills)}) with newly "
                "addressed skill gaps."
            ),
        }
    )

    # Apply saved completion state onto active candidate tasks
    all_tasks: list[dict[str, Any]] = [*preserved_completed_extras]
    for task in candidate_tasks:
        saved = completed_task_records.get(task["task_id"])
        is_done = bool(saved and saved.get("completed"))
        task["completed"] = is_done
        task["completed_at"] = saved.get("completed_at") if is_done else None
        task["preserved_from_previous"] = bool(is_done and previous_roadmap is not None)
        all_tasks.append(task)

    # 4. Pack tasks into weekly/daily milestones honoring daily_learning_minutes
    weeks: list[dict[str, Any]] = []
    current_week_num = 1
    current_day_num = 1
    day_minutes_used = 0
    week_tasks: list[dict[str, Any]] = []

    def _flush_week(w_num: int, tasks_in_week: list[dict[str, Any]]) -> None:
        if not tasks_in_week:
            return
        if w_num == 1:
            theme = "Foundational Gaps & Baseline Verification"
        elif any(t["task_type"] == "Project" for t in tasks_in_week):
            theme = "Applied Integration & Project Milestone"
        else:
            theme = "Core Competency Building & Practice"

        weeks.append(
            {
                "week_number": w_num,
                "week_label": f"Week {w_num}",
                "focus_theme": theme,
                "total_minutes": sum(int(t["estimated_minutes"]) for t in tasks_in_week),
                "tasks": tasks_in_week,
            }
        )

    for task in all_tasks:
        est = int(task["estimated_minutes"])
        if day_minutes_used > 0 and day_minutes_used + est > daily_learning_minutes:
            current_day_num += 1
            day_minutes_used = 0
        if current_day_num > 5:
            _flush_week(current_week_num, week_tasks)
            current_week_num += 1
            current_day_num = 1
            day_minutes_used = 0
            week_tasks = []

        task["week_number"] = current_week_num
        task["day_number"] = current_day_num
        week_tasks.append(task)
        day_minutes_used += est

    _flush_week(current_week_num, week_tasks)

    # 5. Explain why the roadmap was generated or how it adapted
    reasons: list[str] = []
    if demonstrated_skills:
        reasons.append(
            f"Reduced basic repetition for {len(demonstrated_skills)} demonstrated strength(s): "
            f"{', '.join(demonstrated_skills[:3])}."
        )
    if unassessed_categories_added:
        labels = [
            CATEGORY_DEFINITIONS[slug].label  # type: ignore[index]
            for slug in sorted(unassessed_categories_added)
            if slug in CATEGORY_DEFINITIONS
        ]
        if labels:
            reasons.append(
                f"Inserted baseline verification assessment(s): {', '.join(labels)}."
            )

    verified_gaps = [
        str(s["skill"])
        for s in gap_analysis.get("skills", [])
        if s.get("classification") == "verified_skill_gap"
    ]
    if verified_gaps:
        reasons.append(
            f"Prioritized verified skill gap(s) first: {', '.join(verified_gaps[:3])}."
        )

    if previous_roadmap is not None:
        prev_ids = {
            t["task_id"]
            for w in previous_roadmap.get("weeks", [])
            for t in w.get("tasks", [])
        }
        new_ids = {t["task_id"] for t in all_tasks}
        removed_count = len(prev_ids - new_ids)
        added_count = len(new_ids - prev_ids)
        if previous_roadmap.get("career_id") != career.id:
            adaptation_summary = (
                f"Switched roadmap target from {previous_roadmap.get('career_title')} "
                f"to {career.title} while preserving completed progress."
            )
        elif removed_count > 0 or added_count > 0:
            adaptation_summary = (
                f"Adapted roadmap after '{trigger_source}': updated {added_count} new task(s) "
                f"and trimmed {removed_count} redundant uncompleted drill(s), preserving "
                f"{sum(1 for t in all_tasks if t['completed'])} completed task(s)."
            )
        else:
            adaptation_summary = (
                f"Recalculated roadmap ({trigger_source}); current task plan remains aligned "
                "with your latest skill gaps."
            )
    else:
        adaptation_summary = (
            f"Generated initial {len(weeks)}-week roadmap for {career.title} sized to "
            f"{daily_learning_minutes} min/day."
        )

    total_tasks = len(all_tasks)
    completed_tasks = sum(1 for t in all_tasks if t["completed"])
    completion_pct = round((completed_tasks / total_tasks) * 100.0, 1) if total_tasks > 0 else 0.0
    total_minutes = sum(int(t["estimated_minutes"]) for t in all_tasks)
    remaining_minutes = sum(int(t["estimated_minutes"]) for t in all_tasks if not t["completed"])

    return {
        "career_id": career.id,
        "career_title": career.title,
        "domain": career.domain,
        "daily_learning_minutes": daily_learning_minutes,
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "completion_percentage": completion_pct,
        "estimated_total_minutes": total_minutes,
        "estimated_remaining_minutes": remaining_minutes,
        "adaptation_summary": adaptation_summary,
        "adaptation_reasons": reasons
        or [f"Aligned weekly milestones to {career.title} requirements."],
        "weeks": weeks,
        "disclaimer": ROADMAP_DISCLAIMER,
    }
