# CareerTwin AI

**Team Name:** BUG SLAYERS  
**Hackathon:** SNAPDRAGON 2026 – Global Hackathon  
**Problem Statement 03:** AI-Based Education & Career Guidance  
**Submission Deadline:** December 20, 2026, 11:19 PM IST  

## Official Problem Statement

Create an AI-powered platform that provides personalized learning paths, career recommendations, skill assessments, and job preparation support.

## Project Overview

**CareerTwin AI** is a responsive, production-oriented education and career guidance platform designed to continuously adapt to each student's skills, academic context, career goals, and assessment performance using the **Adaptive Career Intelligence Engine**:

`Assess → Recommend → Learn → Improve → Adapt`

**Current Milestone:** **Phase 8 — Advanced AI Intelligence & Personalized Career Mentor** (`v0.8.0` Complete; Phases 1–8 verified locally).

## Technology Stack

- **Frontend:** React 18, Vite, TypeScript (`strict: true`), Tailwind CSS, React Router v6, Lucide React, Recharts
- **Backend:** Python 3.12, FastAPI, Pydantic v2, pydantic-settings, Uvicorn
- **Database & Auth (Phase 2 Planned):** Supabase PostgreSQL + Supabase Auth (with Row-Level Security)
- **Testing:** Vitest, React Testing Library, Pytest
- **Code Quality:** ESLint (strict TypeScript rules), TypeScript `tsc`, Ruff

## Architecture Overview

```text
careertwin-ai/
├── frontend/               # React + Vite + TypeScript SaaS UI
│   ├── src/
│   │   ├── app/            # Router & live BackendStatusContext
│   │   ├── components/     # Reusable UI primitives & AppShell / PublicLayout
│   │   ├── config/         # Environment-based API URL configuration
│   │   ├── data/           # Isolated Phase 1 preview data (no fabricated AI)
│   │   ├── features/       # All 10 domain route pages
│   │   ├── schemas/        # Client-side form validation helpers
│   │   ├── services/       # API client, health service, auth interface
│   │   └── types/          # Shared TypeScript domain contracts
├── backend/                # Modular FastAPI service
│   ├── app/
│   │   ├── api/v1/         # /api/v1/health and /api/v1/version endpoints
│   │   ├── core/           # Config, structured JSON logging, exception handlers
│   │   ├── schemas/        # Pydantic response & error envelopes
│   │   └── services/       # Provider-agnostic AIProviderPort & DatabasePort
│   └── tests/              # Pytest API & security/config test suite
├── supabase/               # Phase 2 planned schema & RLS migration SQL
├── docs/                   # Architecture & Security documentation
└── tests/                  # Monorepo contract & hygiene checks
```

See [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md) and [docs/SECURITY.md](./docs/SECURITY.md) for detailed design decisions and security controls.

## Installation & Environment Configuration

### Prerequisites
- Node.js 20+ (verified with v24.11.1) and npm
- Python 3.11+ (verified with 3.12.10)

### 1. Backend Setup
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
Copy-Item .env.example .env
```

### 2. Frontend Setup
```powershell
cd frontend
npm install
Copy-Item .env.example .env
```

> **Security Note:** Never commit `.env` files. Only public `VITE_*` variables belong in `frontend/.env`. Keep all future AI and database secrets strictly in `backend/.env`.

## Local Development Commands

Run backend and frontend in separate terminals:

```powershell
# Terminal 1 — Backend (http://127.0.0.1:8000)
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 — Frontend (http://127.0.0.1:5173)
cd frontend
npm run dev
```

## Testing & Quality Commands

```powershell
# Backend lint & tests
cd backend
.\.venv\Scripts\ruff.exe check app tests
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m pytest ..\tests

# Frontend lint, typecheck, unit tests & production build
cd frontend
npm run lint
npm run typecheck
npm test
npm run build
```

## Current Implementation Status (Phase 8 — `v0.8.0`)

- **Implemented & Verified Locally (Phases 1–8):**
  - Adaptive Skill Assessments (8 domains, 72 questions) with deterministic difficulty scaling and SQLite/PostgreSQL persistence.
  - 15-Career Knowledge Base, explainable Hybrid Recommendation Engine, Skill Gap Engine, Adaptive Roadmap Engine, Mock Interview, and PII-safe Resume Analyzer.
  - Phase 7 Auth & Cloud Schema: RSA-JWKS verification, isolated local test sandbox, Supabase RLS migrations (`0002` and `0003`), account export/deletion.
  - Phase 8 AI Orchestration & Career Mentor: Provider-independent `AIOrchestrator` (`AI_PROVIDER=none|mock|openai|gemini`), circuit breaker, exponential retries, per-user rate/daily limits, PII scrubbing, prompt-injection filtering, strict Pydantic catalog grounding, and `/mentor` streaming chat with persisted threads and cited evidence chips.
- **Pending Manual External Setup (Deferred by Scope):**
  - Live Supabase project credential injection & applying SQL migrations (`0002` / `0003`).
  - Live OpenAI/Gemini API key injection & staging quality evaluation against `backend/tests/ai_eval_dataset.json`.

## Architecture Decisions & Known Limitations

- **Strict Grounding & Deterministic Authority:** Numerical alignment scores, gap percentages, and interview rubric scores remain deterministically calculated on the backend; optional AI layers never override scores or emit unverified catalog IDs.
- **AI Transparency Labels:** Every AI-enhanced view explicitly labels `Live AI-assisted`, `Simulated AI — development mode`, or `Rule-based analysis`.
