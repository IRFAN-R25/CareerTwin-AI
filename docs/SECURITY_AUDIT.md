# CareerTwin AI — Security & Privacy Audit (`v0.10.0`)

**Audit Date:** December 18, 2026  
**Scope:** Phases 1–10 (Backend FastAPI, Frontend React/Vite SPA, AI Orchestration, PostgreSQL RLS Migrations, Dependencies, Secrets)

## 1. Audited Domains & Controls Verified
| Domain | Control Summary | Verification Method |
|---|---|---|
| **Authentication & JWT** | Strict asymmetric `RS256`/`ES256`/`EdDSA` validation (`iss`, `aud`, `exp`, `nbf`, `sub` UUID, `role == "authenticated"`). Rejects `HS256` algorithm confusion & `alg=none` tokens (`401`). `legacy_anonymous` forbidden outside `app_env="test"`. | Automated Pytest (`test_auth_and_isolation.py`, `test_phase10_security_and_perf.py`) |
| **Production Fail-Closed Config** | `Settings.validate_security_mode` blocks `DEBUG=true`, `http://` Supabase URLs, non-Supabase auth modes, and missing `DATABASE_URL` in production. OpenAPI/Swagger (`/docs`, `/openapi.json`) disabled when `app_env="production"`. | Automated Pytest (`test_phase10_security_and_perf.py`) |
| **Account Data Isolation** | User identity derived exclusively from verified JWT claims; `X-Client-ID` ignored in authenticated modes. All queries filter by `user_id`. | Automated cross-account tests & Browser Student 1 vs Student 2 isolation QA |
| **PostgreSQL Row-Level Security** | Migrations `0002` & `0003` revoke `PUBLIC`/`anon`, enable & `FORCE ROW LEVEL SECURITY`, and apply `(SELECT auth.uid()) = user_id` across all 16+ user tables. `Postgres*Repository` sets `SET LOCAL ROLE authenticated` + `request.jwt.claims`. | Static SQL migration & rollback audit (`test_phase10_security_and_perf.py`). *Live Postgres execution pending owner DB.* |
| **CORS & HTTP Security Headers** | Wildcard `*` rejected at startup (`Settings`). Middleware emits `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: camera=(), microphone=(), geolocation=()`, and `X-Request-ID`. | Pytest & header inspection |
| **XSS & Safe Rendering** | Zero `dangerouslySetInnerHTML`, `eval`, or inline script execution. `SafeMentorMessageContent` renders formatted paragraphs and bold text using native React nodes only. | ESLint, Ruff `S`, code audit |
| **File Upload & Resume Privacy** | `.pdf`/`.txt` allowlist, magic-byte PDF verification (`%PDF-`), bounded `5 MB + 1` byte read, strict in-memory text extraction, zero raw file/text/email/phone storage, and explicit `ai_resume_consent` opt-in before transmitting PII-scrubbed tokens. | Pytest (`test_job_prep.py`, `test_phase8_ai.py`) |
| **AI Prompt Injection & Grounding** | `redact_pii_for_ai` scrubs emails, phones, SSN-like IDs, and JWTs; `sanitize_prompt_input` filters injection directives; Pydantic schemas & `grounding.py` drop unknown skills/careers/citations; Mentor cannot alter student records. | Pytest (`test_phase8_ai.py`, `ai_eval_dataset.json`) |
| **Secret Hygiene** | Zero `.env` files committed; zero hardcoded API keys or private PEMs in source; `backend` AI keys never reach `frontend/.env.example`. | `pytest tests` (`test_no_hardcoded_secrets_in_source`, `test_no_real_env_files_committed`) |

## 2. Dependency Vulnerability Remediation
- **Fixed in Phase 10:**
  - Upgraded `react-router-dom` from `6.28.0` → **`7.18.8`** (patched CVE-2025-68470 / GHSA-wrjc-x8rr-h8h6, GHSA-337j-9hxr-rhxg, GHSA-7m2v-44vx-v55w, GHSA-x8j4-g9rr-8j87) and verified React 18 compatibility + `void navigate(...)` ESLint compliance.
  - Upgraded `pytest` from `8.4.2` → **`9.2.0`** (fixed `PYSEC-2026-1845`).
- **Remaining Advisories after Remediation:**
  - **Backend (`pip-audit --skip-editable`)**: **0 known vulnerabilities**.
  - **Frontend Production Runtime (`npm audit --omit=dev`)**: **0 vulnerabilities**.
  - **Frontend Dev-Only Build Tooling (`npm audit`, not shipped in `dist/`)**: `6` devDependency advisories in `vitest@2.x` / `vite@5.x` / `esbuild@<=0.24.2` / `tinypool@<=2.1.1` (fix requires breaking major bump `vitest@5.1.2` + `vite@6+`; exploitability limited strictly to local dev server access, mitigated by localhost-only dev server binding).

## 3. Code Static Analysis (`ruff check --select S app`)
- `ruff check --select S app`: **0 security findings** across all backend application modules.
