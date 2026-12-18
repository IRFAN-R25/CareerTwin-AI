# CareerTwin AI — System Architecture (`v0.10.0`)

**Team:** BUG SLAYERS (`SNAPDRAGON 2026 – Global Hackathon`)  
**Core Engine:** `Assess → Recommend → Learn → Improve → Adapt`

## 1. High-Level Monorepo Architecture
```text
CareerTwin_AI/
├── frontend/                   # React 18 + Vite 5 + TypeScript (strict) + Tailwind CSS SPA
│   ├── src/app/                # React Router v7 lazy-loaded routes, AuthContext, BackendStatusContext
│   ├── src/components/         # AppShell (collapsible/sticky sidebar, skip links), UI primitives, AIModeBadge
│   ├── src/features/           # 11 modular pages (Landing, Auth, Onboarding, Dashboard, Analytics, Careers, Assessment, Roadmap, Interview, Resume, Mentor, Settings)
│   └── src/services/           # Typed fetch wrapper attaching verified JWTs & SSE streaming
├── backend/                    # Python 3.12 + FastAPI + Pydantic v2 API (v0.10.0)
│   ├── app/core/               # Fail-closed Settings, RSA-JWKS/Supabase JWKS verification, rate limiting, logging, error envelopes
│   ├── app/data/               # Curated 72-question adaptive bank, 15-career knowledge base, interview rubric bank
│   ├── app/repositories/       # Repository Ports + SQLite adapters (dev/test) + PostgreSQL RLS adapters (prod)
│   ├── app/services/           # Deterministic engines, AIOrchestrator, grounding validators, intelligence profile, Analytics, Mentor
│   └── tests/                  # 57 Pytest unit, integration, security, and performance tests + ai_eval_dataset.json
├── supabase/migrations/        # Versioned DDL & FORCE ROW LEVEL SECURITY migrations (0001–0003 + rollbacks)
├── docs/                       # Audit, deployment, demo, testing, and phase completion documentation
└── tests/                      # Cross-repository hygiene and secret scan contracts
```

## 2. Backend Layered Design
1. **Authentication & Tenant Isolation (`app/core/auth.py`)**: Derives `AuthenticatedUser` exclusively from asymmetric RS256/ES256/EdDSA JWT signatures (`iss`, `aud`, `exp`, `nbf`, `sub`, `role == 'authenticated'`). In `staging`/`production`, Settings fail closed unless `SUPABASE_URL` (`https://`) and `DATABASE_URL` (production) are configured.
2. **Authoritative Deterministic Engines**:
   - **Adaptive Assessment**: Rule-based 8-domain, 3-difficulty pool; answers are validated server-side and never exposed prior to submission.
   - **Career Recommendations**: Hybrid scoring (`40%` assessment, `25%` interest, `15%` preference, `10%` experience, `10%` prerequisites) across 15 curated career blueprints; unassessed skills remain explicitly unknown.
   - **Skill Gap & Adaptive Roadmap**: Prerequisite-ordered gap priorities and daily-budget weekly tasks that preserve completed tasks across reassessments.
   - **Mock Interview & Resume Analyzer**: Deterministic keyword/rubric baseline + in-memory untrusted `.pdf`/`.txt` parsing (`MAX_RESUME_BYTES = 5 MB`, no raw file or contact PII persistence).
   - **Student Analytics (`AnalyticsService`)**: Account-scoped aggregation of real historical assessments, deltas, alignment comparisons, and prep trends without fabricated series.
3. **AI Orchestration & Grounding (`AIOrchestrator`, `grounding.py`, `intelligence_profile.py`)**:
   - Provider-independent routing (`none | mock | openai | gemini`) behind circuit breakers, bounded exponential retries, per-minute/daily budgets, Pydantic schemas, catalog validation, PII redaction, and prompt-injection filtering.
   - **AI Career Mentor (`/api/v1/mentor/*`)**: Read-only advisory assistant returning cited internal `evidence_id` references over JSON or SSE streaming.

## 3. Repository Abstraction & Cloud Compatibility
Business logic calls typed `Protocol` ports (`AssessmentRepositoryPort`, `CareerRepositoryPort`, `SkillGapRepositoryPort`, `RoadmapRepositoryPort`, `InterviewRepositoryPort`, `ResumeRepositoryPort`, `AIRepositoryPort`, `AuthRepositoryPort`). SQLite handles local isolated development; `Postgres*Repository` adapters execute `SET LOCAL ROLE authenticated` + `set_config('request.jwt.claims', ...)` per transaction so Supabase PostgreSQL Row-Level Security enforces database-level isolation.
