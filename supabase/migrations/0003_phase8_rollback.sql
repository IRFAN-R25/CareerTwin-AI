-- CareerTwin AI — Phase 8 Rollback Script

BEGIN;

DROP TABLE IF EXISTS public.mentor_messages CASCADE;
DROP TABLE IF EXISTS public.mentor_conversations CASCADE;
DROP TABLE IF EXISTS public.ai_usage_logs CASCADE;

COMMIT;
