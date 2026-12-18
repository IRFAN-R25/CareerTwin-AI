# CareerTwin AI — Known Limitations & Scope Boundaries (`v0.10.0`)

1. **Live Cloud Integrations Deferred (Phase 11 Pending):**
   - Local development runs cleanly against SQLite (`backend/data/careertwin_dev.db`) and process-local `IsolatedTestKeyManager` RSA-JWKS tokens. Live Supabase Auth, PostgreSQL RLS execution against a live Supabase project, and real SMTP verification emails await owner credentials.
   - Local PostgreSQL 17 service (`127.0.0.1:5432`) required authentication credentials (`fe_sendauth`), so `0002` and `0003` RLS policies were verified via SQL contract assertions and mocked psycopg tests rather than live database execution.
2. **AI Provider Modes:**
   - Default configuration (`AI_PROVIDER=none`) runs strictly rule-based deterministic engines.
   - Simulated mode (`AI_PROVIDER=mock`) is explicitly labeled `"Simulated AI — development mode"` and tests orchestration/fallback/grounding pipelines, NOT live LLM reasoning quality. Live OpenAI/Gemini quality must be evaluated in Phase 11 staging using [ai_eval_dataset.json](file:///C:/Projects/CareerTwin_AI/backend/tests/ai_eval_dataset.json).
3. **Domain Scope & Non-Fabrication Boundaries:**
   - Career catalog supports 15 curated technology roles without live salary feeds, live job board APIs, or hiring-probability guarantees.
   - Resume Analyzer supports unencrypted `.pdf` and `.txt` uploads up to 5 MB; scanned image-only PDFs without embedded text require OCR (out of MVP scope).
   - Mock Interview supports text responses rather than audio/video streams.
4. **Dev-Only Tooling Advisories:**
   - Frontend production runtime dependencies have `0` advisories (`npm audit --omit=dev`). Existing dev-only advisories in `vitest@2.x`/`vite@5.x`/`esbuild`/`tinypool` remain isolated to local build/test tooling (upgrading requires breaking `vitest@5` / `vite@6` migration).
5. **Process-Local State in Single-Node Sandbox:**
   - Isolated-mode revoked token JTIs (`_revoked_jtis`) and circuit-breaker/rate-limit windows are in-memory per process; multi-worker production deployments using Supabase Auth should retain stateless JWKS expiry/Supabase sign-out or back rate-limiters with Redis if scaling horizontally.
