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

**Current Milestone:** **Phase 10 Complete — Deployment Ready (`v0.10.0`)**  
*(Local development & local QA complete; Phase 11 live Supabase, live LLM evaluation, and cloud hosting remain gated on owner credentials.)*

## Feature Inventory (Phases 1–10)
- **Authentication & Privacy Controls:** RSA-JWKS local auth sandbox & Supabase JWKS verification, email verification flow, data export (JSON), workspace import consent, and permanent account deletion.
- **Adaptive Skill Assessments:** 72 validated questions across 8 domains with server-side dynamic difficulty scaling and answer protection.
- **Career Explorer & Skill Gap Engine:** 15 curated career paths, explainable hybrid scoring (`40/25/15/10/10`), skill-based search/filtering, side-by-side comparison, and explicit unknown vs strength gap classification.
- **Adaptive Learning Roadmap:** Daily time-budgeted weekly plans, task progress persistence, reassessment adaptation preserving completed tasks, and version comparison.
- **Job Preparation Suite:** Technical & HR Mock Interviews (separate deterministic rubric scores vs qualitative AI semantic feedback) and drag-and-drop Resume Analyzer (in-memory `.pdf`/`.txt`, zero PII stored, explicit opt-in AI consent).
- **Grounded AI Career Mentor & Analytics:** Streaming SSE mentor chat (`/mentor`) citing verified internal evidence IDs, plus account-scoped Student Analytics (`/analytics`).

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

See [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md), [docs/SECURITY_AUDIT.md](./docs/SECURITY_AUDIT.md), [docs/TESTING_REPORT.md](./docs/TESTING_REPORT.md), and [docs/DEPLOYMENT_GUIDE.md](./docs/DEPLOYMENT_GUIDE.md) for architecture, security verification, performance metrics, and Phase 11 deployment steps.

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

## Current Implementation Status (`v0.10.0`)

- **Local Development & Verification Complete:**
  - `backend/` (`v0.10.0`): 57 Pytest tests passing, 0 Ruff lint/security (`S`) warnings, 0 `pip-audit` vulnerabilities.
  - `frontend/` (`v0.10.0`): `react-router-dom@7.18.8`, 0 ESLint/TypeScript errors, 14 Vitest tests passing, `vite build` (`47.32 kB` split entry chunk), 0 `npm audit --omit=dev` vulnerabilities.
  - Monorepo contracts & secret scan (`tests/`): 4 passed.
- **Pending Owner Action (Phase 11 Cloud Go-Live):**
  - Follow [docs/PHASE_11_CHECKLIST.md](./docs/PHASE_11_CHECKLIST.md) to configure Supabase Auth/PostgreSQL, apply migrations `0002` & `0003`, run `backend/tests/ai_eval_dataset.json` against a live AI provider if desired, and deploy to hosting.
