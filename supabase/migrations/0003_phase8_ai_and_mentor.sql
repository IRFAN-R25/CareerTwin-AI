-- CareerTwin AI — Phase 8 AI Usage Logs & Career Mentor Tables (Supabase PostgreSQL + RLS)
-- Do NOT apply to any live Supabase project without explicit review and approval.

BEGIN;

CREATE TABLE IF NOT EXISTS public.ai_usage_logs (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    feature TEXT NOT NULL,
    provider TEXT NOT NULL,
    model TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL CHECK (status IN ('success', 'simulated', 'fallback', 'rejected')),
    input_tokens INTEGER CHECK (input_tokens IS NULL OR input_tokens >= 0),
    output_tokens INTEGER CHECK (output_tokens IS NULL OR output_tokens >= 0),
    latency_ms INTEGER NOT NULL DEFAULT 0 CHECK (latency_ms >= 0),
    fallback_used BOOLEAN NOT NULL DEFAULT FALSE,
    estimated_cost_usd NUMERIC(10,6) CHECK (estimated_cost_usd IS NULL OR estimated_cost_usd >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_ai_usage_user_created
    ON public.ai_usage_logs(user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS public.mentor_conversations (
    conversation_id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    title TEXT NOT NULL CHECK (char_length(title) <= 160),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_mentor_conv_user_updated
    ON public.mentor_conversations(user_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS public.mentor_messages (
    message_id UUID PRIMARY KEY,
    conversation_id UUID NOT NULL REFERENCES public.mentor_conversations(conversation_id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL CHECK (char_length(content) <= 6000),
    ai_mode TEXT NOT NULL DEFAULT 'rule_based',
    mode_label TEXT NOT NULL DEFAULT '',
    cited_evidence_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    limitations TEXT NOT NULL DEFAULT '',
    fallback_used BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_mentor_messages_conv_created
    ON public.mentor_messages(user_id, conversation_id, created_at ASC);

DROP TRIGGER IF EXISTS trg_mentor_conversations_updated_at ON public.mentor_conversations;
CREATE TRIGGER trg_mentor_conversations_updated_at
    BEFORE UPDATE ON public.mentor_conversations
    FOR EACH ROW EXECUTE FUNCTION public.careertwin_set_updated_at();

DO $$
DECLARE
    tbl TEXT;
    tables TEXT[] := ARRAY['ai_usage_logs', 'mentor_conversations', 'mentor_messages'];
BEGIN
    FOREACH tbl IN ARRAY tables LOOP
        EXECUTE format('REVOKE ALL ON TABLE public.%I FROM PUBLIC, anon;', tbl);
        EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.%I TO authenticated;', tbl);
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY;', tbl);
        EXECUTE format('ALTER TABLE public.%I FORCE ROW LEVEL SECURITY;', tbl);

        EXECUTE format('DROP POLICY IF EXISTS %I_select_own ON public.%I;', tbl, tbl);
        EXECUTE format(
            'CREATE POLICY %I_select_own ON public.%I FOR SELECT TO authenticated USING ((SELECT auth.uid()) = user_id);',
            tbl, tbl
        );

        EXECUTE format('DROP POLICY IF EXISTS %I_insert_own ON public.%I;', tbl, tbl);
        EXECUTE format(
            'CREATE POLICY %I_insert_own ON public.%I FOR INSERT TO authenticated WITH CHECK ((SELECT auth.uid()) = user_id);',
            tbl, tbl
        );

        EXECUTE format('DROP POLICY IF EXISTS %I_update_own ON public.%I;', tbl, tbl);
        EXECUTE format(
            'CREATE POLICY %I_update_own ON public.%I FOR UPDATE TO authenticated USING ((SELECT auth.uid()) = user_id) WITH CHECK ((SELECT auth.uid()) = user_id);',
            tbl, tbl
        );

        EXECUTE format('DROP POLICY IF EXISTS %I_delete_own ON public.%I;', tbl, tbl);
        EXECUTE format(
            'CREATE POLICY %I_delete_own ON public.%I FOR DELETE TO authenticated USING ((SELECT auth.uid()) = user_id);',
            tbl, tbl
        );
    END LOOP;
END $$;

COMMIT;
