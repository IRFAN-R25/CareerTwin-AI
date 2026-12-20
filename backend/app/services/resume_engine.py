"""Deterministic Resume Keyword, Section, and Project Readiness Analyzer."""

import re
from typing import Any

from app.data.career_catalog import CareerProfileEntry

RESUME_PRIVACY_NOTICE = (
    "Original uploaded files and personal contact details (email, phone, raw text) are "
    "processed strictly in memory, omitted from logs, and never saved to the database."
)

RESUME_DISCLAIMER = (
    "Keyword and section matching measures lexical overlap with career requirements and "
    "recognized technical terms from optional job descriptions. Keyword presence is NOT "
    "verified technical competency, does not guarantee ATS selection, and does not predict "
    "hiring odds."
)

JD_TERM_ALIASES: dict[str, tuple[str, ...]] = {
    "rest": ("rest api", "rest apis", "restful", "restful api"),
    "ci/cd": ("continuous integration", "continuous delivery", "github actions"),
    "node.js": ("nodejs", "node js"),
    "next.js": ("nextjs", "next js"),
    "postgresql": ("postgres",),
    "kubernetes": ("k8s",),
    "machine learning": ("ml",),
    "scikit-learn": ("sklearn",),
    "llm": ("llms", "large language model", "large language models"),
    "rag": ("retrieval augmented generation", "retrieval-augmented generation"),
    "javascript": ("js",),
    "typescript": ("ts",),
    "pytest": ("unit test", "unit tests", "unit testing"),
    "accessibility": ("a11y", "wcag"),
}

SECTION_PATTERNS: dict[str, tuple[str, ...]] = {
    "Summary / Objective": ("summary", "objective", "profile", "about me"),
    "Education": ("education", "university", "college", "bachelor", "b.tech", "degree", "gpa"),
    "Technical Skills": ("skills", "technologies", "tech stack", "tools", "frameworks"),
    "Projects": ("projects", "capstone", "built", "developed", "repository", "portfolio"),
    "Experience / Internships": (
        "experience",
        "internship",
        "intern",
        "employment",
        "work history",
    ),
}

# Explicit high-precision synonyms per skill phrase / assessment category
CATEGORY_KEYWORD_ALIASES: dict[str, tuple[str, ...]] = {
    "python_programming": ("python", "fastapi", "flask", "django", "pytest", "pydantic"),
    "web_development": (
        "html",
        "css",
        "javascript",
        "typescript",
        "react",
        "rest",
        "http",
        "api",
        "accessibility",
        "aria",
    ),
    "data_structures_algorithms": (
        "algorithms",
        "data structures",
        "complexity",
        "hash",
        "tree",
        "graph",
        "dynamic programming",
    ),
    "database_management": (
        "sql",
        "postgresql",
        "postgres",
        "sqlite",
        "mysql",
        "schema",
        "indexing",
        "normalization",
    ),
    "ai_machine_learning": (
        "machine learning",
        "scikit-learn",
        "pytorch",
        "tensorflow",
        "llm",
        "rag",
        "evaluation",
        "prompt",
    ),
    "logical_reasoning": (
        "troubleshooting",
        "root cause",
        "architecture",
        "testing",
        "edge case",
        "debugging",
    ),
    "quantitative_aptitude": (
        "statistics",
        "probability",
        "a/b",
        "analytics",
        "metrics",
        "regression",
    ),
    "communication_skills": (
        "stakeholder",
        "documentation",
        "collaboration",
        "agile",
        "presentation",
        "mentored",
    ),
}

JD_KNOWN_TECH_TERMS: tuple[str, ...] = (
    "python",
    "fastapi",
    "django",
    "flask",
    "typescript",
    "javascript",
    "react",
    "next.js",
    "node.js",
    "html",
    "css",
    "tailwind",
    "flutter",
    "kotlin",
    "swift",
    "sql",
    "postgresql",
    "sqlite",
    "mongodb",
    "redis",
    "docker",
    "kubernetes",
    "aws",
    "gcp",
    "azure",
    "ci/cd",
    "git",
    "pytest",
    "vitest",
    "playwright",
    "scikit-learn",
    "pytorch",
    "llm",
    "rag",
    "machine learning",
    "rest",
    "graphql",
    "owasp",
    "linux",
    "terraform",
    "figma",
    "accessibility",
    "pandas",
    "numpy",
    "spark",
    "etl",
)


def _contains_term(normalized_text: str, term: str) -> bool:
    escaped = re.escape(term.lower())
    pattern = rf"(?<![a-z0-9]){escaped}(?![a-z0-9])"
    return bool(re.search(pattern, normalized_text))


def _skill_keywords(skill_name: str, category: str | None) -> list[str]:
    tokens = [
        tok
        for tok in re.split(r"[^a-zA-Z0-9+#.]+", skill_name.lower())
        if len(tok) >= 3 and tok not in {"and", "the", "for", "with", "core"}
    ]
    aliases = list(CATEGORY_KEYWORD_ALIASES.get(category or "", ()))
    merged: list[str] = []
    for cand in [*tokens, *aliases]:
        if cand not in merged:
            merged.append(cand)
    return merged


def analyze_resume_content(
    *,
    extracted_text: str,
    word_count: int,
    char_count: int,
    source_type: str,
    career: CareerProfileEntry,
    job_description: str = "",
) -> dict[str, Any]:
    """Compare extracted resume text against career requirements and optional JD."""
    normalized_resume = re.sub(r"\s+", " ", extracted_text.lower())

    matched_skills: list[str] = []
    missing_keywords: list[str] = []
    learning_actions: list[str] = []

    for req in career.required_technical_skills:
        candidates = _skill_keywords(req.skill, req.assessment_category)
        if any(_contains_term(normalized_resume, kw) for kw in candidates):
            matched_skills.append(req.skill)
        else:
            missing_keywords.append(req.skill)
            sample_terms = ", ".join(candidates[:3])
            learning_actions.append(
                f"Add project or coursework evidence for '{req.skill}' (e.g., {sample_terms})."
            )

    total_req = len(career.required_technical_skills)
    keyword_coverage = round((len(matched_skills) / total_req) * 100.0, 1) if total_req else 0.0

    # Optional Job Description lexical comparison
    matched_jd: list[str] = []
    missing_jd: list[str] = []
    jd_overlap_pct: float | None = None
    cleaned_jd = job_description.strip()
    if cleaned_jd:
        norm_jd = re.sub(r"\s+", " ", cleaned_jd.lower())
        jd_terms = [
            term
            for term in JD_KNOWN_TECH_TERMS
            if any(_contains_term(norm_jd, cand) for cand in (term, *JD_TERM_ALIASES.get(term, ())))
        ]
        if not jd_terms:
            # Fall back to meaningful >4-char tokens from JD if specialized
            raw_tokens = re.findall(r"\b[a-zA-Z][a-zA-Z0-9+#.-]{3,20}\b", norm_jd)
            stop = {
                "with",
                "that",
                "this",
                "from",
                "have",
                "will",
                "your",
                "work",
                "team",
                "experience",
                "skills",
                "required",
                "looking",
                "developer",
                "engineer",
            }
            seen: list[str] = []
            for tok in raw_tokens:
                if tok not in stop and tok not in seen:
                    seen.append(tok)
            jd_terms = seen[:12]

        for term in jd_terms:
            cands = (term, *JD_TERM_ALIASES.get(term, ()))
            if any(_contains_term(normalized_resume, cand) for cand in cands):
                matched_jd.append(term)
            else:
                missing_jd.append(term)
        if jd_terms:
            jd_overlap_pct = round((len(matched_jd) / len(jd_terms)) * 100.0, 1)

    # Section completeness inspection
    present_sections: list[str] = []
    incomplete_sections: list[str] = []
    for section_label, cues in SECTION_PATTERNS.items():
        if any(cue in normalized_resume for cue in cues):
            present_sections.append(section_label)
        else:
            incomplete_sections.append(section_label)

    has_quantified_impact = bool(
        re.search(r"\b\d+(\.\d+)?\s*(%|x|ms|s|users|tasks|tests)\b", normalized_resume)
    )
    improvements: list[str] = []
    if incomplete_sections:
        improvements.append(
            "Add or clearly label missing resume section(s): "
            + ", ".join(incomplete_sections)
            + "."
        )
    if not has_quantified_impact:
        improvements.append(
            "Quantify project outcomes with measurable metrics (e.g., latency, tests, users)."
        )
    if missing_keywords:
        improvements.append(
            f"Close career keyword gaps for {career.title}: {', '.join(missing_keywords[:3])}."
        )
    if missing_jd:
        improvements.append(
            "Only add missing job description terms if truthful and backed by real work: "
            + ", ".join(missing_jd[:5])
            + "."
        )
    if word_count < 140:
        improvements.append(
            f"Resume text is concise ({word_count} words); expand bullets with concrete tools."
        )
    if not improvements:
        improvements.append(
            "Strong keyword & structural coverage; verify listed skills via Skill Assessments."
        )

    return {
        "career_id": career.id,
        "career_title": career.title,
        "source_type": source_type,
        "extracted_word_count": word_count,
        "extracted_char_count": char_count,
        "keyword_coverage_percentage": keyword_coverage,
        "jd_keyword_overlap_percentage": jd_overlap_pct,
        "matched_skills": matched_skills,
        "missing_keywords": missing_keywords,
        "matched_jd_keywords": matched_jd,
        "missing_jd_keywords": missing_jd,
        "present_sections": present_sections,
        "incomplete_sections": incomplete_sections,
        "improvement_opportunities": improvements,
        "recommended_projects": list(career.beginner_projects[:3]),
        "recommended_learning_actions": learning_actions[:4]
        or [f"Continue adaptive roadmap milestones for {career.title}."],
        "privacy_notice": RESUME_PRIVACY_NOTICE,
        "disclaimer": RESUME_DISCLAIMER,
    }
