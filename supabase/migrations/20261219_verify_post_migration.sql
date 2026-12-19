-- =============================================================================
-- CareerTwin AI — Post-Migration Verification SQL (Read-Only)
-- Run manually in Supabase SQL Editor after executing:
--   supabase/migrations/20261219_careertwin_consolidated_v1.sql
-- =============================================================================

-- 1. Verify all 18 expected tables exist with RLS ENABLED and FORCED
--    Expected: 18 rows, all rls_enabled = true, rls_forced = true,
--    4 policies on mutable tables / 3 policies on append-only tables.
SELECT
    c.relname AS table_name,
    c.relrowsecurity AS rls_enabled,
    c.relforcerowsecurity AS rls_forced,
    COUNT(p.policyname) AS policy_count
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
LEFT JOIN pg_policies p
    ON p.schemaname = n.nspname
    AND p.tablename = c.relname
WHERE n.nspname = 'public'
  AND c.relkind = 'r'
  AND c.relname IN (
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
      'workspace_imports',
      'ai_usage_logs',
      'mentor_conversations',
      'mentor_messages'
  )
GROUP BY c.relname, c.relrowsecurity, c.relforcerowsecurity
ORDER BY c.relname;

-- 2. Verify ZERO table privileges remain granted to PUBLIC or anon (Expected: 0 rows)
SELECT
    grantee,
    table_name,
    privilege_type
FROM information_schema.role_table_grants
WHERE table_schema = 'public'
  AND grantee IN ('PUBLIC', 'anon')
  AND table_name IN (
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
      'workspace_imports',
      'ai_usage_logs',
      'mentor_conversations',
      'mentor_messages'
  )
ORDER BY table_name, grantee;

-- 3. Verify least-privilege authenticated grants across all 18 tables
--    Mutable tables: DELETE, INSERT, SELECT, UPDATE
--    Append-only tables: DELETE, INSERT, SELECT (no UPDATE)
SELECT
    table_name,
    string_agg(privilege_type, ', ' ORDER BY privilege_type) AS authenticated_privileges
FROM information_schema.role_table_grants
WHERE table_schema = 'public'
  AND grantee = 'authenticated'
  AND table_name IN (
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
      'workspace_imports',
      'ai_usage_logs',
      'mentor_conversations',
      'mentor_messages'
  )
GROUP BY table_name
ORDER BY table_name;

-- 4. Verify sequence grants are restricted strictly to authenticated USAGE (0 PUBLIC/anon rows)
SELECT
    grantee,
    object_name AS sequence_name,
    privilege_type
FROM information_schema.role_usage_grants
WHERE object_schema = 'public'
  AND object_type = 'SEQUENCE'
  AND object_name LIKE '%_id_seq'
ORDER BY object_name, grantee;

-- 5. Verify composite parent-child cross-account constraints exist (Expected: 3 FK rows)
SELECT
    tc.table_name AS child_table,
    tc.constraint_name,
    string_agg(kcu.column_name, ', ' ORDER BY kcu.ordinal_position) AS fk_columns
FROM information_schema.table_constraints tc
JOIN information_schema.key_column_usage kcu
    ON tc.constraint_name = kcu.constraint_name
    AND tc.table_schema = kcu.table_schema
WHERE tc.table_schema = 'public'
  AND tc.constraint_type = 'FOREIGN KEY'
  AND tc.constraint_name IN (
      'fk_assessment_answers_session_owner',
      'fk_assessment_results_session_owner',
      'fk_mentor_messages_conv_owner'
  )
GROUP BY tc.table_name, tc.constraint_name
ORDER BY tc.table_name;

-- 6. Verify trigger helper uses SECURITY INVOKER (security_definer = false) & pinned search_path
SELECT
    p.proname AS function_name,
    p.prosecdef AS security_definer,
    p.proconfig AS function_config
FROM pg_proc p
JOIN pg_namespace n ON n.oid = p.pronamespace
WHERE n.nspname = 'public'
  AND p.proname = 'careertwin_set_updated_at';

SELECT
    trigger_name,
    event_object_table,
    action_timing,
    event_manipulation
FROM information_schema.triggers
WHERE trigger_schema = 'public'
  AND trigger_name LIKE 'trg_%'
ORDER BY event_object_table;

-- 7. Verify performance indexes on user_id / created_at lookup paths (Expected: 12 rows)
SELECT
    tablename,
    indexname
FROM pg_indexes
WHERE schemaname = 'public'
  AND indexname LIKE 'idx_%'
ORDER BY tablename, indexname;
