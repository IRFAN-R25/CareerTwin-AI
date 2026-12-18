# CareerTwin AI — Testing & Performance Report (`v0.10.0`)

**Test Run Environment:** Windows 11 local workstation, Python 3.12.10, Pytest 9.2.0, Node.js v24.11.1, Vitest 2.1.9, Vite 5.4.21, SQLite local persistence, `AI_PROVIDER=mock` (`careertwin-simulated-mock-v1`).  
*Limitations: Live external LLM API latency/quality and live Supabase PostgreSQL execution remain pending Phase 11 cloud credentials.*

## 1. Automated Test Summary
| Check | Scope | Result |
|---|---|---|
| `ruff check app tests` | Backend lint (`E501`, style, pyflakes) | **0 errors** |
| `ruff check --select S app` | Backend security static analysis | **0 errors** |
| `pytest -v` (`backend/tests/`) | Phases 1–10 unit, API, auth, AI, analytics & perf suites | **57 passed, 0 failed** |
| `pytest tests -v` (monorepo root) | Contract files, secret patterns, `.gitignore`, zero `.env` committed | **4 passed, 0 failed** |
| `pip_audit --skip-editable` | Backend Python dependencies | **0 known vulnerabilities** |
| `npm run lint` (`eslint .`) | Frontend strict TypeScript ESLint rules | **0 errors, 0 warnings** |
| `npm run typecheck` (`tsc -b --noEmit`) | Frontend strict TypeScript compilation | **0 errors** |
| `npm test` (`vitest run`) | Frontend UI component & integration suite (`App.test.tsx`) | **14 passed, 0 failed** |
| `npm run build` | Production Vite build + chunk splitting | **Built cleanly (3.81s)** |
| `npm audit --omit=dev` | Production frontend runtime dependencies | **0 vulnerabilities** |

## 2. Measured API Performance (`test_local_api_latency_and_concurrent_throughput`)
Measured using FastAPI `TestClient` against local SQLite (`p50` / `p95` across 10 iterations + 6-worker concurrent analytics throughput):
- `GET /api/v1/health`: **p50 = `3.98 ms`**, **p95 = `4.92 ms`**
- `GET /api/v1/recommendations`: **p50 = `12.13 ms`**, **p95 = `13.08 ms`**
- `GET /api/v1/analytics/overview`: **p50 = `12.20 ms`**, **p95 = `63.86 ms`**
- `POST /api/v1/mentor/chat` (`mock` AI): **p50 = `22.33 ms`**, **p95 = `28.39 ms`**
- Concurrent analytics stress (`12` concurrent reads across `6` worker threads): **12/12 HTTP 200 OK**.

## 3. Frontend Bundle Optimization (`frontend/dist/assets/`)
- Entry application chunk (`index-*.js`): **`47.32 kB`** (`13.44 kB` gzip)
- Router vendor split (`vendor_router-*.js`): `236.18 kB` (`77.21 kB` gzip)
- Supabase vendor split (`vendor_supabase-*.js`): `232.71 kB` (`60.84 kB` gzip)
- Route-level lazy chunks: `0.87 kB` – `27.08 kB` (`BarChart` `386.65 kB` loaded on demand for chart pages)
- Zero Vite bundle size warnings.

## 4. End-to-End Browser Verification (`http://127.0.0.1:5173`)
Verified across Phase 9 multi-breakpoint inspection (`1920x1080`, `1440x900`, `1024x768`, `768x1024`, `390x844`, `360x800`) and the Phase 10 24-step student journey:
- Student 1 sign-up, sandbox email verification, sign-in, onboarding, 2 adaptive assessments (`Python` + `Web Development` at `100%`), `/careers` two-row filter bar (`Search` `436.5px`, `Skill filter` `212.3px`), `/careers/ai_engineer` gaps, `/roadmap` task preservation across `v1 -> v2` + non-overlapping chart legend/labels, `/interview` semantic vs deterministic split, `/resume` PII-redacted opt-in, `/mentor` evidence citations, `/analytics` real counts, reload + sign-out persistence.
- Student 2 account isolation (`0` leakage), JSON data export (`careertwin-export-*.json`), and permanent `"DELETE MY ACCOUNT"` removal followed by rejected login probe (`Invalid email or password.`).
- Zero console errors, zero uncaught page errors, zero unexpected failed requests, and `0px` horizontal overflow across desktop and mobile (`390x844`).
