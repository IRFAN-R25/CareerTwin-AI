-- =============================================================================
-- CareerTwin AI — Consolidated PostgreSQL Migration (v1 / Phases 7–8)
-- Target Project: https://lxokwrophquctjkngujl.supabase.co
-- Consolidates:
--   - 0002_phase7_schema_and_rls.sql (15 core user-owned tables)
--   - 0003_phase8_ai_and_mentor.sql (3 AI & Mentor tables)
-- Supersedes unapplied Phase 1 draft: 0001_phase2_planned_schema.sql
--
-- Security & Least-Privilege Guarantees:
--   - Safe with Automatic Data API Grants = DISABLED & Automatic RLS = ENABLED
--   - Trigger function uses SECURITY INVOKER + SET search_path = pg_catalog (no privilege escalation)
--   - Explicitly revokes PUBLIC and anon privileges on all 18 tables, 4 sequences, and trigger fn
--   - Separates mutable tables (SELECT/INSERT/UPDATE/DELETE) from append-only logs/snapshots
--     (SELECT/INSERT/DELETE only — prevents tampering with usage logs, answers, or messages)
--   - Grants USAGE (only) specifically on the 4 named identity sequences created below
--   - Composite parent-child foreign keys on (session_id, user_id) and (conversation_id, user_id)
--     prevent cross-account parent-child record linking at the relational engine level
--   - Forces RLS ((SELECT auth.uid()) = user_id) on every user-owned table
--
-- Execution: Run manually once in Supabase Dashboard -> SQL Editor AFTER owner review.
-- Rollback Order (if ever required):
--   1. supabase/migrations/0003_phase8_rollback.sql
--   2. supabase/migrations/0002_phase7_rollback.sql
-- =============================================================================

BEGIN;

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Minimal schema resolution privilege for authenticated connections (e.g. SET LOCAL ROLE authenticated)
-- when Automatic Data API grants are disabled; anon receives zero table/sequence grants.
GRANT USAGE ON SCHEMA public TO authenticated;

-- Least-privilege updated_at trigger helper (SECURITY INVOKER — avoids SECURITY DEFINER escalation)
CREATE OR REPLACE FUNCTION public.careertwin_set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = pg_catalog
AS $$
BEGIN
    NEW.updated_at = pg_catalog.now();
    RETURN NEW;
END;
$$;

REVOKE ALL ON FUNCTION public.careertwin_set_updated_at() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.careertwin_set_updated_at() TO authenticated;

-- -----------------------------------------------------------------------------
-- Phase 7 Core User-Owned Tables (15 Tables)
-- -----------------------------------------------------------------------------

-- 1. Account Preferences & Privacy Settings
CREATE TABLE IF NOT EXISTS public.user_account_preferences (
    user_id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    display_name TEXT NOT NULL DEFAULT '' CHECK (char_length(display_name) <= 120),
    daily_learning_minutes INTEGER NOT NULL DEFAULT 60 CHECK (daily_learning_minutes BETWEEN 15 AND 480),
    weekly_digest_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    telemetry_opt_in BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Student Career Profiles (Onboarding & Career Preferences)
CREATE TABLE IF NOT EXISTS public.student_career_profiles (
    user_id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    profile_json JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. Aggregated Student Skill Profiles (Assessment-Verified Mastery)
CREATE TABLE IF NOT EXISTS public.student_skill_profiles (
    user_id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    overall_mastery NUMERIC(5,2) CHECK (overall_mastery IS NULL OR (overall_mastery BETWEEN 0 AND 100)),
    assessments_completed INTEGER NOT NULL DEFAULT 0 CHECK (assessments_completed >= 0),
    profile_json JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. Adaptive Skill Assessment Sessions
CREATE TABLE IF NOT EXISTS public.assessment_sessions (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    session_token_hash TEXT NOT NULL,
    assessment_id TEXT NOT NULL,
    starting_level TEXT NOT NULL CHECK (starting_level IN ('beginner', 'intermediate', 'advanced')),
    status TEXT NOT NULL CHECK (status IN ('in_progress', 'completed')),
    current_difficulty TEXT NOT NULL CHECK (current_difficulty IN ('beginner', 'intermediate', 'advanced')),
    consecutive_correct INTEGER NOT NULL DEFAULT 0 CHECK (consecutive_correct >= 0),
    consecutive_struggle INTEGER NOT NULL DEFAULT 0 CHECK (consecutive_struggle >= 0),
    total_questions INTEGER NOT NULL CHECK (total_questions > 0 AND total_questions <= 50),
    delivered_question_ids_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    difficulty_history_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ,
    CONSTRAINT uq_assessment_sessions_id_user UNIQUE (id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_assessment_sessions_user_id
    ON public.assessment_sessions(user_id, started_at DESC);

-- 5. Adaptive Skill Assessment Answers (Composite FK prevents cross-account session attachment)
CREATE TABLE IF NOT EXISTS public.assessment_answers (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    session_id UUID NOT NULL,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    question_id TEXT NOT NULL,
    category TEXT NOT NULL,
    difficulty TEXT NOT NULL CHECK (difficulty IN ('beginner', 'intermediate', 'advanced')),
    selected_index INTEGER,
    skipped BOOLEAN NOT NULL DEFAULT FALSE,
    is_correct BOOLEAN NOT NULL DEFAULT FALSE,
    question_order INTEGER NOT NULL CHECK (question_order >= 1),
    answered_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_assessment_answers_session_question UNIQUE (session_id, question_id),
    CONSTRAINT fk_assessment_answers_session_owner
        FOREIGN KEY (session_id, user_id)
        REFERENCES public.assessment_sessions(id, user_id)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_assessment_answers_user_session
    ON public.assessment_answers(user_id, session_id);

-- 6. Adaptive Skill Assessment Results (Composite FK prevents cross-account session attachment)
CREATE TABLE IF NOT EXISTS public.assessment_results (
    session_id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    assessment_id TEXT NOT NULL,
    overall_score NUMERIC(5,2) NOT NULL CHECK (overall_score BETWEEN 0 AND 100),
    raw_accuracy NUMERIC(5,2) NOT NULL CHECK (raw_accuracy BETWEEN 0 AND 100),
    demonstrated_level TEXT NOT NULL,
    evidence_sufficiency TEXT NOT NULL,
    summary_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_assessment_results_session_owner
        FOREIGN KEY (session_id, user_id)
        REFERENCES public.assessment_sessions(id, user_id)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_assessment_results_user_created
    ON public.assessment_results(user_id, created_at DESC);

-- 7. Career Recommendation Snapshots
CREATE TABLE IF NOT EXISTS public.recommendation_snapshots (
    snapshot_id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    trigger_source TEXT NOT NULL,
    top_career_id TEXT NOT NULL,
    top_career_title TEXT NOT NULL,
    top_score NUMERIC(5,2) NOT NULL CHECK (top_score BETWEEN 0 AND 100),
    explanation_engine TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_rec_snapshots_user_created
    ON public.recommendation_snapshots(user_id, created_at DESC);

-- 8. Saved Careers
CREATE TABLE IF NOT EXISTS public.saved_careers (
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    career_id TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '' CHECK (char_length(notes) <= 500),
    saved_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (user_id, career_id)
);

-- 9. Skill Gap Analysis Snapshots
CREATE TABLE IF NOT EXISTS public.skill_gap_snapshots (
    snapshot_id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    career_id TEXT NOT NULL,
    career_title TEXT NOT NULL,
    trigger_source TEXT NOT NULL,
    career_preparation_progress NUMERIC(5,2) NOT NULL CHECK (career_preparation_progress BETWEEN 0 AND 100),
    assessment_evidence_coverage NUMERIC(5,2) NOT NULL CHECK (assessment_evidence_coverage BETWEEN 0 AND 100),
    verified_gaps_count INTEGER NOT NULL DEFAULT 0 CHECK (verified_gaps_count >= 0),
    explanation_engine TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_gap_snapshots_user_career
    ON public.skill_gap_snapshots(user_id, career_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_gap_snapshots_user_created
    ON public.skill_gap_snapshots(user_id, created_at DESC);

-- 10. Adaptive Learning Roadmaps
CREATE TABLE IF NOT EXISTS public.adaptive_learning_roadmaps (
    user_id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    roadmap_id UUID NOT NULL,
    career_id TEXT NOT NULL,
    version_number INTEGER NOT NULL DEFAULT 1 CHECK (version_number >= 1),
    payload_json JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 11. Roadmap Task Progress
CREATE TABLE IF NOT EXISTS public.roadmap_task_progress (
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    career_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    completed BOOLEAN NOT NULL DEFAULT FALSE,
    completed_at TIMESTAMPTZ,
    task_snapshot_json JSONB NOT NULL,
    PRIMARY KEY (user_id, career_id, task_id)
);

-- 12. Roadmap Update History
CREATE TABLE IF NOT EXISTS public.roadmap_update_history (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    career_id TEXT NOT NULL,
    career_title TEXT NOT NULL,
    version_number INTEGER NOT NULL CHECK (version_number >= 1),
    trigger_source TEXT NOT NULL,
    change_summary TEXT NOT NULL,
    reasons_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_roadmap_hist_user_id
    ON public.roadmap_update_history(user_id, id DESC);

-- 13. Mock Interview Sessions
CREATE TABLE IF NOT EXISTS public.mock_interview_sessions (
    session_id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    career_id TEXT NOT NULL,
    career_title TEXT NOT NULL,
    mode TEXT NOT NULL CHECK (mode IN ('technical', 'hr')),
    status TEXT NOT NULL CHECK (status IN ('in_progress', 'completed')),
    payload_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_mock_interview_user_created
    ON public.mock_interview_sessions(user_id, created_at DESC);

-- 14. Sanitized Resume Analysis History (Never stores raw binaries, raw text, or PII)
CREATE TABLE IF NOT EXISTS public.resume_analyses (
    analysis_id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    career_id TEXT NOT NULL,
    career_title TEXT NOT NULL,
    source_type TEXT NOT NULL CHECK (source_type IN ('pdf', 'txt')),
    payload_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_resume_analyses_user_created
    ON public.resume_analyses(user_id, created_at DESC);

-- 15. Idempotent Anonymous Workspace Import Log
CREATE TABLE IF NOT EXISTS public.workspace_imports (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    source_client_id TEXT NOT NULL,
    imported_counts_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    imported_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_workspace_imports_user_source UNIQUE (user_id, source_client_id)
);

-- -----------------------------------------------------------------------------
-- Phase 8 AI Telemetry & Career Mentor Tables (3 Tables)
-- -----------------------------------------------------------------------------

-- 16. AI Usage Logs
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

-- 17. Mentor Conversations
CREATE TABLE IF NOT EXISTS public.mentor_conversations (
    conversation_id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    title TEXT NOT NULL CHECK (char_length(title) <= 160),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_mentor_conversations_id_user UNIQUE (conversation_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_mentor_conv_user_updated
    ON public.mentor_conversations(user_id, updated_at DESC);

-- 18. Mentor Messages (Composite FK prevents cross-account conversation message injection)
CREATE TABLE IF NOT EXISTS public.mentor_messages (
    message_id UUID PRIMARY KEY,
    conversation_id UUID NOT NULL,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL CHECK (char_length(content) <= 6000),
    ai_mode TEXT NOT NULL DEFAULT 'rule_based',
    mode_label TEXT NOT NULL DEFAULT '',
    cited_evidence_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    limitations TEXT NOT NULL DEFAULT '',
    fallback_used BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_mentor_messages_conv_owner
        FOREIGN KEY (conversation_id, user_id)
        REFERENCES public.mentor_conversations(conversation_id, user_id)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_mentor_messages_conv_created
    ON public.mentor_messages(user_id, conversation_id, created_at ASC);

-- -----------------------------------------------------------------------------
-- Triggers for Automatic updated_at Timestamps
-- -----------------------------------------------------------------------------

DROP TRIGGER IF EXISTS trg_user_account_prefs_updated_at ON public.user_account_preferences;
CREATE TRIGGER trg_user_account_prefs_updated_at
    BEFORE UPDATE ON public.user_account_preferences
    FOR EACH ROW EXECUTE FUNCTION public.careertwin_set_updated_at();

DROP TRIGGER IF EXISTS trg_student_career_profiles_updated_at ON public.student_career_profiles;
CREATE TRIGGER trg_student_career_profiles_updated_at
    BEFORE UPDATE ON public.student_career_profiles
    FOR EACH ROW EXECUTE FUNCTION public.careertwin_set_updated_at();

DROP TRIGGER IF EXISTS trg_mentor_conversations_updated_at ON public.mentor_conversations;
CREATE TRIGGER trg_mentor_conversations_updated_at
    BEFORE UPDATE ON public.mentor_conversations
    FOR EACH ROW EXECUTE FUNCTION public.careertwin_set_updated_at();

-- -----------------------------------------------------------------------------
-- Least-Privilege Table Grants + Forced Row-Level Security
-- -----------------------------------------------------------------------------

DO $$
DECLARE
    tbl TEXT;
    -- Tables that execute SELECT, INSERT/UPSERT, UPDATE, and account-deletion DELETE
    mutable_tables TEXT[] := ARRAY[
        'user_account_preferences',
        'student_career_profiles',
        'student_skill_profiles',
        'assessment_sessions',
        'assessment_results',
        'saved_careers',
        'adaptive_learning_roadmaps',
        'roadmap_task_progress',
        'mock_interview_sessions',
        'mentor_conversations'
    ];
    -- Immutable/append-only tables (UPDATE disabled; DELETE kept strictly for user account cleanup)
    append_only_tables TEXT[] := ARRAY[
        'assessment_answers',
        'recommendation_snapshots',
        'skill_gap_snapshots',
        'roadmap_update_history',
        'resume_analyses',
        'workspace_imports',
        'ai_usage_logs',
        'mentor_messages'
    ];
    seq_name TEXT;
    identity_tables TEXT[] := ARRAY[
        'assessment_answers',
        'roadmap_update_history',
        'workspace_imports',
        'ai_usage_logs'
    ];
BEGIN
    FOREACH tbl IN ARRAY mutable_tables LOOP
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

    FOREACH tbl IN ARRAY append_only_tables LOOP
        EXECUTE format('REVOKE ALL ON TABLE public.%I FROM PUBLIC, anon;', tbl);
        EXECUTE format('GRANT SELECT, INSERT, DELETE ON TABLE public.%I TO authenticated;', tbl);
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

        EXECUTE format('DROP POLICY IF EXISTS %I_delete_own ON public.%I;', tbl, tbl);
        EXECUTE format(
            'CREATE POLICY %I_delete_own ON public.%I FOR DELETE TO authenticated USING ((SELECT auth.uid()) = user_id);',
            tbl, tbl
        );
    END LOOP;

    -- Restrict sequence privileges strictly to USAGE on the 4 named identity sequences
    FOREACH tbl IN ARRAY identity_tables LOOP
        seq_name := pg_get_serial_sequence(format('public.%I', tbl), 'id');
        IF seq_name IS NOT NULL THEN
            EXECUTE format('REVOKE ALL ON SEQUENCE %s FROM PUBLIC, anon;', seq_name);
            EXECUTE format('GRANT USAGE ON SEQUENCE %s TO authenticated;', seq_name);
        END IF;
    END LOOP;
END $$;

COMMIT;
