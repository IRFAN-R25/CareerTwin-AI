# CareerTwin AI — Architecture Overview

## 1. Adaptive Career Intelligence Engine
CareerTwin AI is architected around a continuous five-stage feedback loop:

`Assess → Recommend → Learn → Improve → Adapt`

1. **Assess**: Student onboarding captures academic context and study bandwidth, while diagnostic assessments evaluate topic mastery.
2. **Recommend**: Career Explorer surfaces role pathways paired with explainable skill-evidence reasoning.
3. **Learn**: Learning Roadmap translates target gaps into weekly milestones and daily tasks sized to the student's schedule.
4. **Improve**: Mock Interview and Resume Analyzer help students practice role communication and refine job alignment.
5. **Adapt**: Assessment outcomes and task progress feed back into future Phase 2 AI roadmap recalibration.

## 2. Monorepo Boundaries
- `frontend/`: React + Vite + TypeScript SPA organized by `app/`, `components/`, `features/`, `services/`, `schemas/`, `types/`, `config/`, and isolated `data/previewData.ts`.
- `backend/`: FastAPI application organized by `core/` (settings, logging, centralized error handling), `api/v1/` (versioned REST endpoints), `schemas/` (Pydantic models), and `services/` (provider-agnostic ports).
- `supabase/`: Planned Phase 2 PostgreSQL schema and RLS policies.
- `docs/`: Architecture and security documentation.
- `tests/`: Cross-repository contract verification tests.

## 3. Provider-Agnostic AI Design
In `backend/app/services/ai_provider.py`, `AIProviderPort` defines a strict protocol (`provider_name`, `is_ready`, `generate_structured`) with normalized `AIRequestContext` and `AIResponsePayload` dataclasses.
- **Phase 1**: Uses `UnconfiguredAIProvider` so no external LLM calls or fabricated AI responses occur.
- **Phase 2+**: Allows plugging in Gemini, OpenAI, Anthropic, or a local model adapter without changing API contracts or frontend components.

## 4. Phase 1 Architecture Decisions & Trade-offs
- **Isolated Preview Data**: All sample roles, milestones, and charts live in `frontend/src/data/previewData.ts` with explicit UI preview banners so real backend health data is never conflated with placeholder UI data.
- **Deferred Persistence & Auth**: Rather than introducing insecure local auth mocks or temporary SQLite hacks, Phase 1 validates form inputs cleanly and exposes `AuthServicePort` + `DatabasePort` ready for Supabase in Phase 2.
- **Vite + React Router v6 + Tailwind v3**: Chosen for deterministic TypeScript strict-mode compilation, fast HMR, and Vitest compatibility.
