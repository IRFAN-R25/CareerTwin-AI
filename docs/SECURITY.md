# CareerTwin AI — Security & Privacy Architecture (Phase 1)

## Core Controls Implemented
1. **Zero Hardcoded Secrets**: No API keys, tokens, or passwords exist in source files. Both `frontend/.env.example` and `backend/.env.example` provide safe templates, and `.gitignore` excludes all `.env` files.
2. **Frontend/Backend Boundary**: Only `VITE_*` configuration (`VITE_APP_NAME`, `VITE_API_BASE_URL`) is readable by the browser bundle. Future AI provider keys and Supabase service role keys remain strictly server-side.
3. **Explicit CORS Allowlist**: `Settings.validate_cors_origins` in `backend/app/core/config.py` explicitly rejects wildcard `*` or empty origin strings.
4. **Centralized Exception Handling & Security Headers**: `backend/app/core/exceptions.py` and `backend/app/main.py` prevent raw stack traces from leaking in API responses and attach `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, and `X-Request-ID`.
5. **PII-Safe Structured Logging**: Request logs capture method, path, status code, duration, and `request_id` without logging student form bodies, emails, or credentials.
6. **No Fake Authentication**: `SignInPage`, `SignUpPage`, and `ForgotPasswordPage` validate inputs client-side and communicate transparently that Supabase Auth activates in Phase 2.
7. **Future User-Level Data Isolation**: `supabase/migrations/0001_phase2_planned_schema.sql` pre-defines PostgreSQL Row-Level Security (`auth.uid() = user_id`) on student profiles, assessments, and roadmaps.
