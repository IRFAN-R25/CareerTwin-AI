"""Curated 15-career knowledge base with skill requirements, tiers, and prerequisites.

Note: Intentionally excludes fabricated salary ranges, employment probabilities,
or synthetic live job market demand claims.
"""

from dataclasses import dataclass
from typing import Literal

from app.data.question_models import CategorySlug

SkillTier = Literal["foundational", "core", "advanced"]


@dataclass(frozen=True)
class CareerSkillRequirement:
    """Weighted technical skill requirement with target proficiency and prerequisites."""

    skill: str
    weight: float
    assessment_category: CategorySlug | None = None
    required_proficiency: float = 75.0
    tier: SkillTier = "core"
    prerequisites: tuple[str, ...] = ()
    is_framework_specific: bool = False
    why_it_matters: str = ""
    recommended_action: str = ""
    practical_exercise: str = ""


@dataclass(frozen=True)
class CareerProfileEntry:
    """Structured domain blueprint for one career path."""

    id: str
    title: str
    domain: str
    description: str
    required_technical_skills: tuple[CareerSkillRequirement, ...]
    relevant_soft_skills: tuple[str, ...]
    foundational_prerequisites: tuple[str, ...]
    typical_responsibilities: tuple[str, ...]
    beginner_projects: tuple[str, ...]
    learning_objectives: tuple[str, ...]
    interest_tags: tuple[str, ...]
    preferred_assessment_categories: tuple[CategorySlug, ...]


def _req(
    skill: str,
    weight: float,
    category: CategorySlug,
    *,
    target: float = 75.0,
    tier: SkillTier = "core",
    prereqs: tuple[str, ...] = (),
    framework: bool = False,
    why: str = "",
    action: str = "",
    exercise: str = "",
) -> CareerSkillRequirement:
    """Compact constructor providing consistent domain guidance defaults."""
    return CareerSkillRequirement(
        skill=skill,
        weight=weight,
        assessment_category=category,
        required_proficiency=target,
        tier=tier,
        prerequisites=prereqs,
        is_framework_specific=framework,
        why_it_matters=why
        or f"{skill} represents {int(round(weight * 100))}% of core role competency.",
        recommended_action=action
        or f"Review core concepts and complete targeted practice in {skill}.",
        practical_exercise=exercise
        or f"Build a small, unit-tested mini-module demonstrating {skill}.",
    )


CAREER_CATALOG: tuple[CareerProfileEntry, ...] = (
    CareerProfileEntry(
        id="frontend_developer",
        title="Frontend Developer",
        domain="Software Engineering",
        description=(
            "Builds accessible, responsive web user interfaces using modern component "
            "architectures, state management, and browser APIs."
        ),
        required_technical_skills=(
            _req(
                "HTML, CSS & Responsive Layout",
                0.25,
                "web_development",
                target=75.0,
                tier="foundational",
                why="Semantic HTML and responsive CSS prevent layout overflow and accessibility barriers.",
                action="Practice Flexbox/Grid breakpoints and keyboard-accessible semantic controls.",
                exercise="Build a responsive two-column card layout at 390px and 1280px viewports.",
            ),
            _req(
                "JavaScript / TypeScript",
                0.25,
                "web_development",
                target=75.0,
                tier="foundational",
                prereqs=("HTML, CSS & Responsive Layout",),
                why="Strict typing and async browser logic prevent runtime UI crashes.",
                action="Strengthen TypeScript union narrowing, async/await, and AbortController cleanup.",
                exercise="Write a typed fetch wrapper handling HTTP 4xx/5xx envelopes cleanly.",
            ),
            _req(
                "React & Component State",
                0.25,
                "web_development",
                target=80.0,
                tier="advanced",
                prereqs=("HTML, CSS & Responsive Layout", "JavaScript / TypeScript"),
                framework=True,
                why="Modern frontend roles require predictable React state, keys, and effect lifecycle control.",
                action="Complete React component-state drills; general web scores alone do not verify React mastery.",
                exercise="Build a multi-step validated form with loading, empty, and error states in React.",
            ),
            _req(
                "REST API Integration",
                0.15,
                "web_development",
                target=70.0,
                tier="core",
                prereqs=("JavaScript / TypeScript",),
                why="Frontend interfaces depend on safe cross-origin API contracts and status handling.",
                action="Practice HTTP status interpretation, CORS preflight awareness, and client validation.",
                exercise="Connect a React view to FastAPI with retryable error banners.",
            ),
            _req(
                "UI Logic & Debugging",
                0.10,
                "logical_reasoning",
                target=70.0,
                tier="foundational",
                why="Structured deductive reasoning speeds up isolating state and rendering bugs.",
                action="Solve conditional logic and edge-case state transition problems.",
                exercise="Write Vitest unit tests covering invalid inputs and empty filter states.",
            ),
        ),
        relevant_soft_skills=(
            "Visual attention to detail",
            "User empathy & accessibility mindset",
            "Clear collaboration with designers and backend engineers",
        ),
        foundational_prerequisites=(
            "HTML5 semantic markup and CSS Flexbox/Grid",
            "Core JavaScript ES6+ and asynchronous fetch",
            "Version control with Git",
        ),
        typical_responsibilities=(
            "Translate design specifications into accessible, responsive UI components",
            "Integrate frontend views cleanly with backend REST endpoints",
            "Write component unit tests and prevent layout regressions",
        ),
        beginner_projects=(
            "Responsive personal portfolio with accessible keyboard navigation",
            "Interactive task dashboard consuming a public REST API",
        ),
        learning_objectives=(
            "Master TypeScript strict typing in React components",
            "Implement WCAG-compliant forms, error states, and responsive grids",
            "Write Vitest and React Testing Library tests for UI behavior",
        ),
        interest_tags=(
            "frontend",
            "web development",
            "ui engineering",
            "react",
            "design systems",
            "full-stack web development",
            "product engineering",
        ),
        preferred_assessment_categories=("web_development", "communication_skills"),
    ),
    CareerProfileEntry(
        id="backend_developer",
        title="Backend Developer",
        domain="Software Engineering",
        description=(
            "Designs reliable server-side APIs, data validation pipelines, authentication "
            "boundaries, and relational database persistence."
        ),
        required_technical_skills=(
            _req(
                "Python / Server Programming",
                0.30,
                "python_programming",
                target=80.0,
                tier="foundational",
                why="Reliable server services require clean Python modules, async safety, and error handling.",
                action="Practice context managers, typing Protocols, and non-blocking asyncio patterns.",
                exercise="Write a typed Python service class with Pytest unit tests for boundary errors.",
            ),
            _req(
                "REST API Design & HTTP",
                0.25,
                "web_development",
                target=75.0,
                tier="core",
                prereqs=("Python / Server Programming",),
                why="Clients depend on predictable status codes, idempotency, and CORS security headers.",
                action="Review HTTP semantics (201, 403, 409, 422) and explicit CORS allowlists.",
                exercise="Implement a rate-limited FastAPI endpoint with structured error envelopes.",
            ),
            _req(
                "SQL & Relational Modeling",
                0.25,
                "database_management",
                target=75.0,
                tier="core",
                prereqs=("Python / Server Programming",),
                why="Backend state integrity relies on normalization, constraints, and SQL injection defense.",
                action="Practice parameterized queries, composite UNIQUE constraints, and 3NF schemas.",
                exercise="Design a SQLite/PostgreSQL schema with foreign keys and query tests.",
            ),
            _req(
                "Data Structures & Efficiency",
                0.20,
                "data_structures_algorithms",
                target=70.0,
                tier="advanced",
                prereqs=("Python / Server Programming",),
                why="Choosing the right hash map, queue, or index prevents latency spikes under load.",
                action="Review O(1)/O(log n) lookups, sliding windows, and graph/tree traversals.",
                exercise="Implement a sliding-window rate limiter using a deque in O(1) amortized time.",
            ),
        ),
        relevant_soft_skills=(
            "Structured debugging and root-cause analysis",
            "Security-first engineering communication",
            "Documentation of API contracts",
        ),
        foundational_prerequisites=(
            "Core programming control flow and modular functions",
            "HTTP request/response lifecycle and JSON",
            "Basic relational tables and primary/foreign keys",
        ),
        typical_responsibilities=(
            "Implement validated API endpoints with clean error handling",
            "Design normalized database schemas and parameterized queries",
            "Write automated integration tests and enforce security controls",
        ),
        beginner_projects=(
            "FastAPI REST service with SQLite persistence and Pytest suite",
            "Rate-limited bookmark manager API with structured logging",
        ),
        learning_objectives=(
            "Build layered FastAPI services separating routes, services, and repositories",
            "Enforce input validation, SQL injection defense, and CORS policies",
            "Optimize query indexing and transaction boundaries",
        ),
        interest_tags=(
            "backend",
            "apis",
            "python",
            "databases",
            "web development",
            "software engineering",
        ),
        preferred_assessment_categories=(
            "python_programming",
            "database_management",
            "web_development",
        ),
    ),
    CareerProfileEntry(
        id="fullstack_developer",
        title="Full Stack Developer",
        domain="Software Engineering",
        description=(
            "Delivers end-to-end web applications spanning frontend interfaces, typed API "
            "services, and database persistence."
        ),
        required_technical_skills=(
            _req(
                "Frontend UI & TypeScript",
                0.30,
                "web_development",
                target=75.0,
                tier="core",
                framework=True,
                why="Full stack delivery requires building typed UI flows on top of web fundamentals.",
                action="Practice React + TypeScript state integration; verify framework skills beyond HTTP basics.",
                exercise="Build a typed React master-detail page synced with a FastAPI endpoint.",
            ),
            _req(
                "Backend Python / FastAPI",
                0.25,
                "python_programming",
                target=75.0,
                tier="core",
                framework=True,
                why="Typed server APIs keep validation and business rules authoritative on the backend.",
                action="Build Pydantic-validated FastAPI routers with clean service separation.",
                exercise="Implement a FastAPI CRUD endpoint with 409 conflict and 422 validation tests.",
            ),
            _req(
                "Relational Databases & SQL",
                0.25,
                "database_management",
                target=75.0,
                tier="foundational",
                why="End-to-end features require durable schemas and safe parameterized queries.",
                action="Practice JOINs, aggregations, and non-destructive schema migrations.",
                exercise="Add a persistent history table with indexed lookups in SQLite.",
            ),
            _req(
                "Algorithms & Problem Solving",
                0.20,
                "data_structures_algorithms",
                target=70.0,
                tier="advanced",
                prereqs=("Backend Python / FastAPI",),
                why="Efficient sorting, filtering, and deduplication keep full-stack features responsive.",
                action="Practice hash-based deduplication, sorting keys, and complexity analysis.",
                exercise="Write a deterministic ranking and tie-breaking utility with unit tests.",
            ),
        ),
        relevant_soft_skills=(
            "End-to-end systems ownership",
            "Technical trade-off communication",
            "Cross-layer debugging",
        ),
        foundational_prerequisites=(
            "HTML/CSS/TypeScript fundamentals",
            "Backend language fluency (Python or Node.js)",
            "Relational database basics and Git workflows",
        ),
        typical_responsibilities=(
            "Design cohesive data contracts between frontend and backend services",
            "Implement responsive UI flows backed by validated API endpoints",
            "Maintain automated frontend and backend test coverage",
        ),
        beginner_projects=(
            "Full-stack study tracker with React, FastAPI, and SQLite",
            "Issue tracker supporting filtering, persistence, and error boundaries",
        ),
        learning_objectives=(
            "Connect React SPAs cleanly to REST APIs with proper loading and error states",
            "Design end-to-end validation and security boundaries across client and server",
            "Write automated tests covering both UI components and API endpoints",
        ),
        interest_tags=(
            "full-stack",
            "full-stack web development",
            "web development",
            "product engineering",
            "software engineering",
        ),
        preferred_assessment_categories=(
            "web_development",
            "python_programming",
            "database_management",
        ),
    ),
    CareerProfileEntry(
        id="mobile_app_developer",
        title="Mobile App Developer",
        domain="Software Engineering",
        description=(
            "Creates responsive iOS and Android applications focused on smooth navigation, "
            "offline-friendly state, and mobile API integration."
        ),
        required_technical_skills=(
            _req(
                "Mobile UI Frameworks (Flutter / SwiftUI / Kotlin)",
                0.30,
                "web_development",
                target=75.0,
                tier="advanced",
                framework=True,
                why="Mobile roles rely on framework-specific navigation and lifecycle state beyond web basics.",
                action="Build hands-on mobile screens; general Web Development scores do not prove Flutter mastery.",
                exercise="Build a 2-screen Flutter or native list-to-detail app with local state.",
            ),
            _req(
                "Algorithms & Memory Efficiency",
                0.25,
                "data_structures_algorithms",
                target=75.0,
                tier="core",
                why="Mobile devices have tighter memory and battery budgets for list rendering and caching.",
                action="Practice list paging, O(1) dictionary caching, and tree/graph state lookup.",
                exercise="Implement an LRU cache in Python or TypeScript for offline API responses.",
            ),
            _req(
                "Local Storage & Data Sync",
                0.20,
                "database_management",
                target=70.0,
                tier="foundational",
                why="Offline-capable apps depend on local SQLite schemas and conflict-safe syncing.",
                action="Practice local SQLite queries, unique keys, and idempotent sync payloads.",
                exercise="Design a local SQLite cache table storing timestamped user drafts.",
            ),
            _req(
                "Cross-Platform Scripting",
                0.15,
                "python_programming",
                target=65.0,
                tier="foundational",
                why="Strong scripting fundamentals transfer directly to mobile build tooling and automation.",
                action="Strengthen clean modular functions, async calls, and structured error handling.",
                exercise="Write a mock JSON API client with retry and timeout handling.",
            ),
            _req(
                "User-Centered Communication",
                0.10,
                "communication_skills",
                target=70.0,
                tier="foundational",
                why="Mobile engineers coordinate closely with UX designers and QA on device edge cases.",
                action="Practice concise bug reproduction notes and stakeholder trade-off explanations.",
                exercise="Write release notes and edge-case test checklists for a mobile flow.",
            ),
        ),
        relevant_soft_skills=(
            "Attention to touch ergonomics and mobile UX",
            "Iterative debugging across device sizes",
            "Clear release note communication",
        ),
        foundational_prerequisites=(
            "Object-oriented or component-based programming",
            "Asynchronous networking and JSON parsing",
            "Mobile screen layout and state lifecycle basics",
        ),
        typical_responsibilities=(
            "Build responsive mobile screens across varying viewport dimensions",
            "Persist local app preferences and synchronize cleanly with REST APIs",
            "Profile UI rendering and minimize battery or network overhead",
        ),
        beginner_projects=(
            "Offline-capable flashcard study app with local storage",
            "Campus event explorer consuming a REST feed with search filters",
        ),
        learning_objectives=(
            "Manage mobile navigation stacks and asynchronous loading states",
            "Design resilient offline caching and secure token handling",
            "Test responsive layouts and edge-case network failures",
        ),
        interest_tags=("mobile", "android", "ios", "react native", "flutter", "product engineering"),
        preferred_assessment_categories=("web_development", "data_structures_algorithms"),
    ),
    CareerProfileEntry(
        id="software_engineer",
        title="Software Engineer",
        domain="Software Engineering",
        description=(
            "Applies computer science fundamentals, clean modular architecture, and testing "
            "discipline to build maintainable software systems."
        ),
        required_technical_skills=(
            _req(
                "Data Structures & Algorithms",
                0.35,
                "data_structures_algorithms",
                target=80.0,
                tier="core",
                prereqs=("Programming Fluency (Python)",),
                why="Core CS problem solving governs scalability, latency, and technical interview readiness.",
                action="Practice trees, BFS/DFS, hashing, sorting invariants, and dynamic programming.",
                exercise="Solve 5 graph/DP problems and write complexity annotations + unit tests.",
            ),
            _req(
                "Programming Fluency (Python)",
                0.25,
                "python_programming",
                target=80.0,
                tier="foundational",
                why="Clean modular abstractions and language fluency underpin every software project.",
                action="Master decorators, Protocols, context managers, and automated Pytest suites.",
                exercise="Refactor a procedural script into protocol-based service classes.",
            ),
            _req(
                "System & Database Design",
                0.20,
                "database_management",
                target=75.0,
                tier="advanced",
                prereqs=("Programming Fluency (Python)", "Data Structures & Algorithms"),
                why="Production systems require ACID transactions, indexing discipline, and safe schemas.",
                action="Study 3NF normalization, B-tree index trade-offs, and transaction isolation.",
                exercise="Design a relational schema with cascade deletes and concurrency constraints.",
            ),
            _req(
                "Logical & Analytical Problem Solving",
                0.20,
                "logical_reasoning",
                target=75.0,
                tier="foundational",
                why="Deductive logic prevents subtle invariant violations and flawed assumptions.",
                action="Practice formal conditional logic, contrapositives, and constraint puzzles.",
                exercise="Write property/invariant checklists before implementing a new algorithm.",
            ),
        ),
        relevant_soft_skills=(
            "Constructive code review communication",
            "Systematic troubleshooting",
            "Collaborative design alignment",
        ),
        foundational_prerequisites=(
            "Strong fluency in one general-purpose programming language",
            "Asymptotic time/space complexity and core data structures",
            "Automated unit testing and version control",
        ),
        typical_responsibilities=(
            "Decompose complex requirements into modular, testable components",
            "Analyze algorithmic bottlenecks and maintain reliability",
            "Participate in peer code reviews and architectural design docs",
        ),
        beginner_projects=(
            "CLI task scheduler using priority queues and unit tests",
            "Modular URL shortener service with persistence and collision handling",
        ),
        learning_objectives=(
            "Apply trees, graphs, hashing, and dynamic programming appropriately",
            "Write clean abstractions with interfaces/protocols and high test coverage",
            "Document technical trade-offs clearly for engineering peers",
        ),
        interest_tags=(
            "software engineering",
            "algorithms",
            "systems",
            "backend",
            "product engineering",
        ),
        preferred_assessment_categories=(
            "data_structures_algorithms",
            "python_programming",
            "logical_reasoning",
        ),
    ),
    CareerProfileEntry(
        id="ai_engineer",
        title="AI Engineer",
        domain="Artificial Intelligence",
        description=(
            "Integrates foundation models, retrieval pipelines, evaluation harnesses, and "
            "provider-agnostic AI services into reliable software products."
        ),
        required_technical_skills=(
            _req(
                "Applied AI & LLM Engineering",
                0.35,
                "ai_machine_learning",
                target=80.0,
                tier="advanced",
                prereqs=("Python Service Engineering",),
                framework=True,
                why="Building safe LLM products requires RAG grounding, schema validation, and fallbacks.",
                action="Practice RAG pipelines and strict Pydantic output validation beyond ML theory.",
                exercise="Implement a provider-agnostic AI adapter with timeout and fallback tests.",
            ),
            _req(
                "Python Service Engineering",
                0.25,
                "python_programming",
                target=80.0,
                tier="foundational",
                why="AI orchestration services rely heavily on Python asyncio, typing, and clean wrappers.",
                action="Master async HTTP clients, Protocol interfaces, and structured exception handling.",
                exercise="Wrap an async external API call with strict timeout and fallback logic.",
            ),
            _req(
                "API & Full-Stack Integration",
                0.20,
                "web_development",
                target=70.0,
                tier="core",
                prereqs=("Python Service Engineering",),
                why="Users interact with AI capabilities through validated web APIs and responsive UIs.",
                action="Practice prompt-injection sanitization and loading/error states in web apps.",
                exercise="Expose an AI explanation endpoint with CORS allowlist and rate limiting.",
            ),
            _req(
                "Evaluation & Structured Data",
                0.20,
                "database_management",
                target=70.0,
                tier="core",
                prereqs=("Python Service Engineering",),
                why="Storing prompts, evaluation snapshots, and feedback requires clean relational schemas.",
                action="Design audit tables linking model outputs, timestamps, and fallback flags.",
                exercise="Persist evaluation snapshots in SQLite with indexed client lookups.",
            ),
        ),
        relevant_soft_skills=(
            "Transparent communication of AI limitations",
            "Ethical judgment on model reliability",
            "Experimentation discipline",
        ),
        foundational_prerequisites=(
            "Python programming and REST API development",
            "Understanding of LLM prompting, RAG, and evaluation metrics",
            "JSON schema validation and error handling",
        ),
        typical_responsibilities=(
            "Build provider-agnostic AI adapters with timeouts and deterministic fallbacks",
            "Design prompt-injection defenses and strict output schema validation",
            "Create evaluation suites measuring quality, latency, and failure modes",
        ),
        beginner_projects=(
            "Document Q&A assistant using RAG with citation verification",
            "Structured recommendation explainer with schema validation and fallback",
        ),
        learning_objectives=(
            "Implement AIProviderPort-style abstractions separating domain logic from LLM vendors",
            "Build quantitative evaluation benchmarks for AI outputs",
            "Prevent hallucinations and prompt injection via strict validation boundaries",
        ),
        interest_tags=(
            "ai",
            "applied ai engineering",
            "artificial intelligence",
            "llm",
            "generative ai",
        ),
        preferred_assessment_categories=(
            "ai_machine_learning",
            "python_programming",
            "web_development",
        ),
    ),
    CareerProfileEntry(
        id="machine_learning_engineer",
        title="Machine Learning Engineer",
        domain="Artificial Intelligence",
        description=(
            "Develops, trains, evaluates, and productionizes predictive ML pipelines with "
            "rigorous validation against data leakage and drift."
        ),
        required_technical_skills=(
            _req(
                "Machine Learning & Generalization",
                0.35,
                "ai_machine_learning",
                target=80.0,
                tier="core",
                prereqs=("Python Scientific Computing", "Probability & Quantitative Math"),
                why="Preventing overfitting, leakage, and skewed-metric traps is central to ML engineering.",
                action="Practice cross-validation pipelines, precision/recall trade-offs, and regularization.",
                exercise="Build a leak-free train/val/test evaluation script on an imbalanced dataset.",
            ),
            _req(
                "Python Scientific Computing",
                0.25,
                "python_programming",
                target=75.0,
                tier="foundational",
                why="ML pipelines depend on clean, memory-safe Python data processing and generators.",
                action="Strengthen Python iterators, context managers, and modular package design.",
                exercise="Write a streaming dataset validator using Python generators and Pytest.",
            ),
            _req(
                "Probability & Quantitative Math",
                0.20,
                "quantitative_aptitude",
                target=75.0,
                tier="foundational",
                why="Bayes' theorem, weighted metrics, and conditional probability govern model evaluation.",
                action="Review conditional probability, Bayes updates, and weighted metric calculations.",
                exercise="Compute precision, recall, and posterior probability manually from a confusion matrix.",
            ),
            _req(
                "Algorithms & Complexity",
                0.20,
                "data_structures_algorithms",
                target=75.0,
                tier="advanced",
                prereqs=("Python Scientific Computing",),
                why="Efficient feature indexing, tree search, and batching keep training/inference scalable.",
                action="Practice time/space complexity analysis and graph/tree data structures.",
                exercise="Benchmark O(n^2) vs O(n log n) feature-matching implementations.",
            ),
        ),
        relevant_soft_skills=(
            "Scientific rigor in error analysis",
            "Clear explanation of model assumptions",
            "Reproducible experiment documentation",
        ),
        foundational_prerequisites=(
            "Python proficiency and linear algebra/probability basics",
            "Train/validation/test splitting and overfitting prevention",
            "Data preprocessing pipelines",
        ),
        typical_responsibilities=(
            "Build reproducible feature pipelines free from data leakage",
            "Select evaluation metrics aligned with class balance and domain risk",
            "Package models into reproducible inference services",
        ),
        beginner_projects=(
            "End-to-end tabular classifier using cross-validation pipelines",
            "Error-analysis notebook comparing regularized linear vs tree baselines",
        ),
        learning_objectives=(
            "Prevent data leakage across preprocessing and cross-validation folds",
            "Evaluate imbalanced classifiers using precision, recall, F1, and calibration",
            "Bridge experimental notebooks into clean, tested Python modules",
        ),
        interest_tags=(
            "machine learning",
            "applied ai engineering",
            "ai",
            "deep learning",
            "data science",
        ),
        preferred_assessment_categories=(
            "ai_machine_learning",
            "python_programming",
            "quantitative_aptitude",
        ),
    ),
    CareerProfileEntry(
        id="data_scientist",
        title="Data Scientist",
        domain="Data & Analytics",
        description=(
            "Extracts actionable insights through statistical modeling, hypothesis testing, "
            "predictive experiments, and stakeholder storytelling."
        ),
        required_technical_skills=(
            _req(
                "Statistical & Quantitative Reasoning",
                0.30,
                "quantitative_aptitude",
                target=80.0,
                tier="foundational",
                why="Sound hypothesis testing and probability prevent false experimental conclusions.",
                action="Practice conditional probability, weighted means, and Bayesian reasoning.",
                exercise="Analyze an A/B experiment dataset and calculate confidence intervals.",
            ),
            _req(
                "Machine Learning Modeling",
                0.25,
                "ai_machine_learning",
                target=75.0,
                tier="advanced",
                prereqs=("Statistical & Quantitative Reasoning", "Python Data Analysis"),
                why="Interpretable predictive models help quantify feature signals and uncertainty.",
                action="Study bias-variance trade-offs, regularization, and imbalanced evaluation metrics.",
                exercise="Compare a baseline logistic classifier against a regularized variant.",
            ),
            _req(
                "Python Data Analysis",
                0.25,
                "python_programming",
                target=75.0,
                tier="foundational",
                why="Reproducible analysis workflows require clean Python functions and data structures.",
                action="Practice dictionary aggregations, list comprehensions, and modular scripts.",
                exercise="Write a reusable Python summary-statistics script with unit tests.",
            ),
            _req(
                "SQL Data Extraction",
                0.20,
                "database_management",
                target=70.0,
                tier="core",
                why="Data scientists extract clean cohorts directly from relational warehouses.",
                action="Practice LEFT JOINs, GROUP BY/HAVING, and cohort filtering in SQL.",
                exercise="Write SQL queries extracting weekly active student cohorts.",
            ),
        ),
        relevant_soft_skills=(
            "Translating statistical findings for non-technical stakeholders",
            "Critical evaluation of correlation vs causation",
            "Clear visual storytelling",
        ),
        foundational_prerequisites=(
            "Descriptive statistics, probability, and Bayes' theorem",
            "Python scripting and SQL querying",
            "Experimental design basics",
        ),
        typical_responsibilities=(
            "Formulate measurable hypotheses and design A/B or observational analyses",
            "Build interpretable baseline models and quantify uncertainty",
            "Present clear findings with explicit limitations to product teams",
        ),
        beginner_projects=(
            "Exploratory analysis of open educational datasets with confidence intervals",
            "Customer churn baseline model with precision/recall trade-off report",
        ),
        learning_objectives=(
            "Distinguish causal mechanisms from confounding correlations",
            "Communicate quantitative trade-offs clearly to product stakeholders",
            "Combine SQL querying with reproducible Python notebooks",
        ),
        interest_tags=("data science", "statistics", "analytics", "machine learning", "ai"),
        preferred_assessment_categories=(
            "quantitative_aptitude",
            "ai_machine_learning",
            "python_programming",
        ),
    ),
    CareerProfileEntry(
        id="data_analyst",
        title="Data Analyst",
        domain="Data & Analytics",
        description=(
            "Transforms operational datasets into clean metrics, SQL reports, and clear "
            "dashboards supporting business and educational decisions."
        ),
        required_technical_skills=(
            _req(
                "SQL Querying & Aggregation",
                0.35,
                "database_management",
                target=80.0,
                tier="foundational",
                why="Accurate SQL joins and grouped aggregations form the backbone of analytics reporting.",
                action="Practice multi-table JOINs, HAVING filters, and NULL-safe aggregations.",
                exercise="Write 5 SQL queries analyzing completion rates across student cohorts.",
            ),
            _req(
                "Quantitative & Metric Analysis",
                0.30,
                "quantitative_aptitude",
                target=75.0,
                tier="foundational",
                why="Percentages, weighted averages, and rate calculations prevent metric misinterpretation.",
                action="Drill successive percentage changes, weighted means, and ratios.",
                exercise="Build a metric validation sheet cross-checking weighted vs raw averages.",
            ),
            _req(
                "Logical Problem Breakdown",
                0.15,
                "logical_reasoning",
                target=70.0,
                tier="core",
                prereqs=("Quantitative & Metric Analysis",),
                why="Distinguishing correlation from confounding causes protects decision quality.",
                action="Practice causal reasoning and data-quality anomaly checks.",
                exercise="Audit a sample report for confounding bias and missing-data edge cases.",
            ),
            _req(
                "Stakeholder Reporting",
                0.20,
                "communication_skills",
                target=75.0,
                tier="core",
                prereqs=("SQL Querying & Aggregation",),
                why="Insights only create impact when communicated clearly to non-technical teams.",
                action="Practice concise executive summaries framing metrics and limitations.",
                exercise="Write a 1-page summary translating SQL findings into 3 next steps.",
            ),
        ),
        relevant_soft_skills=(
            "Audience-aware visual and written reporting",
            "Skepticism toward messy or biased data",
            "Structured requirement clarification",
        ),
        foundational_prerequisites=(
            "SQL SELECT, JOIN, GROUP BY, and HAVING fluency",
            "Percentages, ratios, weighted averages, and basic statistics",
            "Spreadsheet or visualization literacy",
        ),
        typical_responsibilities=(
            "Write accurate SQL aggregations to answer product and operations questions",
            "Audit data quality, missing values, and metric definitions",
            "Deliver concise executive summaries backed by charts",
        ),
        beginner_projects=(
            "SQL cohort retention report with interactive dashboard charts",
            "Public transit or university course enrollment analytics study",
        ),
        learning_objectives=(
            "Master multi-table SQL joins, window functions, and aggregation accuracy",
            "Design clutter-free charts avoiding misleading scales",
            "Frame analytical findings as clear, actionable recommendations",
        ),
        interest_tags=("data analytics", "data & analytics engineering", "sql", "bi", "reporting"),
        preferred_assessment_categories=(
            "database_management",
            "quantitative_aptitude",
            "communication_skills",
        ),
    ),
    CareerProfileEntry(
        id="data_engineer",
        title="Data Engineer",
        domain="Data & Analytics",
        description=(
            "Builds reliable, testable ETL/ELT pipelines, relational schemas, and scalable "
            "data storage architectures."
        ),
        required_technical_skills=(
            _req(
                "Database Systems & Modeling",
                0.35,
                "database_management",
                target=80.0,
                tier="foundational",
                why="Data pipelines require sound normalization, indexing, and ACID transaction safety.",
                action="Practice 3NF design, B-tree index trade-offs, and upsert patterns.",
                exercise="Design an idempotent SQLite warehouse table with composite unique keys.",
            ),
            _req(
                "Python Pipeline Engineering",
                0.30,
                "python_programming",
                target=80.0,
                tier="core",
                prereqs=("Database Systems & Modeling",),
                why="Streaming and batch ingestion scripts depend on generators and safe resource cleanup.",
                action="Practice generator pipelines, context managers, and defensive error handling.",
                exercise="Build a memory-bounded JSON-to-SQLite ingestion script using generators.",
            ),
            _req(
                "Algorithms & Batch Efficiency",
                0.20,
                "data_structures_algorithms",
                target=75.0,
                tier="advanced",
                prereqs=("Python Pipeline Engineering",),
                why="Deduplicating and sorting large batches efficiently keeps ETL windows predictable.",
                action="Review hashing, merge-sort external patterns, and DAG topological ordering.",
                exercise="Implement a topological task-dependency sorter for ETL jobs.",
            ),
            _req(
                "Analytical Pipeline Logic",
                0.15,
                "logical_reasoning",
                target=70.0,
                tier="foundational",
                why="Deductive constraint checking catches upstream schema drift early.",
                action="Practice formal edge-case validation and dependency ordering.",
                exercise="Write schema-contract assertions rejecting malformed batch rows.",
            ),
        ),
        relevant_soft_skills=(
            "Reliability mindset for data contracts",
            "Clear documentation of schema lineage",
            "Cross-team coordination with analysts and ML teams",
        ),
        foundational_prerequisites=(
            "Relational database normalization (3NF) and indexing",
            "Python file processing, generators, and error handling",
            "SQL query tuning fundamentals",
        ),
        typical_responsibilities=(
            "Design normalized and analytical schemas with data-quality checks",
            "Build idempotent Python ingestion pipelines handling malformed records",
            "Optimize query performance and storage partitioning",
        ),
        beginner_projects=(
            "Automated CSV/JSON ingestion pipeline into SQLite with schema validation",
            "Idempotent weather or finance ETL pipeline with Pytest checks",
        ),
        learning_objectives=(
            "Implement memory-efficient streaming and generator-based transforms in Python",
            "Design database indexes and constraints for integrity and speed",
            "Test pipeline idempotency and failure recovery",
        ),
        interest_tags=(
            "data engineering",
            "data & analytics engineering",
            "etl",
            "databases",
            "python",
        ),
        preferred_assessment_categories=(
            "database_management",
            "python_programming",
            "data_structures_algorithms",
        ),
    ),
    CareerProfileEntry(
        id="cybersecurity_analyst",
        title="Cybersecurity Analyst",
        domain="Security & Infrastructure",
        description=(
            "Protects applications and systems by auditing authentication, access controls, "
            "input validation, and threat vectors."
        ),
        required_technical_skills=(
            _req(
                "Web & Application Security",
                0.30,
                "web_development",
                target=80.0,
                tier="core",
                why="Preventing XSS, CORS misconfigurations, and secret exposure is core to AppSec.",
                action="Audit CORS allowlists, XSS escaping, and frontend secret boundaries.",
                exercise="Review a FastAPI + React app against OWASP Top 10 controls.",
            ),
            _req(
                "Database Security & SQL Defense",
                0.25,
                "database_management",
                target=80.0,
                tier="foundational",
                why="Parameterized queries and Row-Level Security stop injection and data leaks.",
                action="Practice SQL injection defense and PostgreSQL RLS policy verification.",
                exercise="Audit SQL queries for string interpolation and enforce parameter binding.",
            ),
            _req(
                "Threat & Logical Analysis",
                0.25,
                "logical_reasoning",
                target=75.0,
                tier="foundational",
                why="Threat modeling relies on rigorous contrapositive and modal reasoning.",
                action="Practice deductive gateway-bypass analysis and edge-case reasoning.",
                exercise="Map trust boundaries and attack paths for an assessment API.",
            ),
            _req(
                "Security Scripting (Python)",
                0.20,
                "python_programming",
                target=70.0,
                tier="advanced",
                prereqs=("Web & Application Security", "Database Security & SQL Defense"),
                why="Automating secret scans and security regression tests multiplies analyst coverage.",
                action="Write Python security check scripts using regex, hashing, and Pytest.",
                exercise="Build a CI secret-pattern scanner checking staged repo files.",
            ),
        ),
        relevant_soft_skills=(
            "Calm, factual incident communication",
            "Adversarial thinking and attention to edge cases",
            "Ethical responsibility and confidentiality",
        ),
        foundational_prerequisites=(
            "HTTP, CORS, XSS, and authentication basics",
            "SQL injection prevention and database permissions",
            "Linux/CLI and Python scripting basics",
        ),
        typical_responsibilities=(
            "Audit web APIs for broken access control, injection, and secret leaks",
            "Review logs and alerts using structured deductive reasoning",
            "Document remediation steps clearly for engineering teams",
        ),
        beginner_projects=(
            "Static secret & .env hygiene scanner in Python",
            "Security audit checklist & automated test suite for a FastAPI app",
        ),
        learning_objectives=(
            "Identify and mitigate OWASP Top 10 web vulnerabilities",
            "Verify session isolation, rate limits, and parameterized database queries",
            "Write clear, reproducible vulnerability reports",
        ),
        interest_tags=(
            "cybersecurity",
            "application security",
            "security",
            "privacy",
            "infosec",
        ),
        preferred_assessment_categories=(
            "web_development",
            "database_management",
            "logical_reasoning",
        ),
    ),
    CareerProfileEntry(
        id="cloud_engineer",
        title="Cloud Engineer",
        domain="Security & Infrastructure",
        description=(
            "Architects dependable cloud environments, networking boundaries, managed "
            "databases, and scalable service deployments."
        ),
        required_technical_skills=(
            _req(
                "Python & Automation Scripting",
                0.30,
                "python_programming",
                target=75.0,
                tier="foundational",
                why="Infrastructure automation and health probes rely on clean Python tooling.",
                action="Practice context managers, CLI scripting, and async health checks.",
                exercise="Write a Python health-probe script validating /api/v1/health responses.",
            ),
            _req(
                "Web Networking & APIs",
                0.25,
                "web_development",
                target=75.0,
                tier="core",
                prereqs=("Python & Automation Scripting",),
                why="Cloud gateways require precise CORS, HTTP status, and TLS boundary setups.",
                action="Review CORS headers, reverse-proxy routing, and environment isolation.",
                exercise="Configure strict CORS allowlists and security headers for a 2-tier app.",
            ),
            _req(
                "Managed Databases & Storage",
                0.25,
                "database_management",
                target=75.0,
                tier="core",
                prereqs=("Python & Automation Scripting",),
                why="Cloud persistence depends on connection pooling, indexing, and RLS policies.",
                action="Study managed PostgreSQL isolation, backups, and migration safety.",
                exercise="Write a non-destructive SQLite-to-PostgreSQL schema compatibility check.",
            ),
            _req(
                "Systems Troubleshooting",
                0.20,
                "logical_reasoning",
                target=75.0,
                tier="advanced",
                prereqs=("Web Networking & APIs",),
                why="Root-causing distributed startup and dependency failures requires deductive rigor.",
                action="Practice dependency-order reasoning and systematic fault isolation.",
                exercise="Trace a simulated service startup failure across logs and health checks.",
            ),
        ),
        relevant_soft_skills=(
            "Clear operational runbook writing",
            "Cost and reliability trade-off communication",
            "Cross-team incident coordination",
        ),
        foundational_prerequisites=(
            "HTTP/DNS/TLS networking fundamentals",
            "Environment-based configuration and secret management",
            "Linux shell and Python automation basics",
        ),
        typical_responsibilities=(
            "Configure environment isolation, CORS, and least-privilege access policies",
            "Monitor service health endpoints and database availability",
            "Automate repeatable infrastructure provisioning",
        ),
        beginner_projects=(
            "Containerized FastAPI + React multi-service setup with health checks",
            "Automated backup and health-probe CLI utility in Python",
        ),
        learning_objectives=(
            "Design 12-factor environment configuration without hardcoded secrets",
            "Understand managed PostgreSQL, object storage, and VPC boundaries",
            "Implement structured logging and observability checks",
        ),
        interest_tags=("cloud", "cloud & devops", "infrastructure", "aws", "gcp", "azure"),
        preferred_assessment_categories=(
            "python_programming",
            "web_development",
            "database_management",
        ),
    ),
    CareerProfileEntry(
        id="devops_engineer",
        title="DevOps Engineer",
        domain="Security & Infrastructure",
        description=(
            "Streamlines CI/CD pipelines, automated testing gates, container builds, and "
            "reliable software release workflows."
        ),
        required_technical_skills=(
            _req(
                "Automation & Tooling (Python)",
                0.30,
                "python_programming",
                target=75.0,
                tier="foundational",
                why="CI/CD helpers, release checks, and linters require dependable scripting.",
                action="Practice modular Python scripts, subprocess checks, and error handling.",
                exercise="Write a Python pre-release script verifying Ruff, Pytest, and Vite build.",
            ),
            _req(
                "Web Deployment & Diagnostics",
                0.25,
                "web_development",
                target=75.0,
                tier="core",
                prereqs=("Automation & Tooling (Python)",),
                why="Safe frontend/backend releases depend on build env separation and health endpoints.",
                action="Verify VITE_* build boundaries, CORS configs, and static bundle checks.",
                exercise="Audit a production Vite build ensuring zero backend secrets are bundled.",
            ),
            _req(
                "Database Migrations & Safety",
                0.20,
                "database_management",
                target=75.0,
                tier="advanced",
                prereqs=("Automation & Tooling (Python)",),
                why="Non-destructive migrations protect live user data during deployments.",
                action="Practice idempotent CREATE TABLE IF NOT EXISTS and rollback safety.",
                exercise="Test schema initialization against an existing populated SQLite database.",
            ),
            _req(
                "Root-Cause Logic",
                0.15,
                "logical_reasoning",
                target=70.0,
                tier="foundational",
                why="Pipeline failures require fast, accurate deduction of failing conditions.",
                action="Practice contrapositive logic and multi-stage pipeline failure triage.",
                exercise="Diagnose failing CI gate ordering across lint, test, and build stages.",
            ),
            _req(
                "Cross-Team Release Communication",
                0.10,
                "communication_skills",
                target=70.0,
                tier="core",
                why="DevOps engineers coordinate release readiness and blameless postmortems.",
                action="Practice structured blocker summaries and clear release handoff notes.",
                exercise="Draft a concise release checklist and post-incident summary.",
            ),
        ),
        relevant_soft_skills=(
            "Collaborative release coordination",
            "Blameless postmortem communication",
            "Discipline in automation quality gates",
        ),
        foundational_prerequisites=(
            "Git branching and CI workflow concepts",
            "Scripting in Python/Bash and package managers",
            "Automated linters and test runners",
        ),
        typical_responsibilities=(
            "Maintain CI pipelines running ESLint, Ruff, type checks, and test suites",
            "Automate safe schema migrations and rollback procedures",
            "Improve developer experience and deployment reliability",
        ),
        beginner_projects=(
            "GitHub Actions CI pipeline running frontend + backend tests and builds",
            "Pre-commit secret scanner and release health verification script",
        ),
        learning_objectives=(
            "Build deterministic CI/CD gates catching regressions before merge",
            "Design zero-downtime migration patterns and health checks",
            "Coordinate smooth release handoffs across developers",
        ),
        interest_tags=("devops", "cloud & devops", "ci/cd", "automation", "sre"),
        preferred_assessment_categories=(
            "python_programming",
            "web_development",
            "logical_reasoning",
        ),
    ),
    CareerProfileEntry(
        id="ui_ux_designer",
        title="UI/UX Designer",
        domain="Design & Product",
        description=(
            "Designs intuitive, accessible user journeys, information hierarchies, and "
            "design systems grounded in user clarity."
        ),
        required_technical_skills=(
            _req(
                "Web UI & Accessibility Foundations",
                0.40,
                "web_development",
                target=75.0,
                tier="foundational",
                why="Accessible semantics, contrast, and responsive layouts ensure designs work for everyone.",
                action="Study semantic buttons, keyboard focus order, and responsive mobile breakpoints.",
                exercise="Audit a web dashboard at 390px and 1280px for accessibility and overflow.",
            ),
            _req(
                "Stakeholder & User Communication",
                0.35,
                "communication_skills",
                target=80.0,
                tier="core",
                why="Designers clarify ambiguous requirements and present evidence-backed UX rationales.",
                action="Practice active listening, structured design critiques, and user interview framing.",
                exercise="Write a design rationale explaining onboarding step reduction.",
            ),
            _req(
                "Information Architecture Logic",
                0.25,
                "logical_reasoning",
                target=70.0,
                tier="core",
                prereqs=("Web UI & Accessibility Foundations",),
                why="Consistent navigation flows require clean categorization and state logic.",
                action="Practice flow-state mapping across empty, loading, error, and success states.",
                exercise="Map a multi-state user journey diagram for skill gap analysis.",
            ),
        ),
        relevant_soft_skills=(
            "Empathetic user interviewing and active listening",
            "Concise design rationale presentation",
            "Iterative receptiveness to usability feedback",
        ),
        foundational_prerequisites=(
            "Visual hierarchy, typography, and color contrast principles",
            "Wireframing user flows and edge-case states (loading/empty/error)",
            "Basic HTML/CSS accessibility constraints",
        ),
        typical_responsibilities=(
            "Map multi-step onboarding and dashboard flows for clarity",
            "Define consistent component tokens, spacing, and accessible states",
            "Collaborate closely with frontend engineers during implementation",
        ),
        beginner_projects=(
            "Accessible multi-step onboarding prototype with mobile breakpoints",
            "Design system specification for an education SaaS dashboard",
        ),
        learning_objectives=(
            "Design complete states: happy path, loading, empty, error, and mobile",
            "Communicate design decisions clearly using user-outcome criteria",
            "Partner effectively with React/Tailwind engineers",
        ),
        interest_tags=("ui/ux", "design", "product design", "ux", "product engineering", "frontend"),
        preferred_assessment_categories=(
            "communication_skills",
            "web_development",
            "logical_reasoning",
        ),
    ),
    CareerProfileEntry(
        id="software_qa_engineer",
        title="Software QA Engineer",
        domain="Software Engineering",
        description=(
            "Ensures software correctness, edge-case coverage, API contract integrity, and "
            "accessible UI behavior through automated and exploratory testing."
        ),
        required_technical_skills=(
            _req(
                "Test Automation (Python / Pytest)",
                0.30,
                "python_programming",
                target=75.0,
                tier="core",
                framework=True,
                why="Automated API and regression suites require Pytest fixtures and Python fluency.",
                action="Build Pytest suites beyond core Python syntax to verify automated testing mastery.",
                exercise="Write Pytest fixtures testing happy-path, 409 conflict, and 422 validation.",
            ),
            _req(
                "Web & UI Testing",
                0.25,
                "web_development",
                target=75.0,
                tier="core",
                why="QA engineers verify HTTP contracts, console cleanliness, and responsive UI states.",
                action="Practice browser DOM checks, HTTP status assertions, and mobile overflow checks.",
                exercise="Verify a React page with Vitest + React Testing Library mocked fetch.",
            ),
            _req(
                "Edge-Case & Deductive Reasoning",
                0.25,
                "logical_reasoning",
                target=80.0,
                tier="foundational",
                why="Finding subtle logic flaws and boundary bugs depends on systematic deduction.",
                action="Practice equivalence partitioning, boundary values, and contrapositive reasoning.",
                exercise="Design a 10-case boundary test matrix for an adaptive assessment engine.",
            ),
            _req(
                "Bug Reporting & QA Communication",
                0.20,
                "communication_skills",
                target=75.0,
                tier="foundational",
                why="Reproducible defect reports and constructive PR feedback accelerate fixes.",
                action="Practice writing concise reproduction steps with expected vs actual evidence.",
                exercise="Write a structured defect report with payload, status code, and UI screenshot notes.",
            ),
        ),
        relevant_soft_skills=(
            "Clear, reproducible bug reporting",
            "Constructive collaboration with developers",
            "Methodical boundary-case curiosity",
        ),
        foundational_prerequisites=(
            "HTTP status codes and API contract verification",
            "Unit and integration testing concepts (Pytest / Vitest)",
            "Understanding of race conditions and input validation",
        ),
        typical_responsibilities=(
            "Design test matrices covering valid, invalid, duplicate, and boundary cases",
            "Automate API regression tests and UI component assertions",
            "Verify responsive layouts and console/network cleanliness",
        ),
        beginner_projects=(
            "Automated API contract and boundary-validation test suite with Pytest",
            "End-to-end UI test suite verifying form validation and error states",
        ),
        learning_objectives=(
            "Write deterministic automated tests covering security and edge cases",
            "Document reproducible defect steps with expected vs actual behavior",
            "Prevent regressions across frontend and backend releases",
        ),
        interest_tags=("qa", "testing", "quality assurance", "automation", "software engineering"),
        preferred_assessment_categories=(
            "python_programming",
            "web_development",
            "logical_reasoning",
            "communication_skills",
        ),
    ),
)

CAREERS_BY_ID: dict[str, CareerProfileEntry] = {c.id: c for c in CAREER_CATALOG}


def validate_career_catalog() -> None:
    """Ensure all 15 careers have valid weights, targets, and blueprint fields."""
    if len(CAREER_CATALOG) < 15:
        raise ValueError("Career catalog must contain at least 15 curated career paths.")
    seen_ids: set[str] = set()
    for career in CAREER_CATALOG:
        if career.id in seen_ids:
            raise ValueError(f"Duplicate career ID: {career.id}")
        seen_ids.add(career.id)
        total_weight = round(sum(req.weight for req in career.required_technical_skills), 4)
        if abs(total_weight - 1.0) > 0.01:
            raise ValueError(
                f"Career '{career.id}' technical weights must sum to 1.0 (got {total_weight})."
            )
        for req in career.required_technical_skills:
            if not (50.0 <= req.required_proficiency <= 100.0):
                raise ValueError(
                    f"Skill '{req.skill}' in '{career.id}' has invalid required_proficiency."
                )
            if not req.why_it_matters or not req.recommended_action or not req.practical_exercise:
                raise ValueError(f"Skill '{req.skill}' in '{career.id}' missing guidance text.")
        if (
            not career.description
            or not career.relevant_soft_skills
            or not career.foundational_prerequisites
            or not career.typical_responsibilities
            or not career.beginner_projects
            or not career.learning_objectives
        ):
            raise ValueError(f"Career '{career.id}' is missing required blueprint fields.")


validate_career_catalog()
