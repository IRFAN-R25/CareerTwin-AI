-- CareerTwin AI — Phase 7 Production PostgreSQL Migration & Row-Level Security (RLS)
-- Target: Supabase PostgreSQL (supersedes unapplied Phase 1 draft 0001_phase2_planned_schema.sql).
-- Review carefully before applying to any live Supabase project.

BEGIN;

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Safe updated_at trigger helper with explicit search_path and restricted execution
CREATE OR REPLACE FUNCTION public.careertwin_set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$;

REVOKE ALL ON FUNCTION public.careertwin_set_updated_at() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.careertwin_set_updated_at() TO authenticated;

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

-- 4. Adaptive Skill Assessment Sessions & Answers & Results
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
    completed_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_assessment_sessions_user_id
    ON public.assessment_sessions(user_id, started_at DESC);

CREATE TABLE IF NOT EXISTS public.assessment_answers (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    session_id UUID NOT NULL REFERENCES public.assessment_sessions(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    question_id TEXT NOT NULL,
    category TEXT NOT NULL,
    difficulty TEXT NOT NULL CHECK (difficulty IN ('beginner', 'intermediate', 'advanced')),
    selected_index INTEGER,
    skipped BOOLEAN NOT NULL DEFAULT FALSE,
    is_correct BOOLEAN NOT NULL DEFAULT FALSE,
    question_order INTEGER NOT NULL CHECK (question_order >= 1),
    answered_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_assessment_answers_session_question UNIQUE (session_id, question_id)
);

CREATE INDEX IF NOT EXISTS idx_assessment_answers_user_session
    ON public.assessment_answers(user_id, session_id);

CREATE TABLE IF NOT EXISTS public.assessment_results (
    session_id UUID PRIMARY KEY REFERENCES public.assessment_sessions(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    assessment_id TEXT NOT NULL,
    overall_score NUMERIC(5,2) NOT NULL CHECK (overall_score BETWEEN 0 AND 100),
    raw_accuracy NUMERIC(5,2) NOT NULL CHECK (raw_accuracy BETWEEN 0 AND 100),
    demonstrated_level TEXT NOT NULL,
    evidence_sufficiency TEXT NOT NULL,
    summary_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_assessment_results_user_created
    ON public.assessment_results(user_id, created_at DESC);

-- 5. Career Recommendation Snapshots & Saved Careers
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

CREATE TABLE IF NOT EXISTS public.saved_careers (
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    career_id TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '' CHECK (char_length(notes) <= 500),
    saved_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (user_id, career_id)
);

-- 6. Skill Gap Analysis Snapshots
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

-- 7. Adaptive Learning Roadmaps, Task Progress, & Adaptation History
CREATE TABLE IF NOT EXISTS public.adaptive_learning_roadmaps (
    user_id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    roadmap_id UUID NOT NULL,
    career_id TEXT NOT NULL,
    version_number INTEGER NOT NULL DEFAULT 1 CHECK (version_number >= 1),
    payload_json JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.roadmap_task_progress (
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    career_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    completed BOOLEAN NOT NULL DEFAULT FALSE,
    completed_at TIMESTAMPTZ,
    task_snapshot_json JSONB NOT NULL,
    PRIMARY KEY (user_id, career_id, task_id)
);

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

-- 8. Mock Interview Sessions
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

-- 9. Sanitized Resume Analysis History (Never stores raw binaries, raw text, or PII)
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

-- 10. Idempotent Anonymous Workspace Import Log (Prevents duplicate migration)
CREATE TABLE IF NOT EXISTS public.workspace_imports (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    source_client_id TEXT NOT NULL,
    imported_counts_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    imported_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_workspace_imports_user_source UNIQUE (user_id, source_client_id)
);

-- Updated_at triggers
DROP TRIGGER IF EXISTS trg_user_account_prefs_updated_at ON public.user_account_preferences;
CREATE TRIGGER trg_user_account_prefs_updated_at
    BEFORE UPDATE ON public.user_account_preferences
    FOR EACH ROW EXECUTE FUNCTION public.careertwin_set_updated_at();

DROP TRIGGER IF EXISTS trg_student_career_profiles_updated_at ON public.student_career_profiles;
CREATE TRIGGER trg_student_career_profiles_updated_at
    BEFORE UPDATE ON public.student_career_profiles
    FOR EACH ROW EXECUTE FUNCTION public.careertwin_set_updated_at();

-- Strict Row-Level Security (RLS) on every user-owned table
DO $$
DECLARE
    tbl TEXT;
    tables TEXT[] := ARRAY[
        'user_account_preferences',
        'student_career_profiles',
        'student_skill_profiles',
        'assessment_sessions',
        'assessment_answers',
        'assessment_results',
        'recommendation_snapshots',
        'saved_careers',
        'skill_gap_snapshots',
        'adaptive_learning_roadmaps',
        'roadmap_task_progress',
        'roadmap_update_history',
        'mock_interview_sessions',
        'resume_analyses',
        'workspace_imports'
    ];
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
