-- CareerTwin AI — Planned Phase 2 Database Schema (NOT APPLIED IN PHASE 1)
-- Enforces user-level data isolation via PostgreSQL Row-Level Security (RLS).

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE TABLE IF NOT EXISTS public.student_profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL UNIQUE,
    education_level TEXT NOT NULL,
    field_of_study TEXT NOT NULL,
    current_skills TEXT[] NOT NULL DEFAULT '{}',
    career_interests TEXT[] NOT NULL DEFAULT '{}',
    career_goal TEXT NOT NULL,
    daily_learning_minutes INTEGER NOT NULL CHECK (daily_learning_minutes BETWEEN 15 AND 480),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.skill_assessments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    module_id TEXT NOT NULL,
    topic_scores JSONB NOT NULL DEFAULT '{}'::jsonb,
    overall_score NUMERIC(5,2),
    completed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.learning_roadmaps (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    version_tag TEXT NOT NULL,
    milestones JSONB NOT NULL DEFAULT '[]'::jsonb,
    adaptation_reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Enable Row-Level Security for strict per-student isolation in Phase 2
ALTER TABLE public.student_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.skill_assessments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.learning_roadmaps ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Students manage own profile"
    ON public.student_profiles
    FOR ALL
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Students manage own assessments"
    ON public.skill_assessments
    FOR ALL
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Students manage own roadmaps"
    ON public.learning_roadmaps
    FOR ALL
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);
