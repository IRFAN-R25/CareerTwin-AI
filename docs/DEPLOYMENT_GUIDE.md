# CareerTwin AI — Phase 11 Cloud Deployment & Operations Guide

> **Safety Gate:** Do NOT run live migrations, purchase hosting, or store real credentials inside Git. Keep secrets in hosting provider secret managers only.

## 1. Deployment Architecture Overview
- **Frontend:** Static SPA (`frontend/dist/`) deployed to CDN/static host (e.g., Vercel, Netlify, Cloudflare Pages, or Firebase Hosting) with SPA fallback rewrite (`/* -> /index.html`).
- **Backend:** Containerized or managed Python 3.12 ASGI service (`uvicorn app.main:app` or `gunicorn -k uvicorn.workers.UvicornWorker`) behind HTTPS reverse proxy.
- **Database & Auth:** Supabase Cloud (PostgreSQL 15+ with RLS + Supabase Auth using asymmetric JWT signing & JWKS discovery).
- **Optional LLM Provider:** OpenAI or Google Gemini configured via server-side environment variables (`AI_PROVIDER`, `AI_MODEL`, `AI_API_KEY`).

## 2. Supabase Authentication & Database Setup
1. Provision a Supabase project and record **Project URL** (`https://<ref>.supabase.co`), **Publishable Key** (`sb_publishable_...`), **Secret Key** (`sb_secret_...`), and **PostgreSQL direct/pooler connection string** (`?sslmode=require`).
2. In Supabase Auth settings:
   - Enable Email/Password provider and **Confirm email** verification.
   - Configure Site URL and Redirect URLs to match your deployed frontend origin (`/auth/reset-password`, `/auth/sign-in`).
   - Verify asymmetric JWT signing / JWKS endpoint is active at `https://<ref>.supabase.co/auth/v1/.well-known/jwks.json`.
3. **PostgreSQL Migration Execution Order** (review SQL files first, test on staging before production):
   - Apply [0002_phase7_schema_and_rls.sql](file:///C:/Projects/CareerTwin_AI/supabase/migrations/0002_phase7_schema_and_rls.sql).
   - Apply [0003_phase8_ai_and_mentor.sql](file:///C:/Projects/CareerTwin_AI/supabase/migrations/0003_phase8_ai_and_mentor.sql).
   - Rollback scripts if required: [0003_phase8_rollback.sql](file:///C:/Projects/CareerTwin_AI/supabase/migrations/0003_phase8_rollback.sql) then [0002_phase7_rollback.sql](file:///C:/Projects/CareerTwin_AI/supabase/migrations/0002_phase7_rollback.sql).

## 3. Environment Configuration
### Backend (`backend/.env.example` keys for Production)
- `APP_ENV=production`
- `DEBUG=false`
- `CORS_ORIGINS=https://your-frontend-domain.com` (no `*` allowed)
- `AUTH_MODE=supabase`
- `SUPABASE_URL=https://<ref>.supabase.co`
- `SUPABASE_PUBLISHABLE_KEY=sb_publishable_...`
- `SUPABASE_SECRET_KEY=sb_secret_...`
- `DATABASE_URL=postgresql://postgres:<password>@db.<ref>.supabase.co:5432/postgres?sslmode=require`
- `AI_PROVIDER=none|openai|gemini` (never `mock` in production)
- `AI_MODEL=<provider-model-id>` & `AI_API_KEY=<server-secret>`

### Frontend (`frontend/.env.example` keys)
- `VITE_API_BASE_URL=https://api.your-domain.com`
- `VITE_AUTH_MODE=supabase`
- `VITE_SUPABASE_URL=https://<ref>.supabase.co`
- `VITE_SUPABASE_PUBLISHABLE_KEY=sb_publishable_...`

## 4. Build & Hosting Commands
- **Frontend:** `cd frontend && npm ci && npm run build` -> serve `frontend/dist/`.
- **Backend:** `cd backend && pip install -r requirements.txt` (or editable package install) -> `uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2`.

## 5. Health Checks, Backup & Rollback
- **Health Probe:** `GET /api/v1/health` returns `200` with dependency status (`supabase_postgresql`, `supabase_auth`, `ai_intelligence_engine`) without exposing credentials.
- **Database Backups:** Enable Supabase Point-in-Time Recovery (PITR) or scheduled `pg_dump` snapshots before applying future schema migrations.
- **Application Rollback:** Redeploy prior immutable container/static release tag; execute migration rollback SQL only after backing up new records.

## 6. Estimated Infrastructure Requirements (MVP / Hackathon Scale)
- Frontend Static CDN: Free tier (100 GB bandwidth sufficient for initial student cohort).
- Backend API Container: 1 vCPU, 512 MB–1 GB RAM (FastAPI + PyPDF in-memory parsing).
- Database & Auth: Supabase Free/Pro PostgreSQL instance (`sslmode=require`), scaled cleanly via PgBouncer connection pooling.
