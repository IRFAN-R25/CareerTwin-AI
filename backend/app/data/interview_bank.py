"""Curated Technical & HR Mock Interview question bank across all 15 supported careers."""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class InterviewQuestionEntry:
    """Single validated mock interview prompt with transparent rubric metadata."""

    id: str
    mode: Literal["technical", "hr"]
    career_ids: tuple[str, ...]
    skill_focus: str
    difficulty: Literal["beginner", "intermediate", "advanced"]
    prompt: str
    evaluation_criteria: tuple[str, ...]
    reference_concepts: tuple[str, ...]
    reference_answer: str


INTERVIEW_QUESTION_BANK: tuple[InterviewQuestionEntry, ...] = (
    # --- Technical Questions ---
    InterviewQuestionEntry(
        id="tech-python-api-validation",
        mode="technical",
        career_ids=("backend_developer", "fullstack_developer", "ai_engineer", "software_engineer", "cloud_engineer"),
        skill_focus="Python / Server Programming",
        difficulty="intermediate",
        prompt=(
            "When designing a FastAPI or Python backend endpoint that accepts user input and writes to a database, "
            "how do you structure request validation, error handling, and SQL safety?"
        ),
        evaluation_criteria=(
            "Typed schema validation before business logic",
            "Parameterized queries to prevent SQL injection",
            "Consistent HTTP status codes and error structure without leaking internals",
        ),
        reference_concepts=("pydantic", "validation", "status code", "parameterized", "injection", "exception", "422", "transaction"),
        reference_answer=(
            "Define strict Pydantic models with field bounds and regex/type constraints so invalid payloads fail fast with 422 errors. "
            "Use centralized exception handlers to return sanitized JSON errors without stack traces, and enforce parameterized SQL queries "
            "inside transactions so user input is never interpolated into SQL strings."
        ),
    ),
    InterviewQuestionEntry(
        id="tech-rest-idempotency-cors",
        mode="technical",
        career_ids=("backend_developer", "fullstack_developer", "frontend_developer", "cloud_engineer", "devops_engineer"),
        skill_focus="REST API Design & HTTP",
        difficulty="intermediate",
        prompt=(
            "Explain the practical differences between PUT and POST, how you design safe pagination and rate limiting, "
            "and why wildcard CORS origins are risky with authenticated requests."
        ),
        evaluation_criteria=(
            "Idempotency semantics of PUT vs non-idempotent POST",
            "Rate limiting and bounded response sizes via pagination",
            "CORS origin allowlisting vs wildcard risks",
        ),
        reference_concepts=("idempotent", "put", "post", "pagination", "limit", "rate limit", "cors", "origin", "allowlist"),
        reference_answer=(
            "POST creates new resources and is not idempotent, while PUT replaces a known resource idempotently. "
            "Production APIs should cap query size via cursor or limit/offset pagination, enforce sliding-window rate limits, "
            "and configure explicit CORS origin allowlists rather than '*' so unauthorized origins cannot read sensitive responses."
        ),
    ),
    InterviewQuestionEntry(
        id="tech-sql-indexing-joins",
        mode="technical",
        career_ids=("backend_developer", "fullstack_developer", "data_analyst", "data_engineer", "data_scientist"),
        skill_focus="SQL & Relational Modeling",
        difficulty="intermediate",
        prompt=(
            "A relational query joining users and orders has slowed down as the table grew to millions of rows. "
            "How would you diagnose the bottleneck and decide which indexes to add without hurting write throughput?"
        ),
        evaluation_criteria=(
            "Using query execution plans (EXPLAIN) to find full table scans",
            "Composite indexing on selective filter/join columns",
            "Balancing read speedup against write amplification and storage",
        ),
        reference_concepts=("explain", "index", "scan", "join", "foreign key", "selectivity", "write", "composite"),
        reference_answer=(
            "Run EXPLAIN ANALYZE to inspect whether the planner performs sequential scans or inefficient nested loops. "
            "Add indexes on foreign keys and high-selectivity WHERE/ORDER BY columns (or a composite index matching query predicates), "
            "while avoiding redundant indexes because every extra index slows down INSERT and UPDATE operations."
        ),
    ),
    InterviewQuestionEntry(
        id="tech-frontend-react-state",
        mode="technical",
        career_ids=("frontend_developer", "fullstack_developer", "ui_ux_designer"),
        skill_focus="React & Component State",
        difficulty="intermediate",
        prompt=(
            "How do you structure state between URL parameters, React component state, and server data fetching "
            "to prevent stale closures, race conditions, and unnecessary re-renders?"
        ),
        evaluation_criteria=(
            "Separating server/async state from local UI state and URL state",
            "Canceling stale fetch requests with AbortController",
            "Keeping derived values computed instead of duplicated in state",
        ),
        reference_concepts=("abortcontroller", "cleanup", "derived", "useeffect", "race condition", "url", "state", "memo"),
        reference_answer=(
            "Keep shareable filters in URL search params, keep ephemeral inputs in local component state, and derive totals instead of syncing duplicate state. "
            "Inside async effects, pass an AbortController signal and clean it up on unmount or dependency change so slower earlier responses never overwrite newer state."
        ),
    ),
    InterviewQuestionEntry(
        id="tech-frontend-a11y-css",
        mode="technical",
        career_ids=("frontend_developer", "ui_ux_designer", "software_qa_engineer"),
        skill_focus="Web UI & Accessibility Foundations",
        difficulty="beginner",
        prompt=(
            "What concrete HTML, CSS, and keyboard-navigation practices ensure an interactive dashboard card and modal "
            "are both mobile-responsive and accessible to keyboard and screen-reader users?"
        ),
        evaluation_criteria=(
            "Semantic landmarks, labels, and contrast compliance",
            "Keyboard focus management and Escape/Tab support",
            "Responsive grid/flex layouts without horizontal overflow",
        ),
        reference_concepts=("semantic", "aria", "label", "keyboard", "focus", "contrast", "responsive", "grid", "overflow"),
        reference_answer=(
            "Use semantic HTML (<main>, <nav>, <button>) paired with explicit <label> and ARIA attributes only where native semantics fall short. "
            "Ensure visible focus rings, logical tab order, sufficient color contrast, and fluid CSS Grid/Flexbox containers that prevent horizontal scroll on narrow screens."
        ),
    ),
    InterviewQuestionEntry(
        id="tech-dsa-complexity-tradeoffs",
        mode="technical",
        career_ids=("software_engineer", "backend_developer", "fullstack_developer", "machine_learning_engineer", "data_engineer", "mobile_app_developer"),
        skill_focus="Data Structures & Algorithms",
        difficulty="intermediate",
        prompt=(
            "Compare choosing a hash map versus a balanced tree or sorted array for tracking real-time top skill tags. "
            "How do time complexity, memory overhead, and ordering requirements drive your choice?"
        ),
        evaluation_criteria=(
            "O(1) average hash lookup vs O(log n) ordered operations",
            "Handling ordered queries or range scans",
            "Memory and worst-case latency trade-offs",
        ),
        reference_concepts=("hash", "o(1)", "o(log n)", "sorted", "memory", "collision", "heap", "order"),
        reference_answer=(
            "A hash map gives O(1) average insert/lookup for frequency counts but does not preserve sorted order. "
            "For range queries or continuous top-K ordering, combine a hash map with a bounded min-heap (O(n log k)) or maintain a balanced tree with O(log n) ordered access."
        ),
    ),
    InterviewQuestionEntry(
        id="tech-mobile-offline-state",
        mode="technical",
        career_ids=("mobile_app_developer",),
        skill_focus="Local Storage & Data Sync",
        difficulty="intermediate",
        prompt=(
            "How would you architect a mobile career-learning app so daily task check-offs work offline on flaky networks "
            "and synchronize reliably once connectivity returns without duplicating updates?"
        ),
        evaluation_criteria=(
            "Local persistence cache (SQLite/Room/Hive) as immediate source of truth",
            "Idempotent mutation queue with unique operation IDs and conflict handling",
            "Battery and UI responsiveness considerations",
        ),
        reference_concepts=("sqlite", "offline", "queue", "idempotent", "conflict", "timestamp", "sync", "retry"),
        reference_answer=(
            "Persist mutations immediately to a local SQLite database for responsive UI, enqueue outbound sync operations with client-generated UUIDs so retries remain idempotent on the server, "
            "and resolve concurrent edits deterministically using server timestamps or version checks."
        ),
    ),
    InterviewQuestionEntry(
        id="tech-mobile-ui-rendering",
        mode="technical",
        career_ids=("mobile_app_developer", "frontend_developer"),
        skill_focus="Mobile UI Frameworks (Flutter / SwiftUI / Kotlin)",
        difficulty="beginner",
        prompt=(
            "Why do long scrollable lists cause dropped frames on mobile devices, and what architectural patterns "
            "(view recycling, lazy lists, image caching) keep scrolling at 60+ fps?"
        ),
        evaluation_criteria=(
            "Lazy/recycled list rendering instead of inflating all items upfront",
            "Avoiding heavy synchronous work on the UI/main thread",
            "Bounded image decoding and key stability",
        ),
        reference_concepts=("lazy", "recycle", "main thread", "cache", "frame", "key", "async", "viewport"),
        reference_answer=(
            "Inflating hundreds of off-screen rows exhausts memory and blocks the main thread. Use lazy/recycled view builders (RecyclerView, ListView.builder, or LazyVStack) with stable item keys, "
            "offload JSON parsing or image resizing to background workers, and size cached assets to display dimensions."
        ),
    ),
    InterviewQuestionEntry(
        id="tech-ai-rag-prompt-safety",
        mode="technical",
        career_ids=("ai_engineer", "machine_learning_engineer", "data_scientist"),
        skill_focus="Applied AI & LLM Engineering",
        difficulty="intermediate",
        prompt=(
            "When integrating an external LLM API to summarize untrusted student resumes or job postings, "
            "how do you guard against prompt injection, schema hallucinations, and API timeouts?"
        ),
        evaluation_criteria=(
            "Treating user/document text as untrusted data and sanitizing delimiters",
            "Strict output schema validation (Pydantic/JSON Schema)",
            "Timeouts, fallback deterministic baseline, and server-side key isolation",
        ),
        reference_concepts=("prompt injection", "untrusted", "schema", "pydantic", "timeout", "fallback", "sanitize", "hallucination"),
        reference_answer=(
            "Strip control characters and delimit untrusted document text cleanly from system instructions, enforce strict Pydantic validation on returned JSON, "
            "keep API keys exclusively on the backend, and configure bounded HTTP timeouts that fall back to a deterministic rule-based summary on failure."
        ),
    ),
    InterviewQuestionEntry(
        id="tech-ml-leakage-validation",
        mode="technical",
        career_ids=("machine_learning_engineer", "data_scientist", "ai_engineer"),
        skill_focus="Machine Learning & Generalization",
        difficulty="intermediate",
        prompt=(
            "A model shows 98% validation accuracy in notebooks but drops to 65% in production. "
            "Walk through the primary causes of data leakage, improper train/test splitting, and metric mismatch."
        ),
        evaluation_criteria=(
            "Detecting preprocessing/scaler fit before splitting (leakage)",
            "Time-aware or group-aware splits instead of random leakage",
            "Selecting precision/recall/calibration metrics suited to class imbalance",
        ),
        reference_concepts=("leakage", "split", "pipeline", "scaler", "cross-validation", "temporal", "imbalance", "precision", "recall"),
        reference_answer=(
            "Common culprits include fitting normalizers or target encoders across the entire dataset before splitting, random splits across correlated timestamps or users, and evaluating imbalanced classes solely with accuracy. "
            "Wrap transforms inside cross-validation pipelines, use temporal or group splits matching deployment, and track PR-AUC/F1/calibration."
        ),
    ),
    InterviewQuestionEntry(
        id="tech-ds-ab-testing-metrics",
        mode="technical",
        career_ids=("data_scientist", "data_analyst", "machine_learning_engineer"),
        skill_focus="Statistical & Quantitative Reasoning",
        difficulty="intermediate",
        prompt=(
            "How would you design an A/B evaluation for a new learning-roadmap feature while avoiding peeking bias, "
            "Simpson's paradox, and confusing statistical significance with practical effect size?"
        ),
        evaluation_criteria=(
            "Pre-registering sample size, primary metric, and duration before peeking",
            "Checking segmented cohorts to catch Simpson's paradox",
            "Reporting confidence intervals and practical impact alongside p-values",
        ),
        reference_concepts=("sample size", "power", "p-value", "confidence interval", "effect size", "peeking", "segment", "null hypothesis"),
        reference_answer=(
            "Define the hypothesis, minimum detectable effect, sample size, and test horizon upfront to avoid inflated false positives from repeated peeking. "
            "Stratify randomization across key user cohorts, inspect segment-level trends for Simpson's paradox, and weigh confidence intervals and practical lift alongside p-values."
        ),
    ),
    InterviewQuestionEntry(
        id="tech-data-analytics-sql-funnel",
        mode="technical",
        career_ids=("data_analyst", "data_engineer"),
        skill_focus="SQL Querying & Aggregation",
        difficulty="beginner",
        prompt=(
            "Using SQL window functions and CTEs, how do you calculate week-over-week student assessment retention "
            "while cleanly handling NULL values and users who take multiple retakes on the same day?"
        ),
        evaluation_criteria=(
            "Deduplicating user-period events inside CTEs with COUNT(DISTINCT)",
            "Using LAG/LEAD window functions over ordered cohorts",
            "Safe division with NULLIF/COALESCE to avoid divide-by-zero",
        ),
        reference_concepts=("cte", "window", "lag", "distinct", "nullif", "coalesce", "group by", "cohort"),
        reference_answer=(
            "Use a CTE to map each user's activity to distinct week buckets with COUNT(DISTINCT user_id) so daily retakes do not inflate counts. "
            "Compute prior-period baselines with LAG() OVER (ORDER BY week) and guard denominators with NULLIF(..., 0) to prevent runtime division errors."
        ),
    ),
    InterviewQuestionEntry(
        id="tech-data-eng-idempotent-etl",
        mode="technical",
        career_ids=("data_engineer", "backend_developer", "cloud_engineer"),
        skill_focus="Python Pipeline Engineering",
        difficulty="intermediate",
        prompt=(
            "If a nightly batch ETL pipeline fails halfway through loading 500,000 events, how do you design staging, "
            "upserts, and schema checks so re-running the job never produces duplicate records?"
        ),
        evaluation_criteria=(
            "Staging partitions and atomic swap/MERGE upserts keyed by event ID",
            "Dead-letter isolation for malformed rows plus schema contracts",
            "Backfill safety and idempotent reruns",
        ),
        reference_concepts=("idempotent", "upsert", "merge", "staging", "partition", "dead-letter", "schema", "duplicate"),
        reference_answer=(
            "Write raw batches into isolated date/run partitions, validate schemas before promotion, and route bad payloads to a dead-letter store. "
            "Load production tables via atomic MERGE/UPSERT on deterministic primary keys (or partition replacement) so any rerun yields identical state."
        ),
    ),
    InterviewQuestionEntry(
        id="tech-sec-owasp-upload-defense",
        mode="technical",
        career_ids=("cybersecurity_analyst", "backend_developer", "software_qa_engineer", "cloud_engineer"),
        skill_focus="Web & Application Security",
        difficulty="intermediate",
        prompt=(
            "List the security controls required when an API accepts user-uploaded PDFs or text resumes, including file validation, "
            "storage safety, and protecting downstream parsers or LLMs."
        ),
        evaluation_criteria=(
            "Allowlisting file extensions, checking magic bytes, and enforcing size caps",
            "Never executing embedded scripts/macros or storing raw files unnecessarily",
            "Rate limiting, sanitized logs (no PII), and workspace scoping",
        ),
        reference_concepts=("magic bytes", "size", "allowlist", "sanitize", "pii", "rate limit", "untrusted", "isolation"),
        reference_answer=(
            "Validate both declared content type and file magic bytes (e.g., %PDF-), enforce strict byte/page limits, extract plain text in memory without rendering macros or JavaScript, "
            "discard raw binaries when unneeded, scrub PII from application logs, and enforce per-workspace access checks."
        ),
    ),
    InterviewQuestionEntry(
        id="tech-cloud-iam-least-privilege",
        mode="technical",
        career_ids=("cloud_engineer", "devops_engineer", "cybersecurity_analyst"),
        skill_focus="Web Networking & APIs",
        difficulty="intermediate",
        prompt=(
            "How do you apply least-privilege IAM roles, secret injection, and network boundaries for a containerized API "
            "communicating with a managed PostgreSQL database?"
        ),
        evaluation_criteria=(
            "Scoped IAM roles instead of static long-lived root/admin keys",
            "Private VPC/subnet isolation and TLS encryption in transit",
            "Runtime secret manager injection excluded from images and logs",
        ),
        reference_concepts=("least privilege", "iam", "secret", "vpc", "tls", "subnet", "env", "rotation"),
        reference_answer=(
            "Assign service identities scoped strictly to needed actions, keep the database in a private subnet unreachable from public internet with TLS enforced, "
            "and inject database credentials at runtime from a secret manager rather than baking them into container images or Git."
        ),
    ),
    InterviewQuestionEntry(
        id="tech-devops-cicd-migrations",
        mode="technical",
        career_ids=("devops_engineer", "cloud_engineer", "software_engineer"),
        skill_focus="Database Migrations & Safety",
        difficulty="intermediate",
        prompt=(
            "How do you roll out a backwards-compatible database schema migration alongside a CI/CD deployment "
            "so active API replicas do not crash mid-deploy?"
        ),
        evaluation_criteria=(
            "Expand-and-contract migration pattern",
            "Automated pre-deploy lint/test gates and health-check rollbacks",
            "Separating additive schema steps from destructive column removals",
        ),
        reference_concepts=("expand", "backward", "rollback", "health check", "migration", "pipeline", "ci/cd", "zero downtime"),
        reference_answer=(
            "Follow expand-and-contract: first deploy an additive nullable migration compatible with both old and new code, verify readiness probes during rolling rollout, "
            "and only drop legacy columns in a later deployment after old replicas drain cleanly."
        ),
    ),
    InterviewQuestionEntry(
        id="tech-qa-test-strategy",
        mode="technical",
        career_ids=("software_qa_engineer", "frontend_developer", "backend_developer", "software_engineer"),
        skill_focus="Test Automation (Python / Pytest)",
        difficulty="beginner",
        prompt=(
            "How do you balance unit, API integration, and browser E2E tests in a CI suite, and what edge cases "
            "do you prioritize when testing an adaptive scoring or form-submission workflow?"
        ),
        evaluation_criteria=(
            "Test pyramid balance (fast unit/API contracts + focused E2E)",
            "Boundary inputs, duplicate submissions, invalid tokens, and isolation",
            "Deterministic test fixtures without flaky sleeps",
        ),
        reference_concepts=("unit", "integration", "e2e", "boundary", "duplicate", "isolation", "fixture", "deterministic"),
        reference_answer=(
            "Cover business rules and boundary validation heavily in fast unit/API tests, use component tests for UI state, and run concise E2E checks on critical user journeys. "
            "Explicitly test duplicate requests, invalid IDs, unauthorized workspace access, and empty/malformed payloads using isolated fixtures."
        ),
    ),
    InterviewQuestionEntry(
        id="tech-ux-heuristic-information-arch",
        mode="technical",
        career_ids=("ui_ux_designer", "frontend_developer"),
        skill_focus="Information Architecture Logic",
        difficulty="beginner",
        prompt=(
            "When users feel overwhelmed by dense analytics dashboards, what information-architecture and progressive-disclosure "
            "techniques help them act on top priorities without hiding critical context?"
        ),
        evaluation_criteria=(
            "Clear visual hierarchy prioritizing primary action and summary metrics",
            "Progressive disclosure for detailed breakdowns and secondary history",
            "Consistent status states (loading, empty, error) and plain labels",
        ),
        reference_concepts=("hierarchy", "progressive disclosure", "empty state", "contrast", "cognitive load", "action", "clarity"),
        reference_answer=(
            "Establish a crisp visual hierarchy: lead with one Recommended Next Action and 3–4 scannable metrics, move dense breakdowns into structured tabs or collapsible sections, "
            "and ensure clear loading, empty, and error feedback so users always understand system state."
        ),
    ),
    # --- HR / Behavioral Questions (applicable across all 15 careers) ---
    InterviewQuestionEntry(
        id="hr-star-debugging-failure",
        mode="hr",
        career_ids=("frontend_developer", "backend_developer", "fullstack_developer", "mobile_app_developer", "software_engineer", "ai_engineer", "machine_learning_engineer", "data_scientist", "data_analyst", "data_engineer", "cybersecurity_analyst", "cloud_engineer", "devops_engineer", "ui_ux_designer", "software_qa_engineer"),
        skill_focus="Ownership & Root-Cause Reflection",
        difficulty="beginner",
        prompt=(
            "Tell me about a time a project, analysis, or build failed unexpectedly close to a deadline. "
            "Using the STAR structure, what caused it, what actions did you take, and what guardrail did you add afterward?"
        ),
        evaluation_criteria=(
            "Clear Situation, Task, Action, and Result (STAR) progression",
            "Personal accountability without blaming teammates",
            "Concrete preventive check or test added afterward",
        ),
        reference_concepts=("situation", "task", "action", "result", "root cause", "learned", "prevent", "test"),
        reference_answer=(
            "In a final-week project demo (Situation), our API integration broke on empty inputs (Task). I isolated the failing payload in logs, added schema guards and unit tests (Action), "
            "and shipped cleanly on time while making automated CI checks mandatory for every merge (Result)."
        ),
    ),
    InterviewQuestionEntry(
        id="hr-star-tradeoff-communication",
        mode="hr",
        career_ids=("frontend_developer", "backend_developer", "fullstack_developer", "mobile_app_developer", "software_engineer", "ai_engineer", "machine_learning_engineer", "data_scientist", "data_analyst", "data_engineer", "cybersecurity_analyst", "cloud_engineer", "devops_engineer", "ui_ux_designer", "software_qa_engineer"),
        skill_focus="Stakeholder & Team Communication",
        difficulty="intermediate",
        prompt=(
            "Describe a situation where you had to push back on a scope request or explain a technical limitation "
            "to a non-technical stakeholder or teammate. How did you reach alignment?"
        ),
        evaluation_criteria=(
            "Translating technical risk/cost into user or deadline impact",
            "Proposing a pragmatic MVP alternative rather than a flat refusal",
            "Measurable team outcome or consensus",
        ),
        reference_concepts=("trade-off", "stakeholder", "deadline", "alternative", "mvp", "impact", "aligned", "agreed"),
        reference_answer=(
            "When asked to add live external sync two days before submission, I explained the security and stability risks in user terms, "
            "proposed a clean deterministic fallback with clear UI labeling as a phased MVP, and gained team agreement while meeting the deadline."
        ),
    ),
    InterviewQuestionEntry(
        id="hr-star-learning-unknown-stack",
        mode="hr",
        career_ids=("frontend_developer", "backend_developer", "fullstack_developer", "mobile_app_developer", "software_engineer", "ai_engineer", "machine_learning_engineer", "data_scientist", "data_analyst", "data_engineer", "cybersecurity_analyst", "cloud_engineer", "devops_engineer", "ui_ux_designer", "software_qa_engineer"),
        skill_focus="Adaptability & Self-Directed Learning",
        difficulty="beginner",
        prompt=(
            "Walk through how you quickly ramped up on an unfamiliar tool, framework, or domain requirement to deliver real results. "
            "How did you verify that your understanding was accurate?"
        ),
        evaluation_criteria=(
            "Structured learning plan (docs, small prototype, verification tests)",
            "Distinguishing surface familiarity from verified competence",
            "Tangible deliverable or benchmark achieved",
        ),
        reference_concepts=("documentation", "prototype", "verify", "feedback", "test", "gap", "delivered", "metric"),
        reference_answer=(
            "Faced with building a new typed backend service on a tight timeline, I studied the official reference docs, built a minimal vertical slice with automated contract tests, "
            "used peer code review to catch blind spots, and delivered the full endpoint suite ahead of schedule."
        ),
    ),
)

QUESTIONS_BY_ID: dict[str, InterviewQuestionEntry] = {
    q.id: q for q in INTERVIEW_QUESTION_BANK
}
