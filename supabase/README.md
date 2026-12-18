# Supabase Integration & Migrations (Phase 7)

## Versioned Migrations
- `migrations/0001_phase2_planned_schema.sql`: Original Phase 1 draft schema (preserved for history; not applied).
- `migrations/0002_phase7_schema_and_rls.sql`: Complete Phase 7 PostgreSQL schema covering all Phase 1–6 entities, constraints, indexes, `workspace_imports`, `user_account_preferences`, and strict Row-Level Security (`FORCE ROW LEVEL SECURITY` + explicit `SELECT`/`INSERT`/`UPDATE`/`DELETE` policies scoped to `auth.uid() = user_id`).
- `migrations/0002_phase7_rollback.sql`: Clean rollback script reverting Phase 7 objects.

## Safety Notice
Migrations are version-controlled in Git and **must be reviewed and approved before applying to any live Supabase project**.
- Never grant `anon` access to private tables.
- Backend repositories pass user-scoped JWT claim context (`request.jwt.claims`) inside PostgreSQL transactions so RLS remains active even behind server APIs.
