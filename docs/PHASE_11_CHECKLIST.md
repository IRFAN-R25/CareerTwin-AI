# CareerTwin AI — Phase 11 Cloud Go-Live Checklist

Complete these owner-gated actions sequentially when ready to connect live cloud services:

- [ ] **1. Provision Supabase Project**: Create project, enable Email verification, configure Auth redirect URLs (`https://<frontend-domain>/auth/reset-password`), and confirm JWKS endpoint returns keys (`/.well-known/jwks.json`).
- [ ] **2. Apply SQL Migrations Safely**: Review and execute `supabase/migrations/0002_phase7_schema_and_rls.sql` and `supabase/migrations/0003_phase8_ai_and_mentor.sql` against staging Supabase first; verify RLS policies block `anon` and cross-user `SELECT`/`INSERT`/`UPDATE`/`DELETE`.
- [ ] **3. Configure Backend Production Secrets**: Set `APP_ENV=production`, `DEBUG=false`, `AUTH_MODE=supabase`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SECRET_KEY`, `DATABASE_URL` (`?sslmode=require`), and explicit `CORS_ORIGINS`.
- [ ] **4. Verify Fail-Closed Startup**: Confirm backend boots cleanly in `APP_ENV=production`, `/docs` and `/openapi.json` return `404`, and `GET /api/v1/health` reports `supabase_postgresql: connected` and `supabase_auth: connected`.
- [ ] **5. Configure Live AI Provider (Optional)**: Set `AI_PROVIDER=openai` or `gemini`, `AI_MODEL`, `AI_API_KEY`, `AI_DAILY_USER_LIMIT`, and cost rates in server secret manager.
- [ ] **6. Execute Staging Live-AI Quality Eval**: Run the 7 scenarios in [ai_eval_dataset.json](file:///C:/Projects/CareerTwin_AI/backend/tests/ai_eval_dataset.json) against staging with real provider credentials and verify:
  - 100% Pydantic structured output validity.
  - 0 fabricated career IDs, salaries, or invalid `evidence_id` references.
  - 100% PII redaction before prompt transmission & 0 prompt-injection overrides.
- [ ] **7. Build & Publish Frontend**: Set `VITE_*` variables cleanly, run `npm run build`, deploy `dist/` with SPA rewrite, and verify end-to-end user signup, verification email delivery, account isolation, data export, and account deletion on staging.
- [ ] **8. Configure Monitoring & Alerts**: Attach uptime ping to `GET /api/v1/health`, monitor AI fallback/budget events, and verify daily automated database backups.
