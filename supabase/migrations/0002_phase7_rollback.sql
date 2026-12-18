-- CareerTwin AI — Phase 7 Rollback Script
-- Safely reverts Phase 7 tables & helper function. Run ONLY after backing up cloud data.

BEGIN;

DROP TABLE IF EXISTS public.workspace_imports CASCADE;
DROP TABLE IF EXISTS public.resume_analyses CASCADE;
DROP TABLE IF EXISTS public.mock_interview_sessions CASCADE;
DROP TABLE IF EXISTS public.roadmap_update_history CASCADE;
DROP TABLE IF EXISTS public.roadmap_task_progress CASCADE;
DROP TABLE IF EXISTS public.adaptive_learning_roadmaps CASCADE;
DROP TABLE IF EXISTS public.skill_gap_snapshots CASCADE;
DROP TABLE IF EXISTS public.saved_careers CASCADE;
DROP TABLE IF EXISTS public.recommendation_snapshots CASCADE;
DROP TABLE IF EXISTS public.assessment_results CASCADE;
DROP TABLE IF EXISTS public.assessment_answers CASCADE;
DROP TABLE IF EXISTS public.assessment_sessions CASCADE;
DROP TABLE IF EXISTS public.student_skill_profiles CASCADE;
DROP TABLE IF EXISTS public.student_career_profiles CASCADE;
DROP TABLE IF EXISTS public.user_account_preferences CASCADE;

DROP FUNCTION IF EXISTS public.careertwin_set_updated_at() CASCADE;

COMMIT;
