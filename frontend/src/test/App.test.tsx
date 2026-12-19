import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { AuthProvider } from '@/app/AuthContext';
import { BackendStatusProvider } from '@/app/BackendStatusContext';
import { routerConfig } from '@/app/router';
import { ProtectedRoute } from '@/components/auth/ProtectedRoute';
import { DashboardPage } from '@/features/dashboard/DashboardPage';
import { SignInPage } from '@/features/auth/SignInPage';
import { SignUpPage } from '@/features/auth/SignUpPage';
import { CareerDetailPage } from '@/features/career-explorer/CareerDetailPage';
import { CareerExplorerPage } from '@/features/career-explorer/CareerExplorerPage';
import { CareerMentorPage } from '@/features/career-mentor/CareerMentorPage';
import { LandingPage } from '@/features/landing/LandingPage';
import { validatePassword } from '@/schemas/validation';
import { StudentAnalyticsPage } from '@/features/analytics/StudentAnalyticsPage';
import { LearningRoadmapPage } from '@/features/learning-roadmap/LearningRoadmapPage';
import { MockInterviewPage } from '@/features/mock-interview/MockInterviewPage';
import { OnboardingPage } from '@/features/onboarding/OnboardingPage';
import { ResumeAnalyzerPage } from '@/features/resume-analyzer/ResumeAnalyzerPage';
import { SettingsPage } from '@/features/settings/SettingsPage';
import { SkillAssessmentPage } from '@/features/skill-assessment/SkillAssessmentPage';

function getRequestUrl(input: RequestInfo | URL): string {
  if (typeof input === 'string') {
    return input;
  }
  if (input instanceof URL) {
    return input.href;
  }
  return input.url;
}

const MOCK_RECOMMENDATIONS = [
  {
    rank: 1,
    career_id: 'ai_engineer',
    title: 'AI Engineer',
    domain: 'Artificial Intelligence',
    description: 'Integrates foundation models, retrieval pipelines, and evaluation harnesses.',
    alignment_score: 78.5,
    evidence_coverage: 60.0,
    evidence_status: 'partial',
    readiness_note: 'Partial diagnostic alignment.',
    score_breakdown: {
      assessment_alignment: 82.0,
      interest_alignment: 100.0,
      preference_alignment: 100.0,
      experience_alignment: 70.0,
      prerequisite_alignment: 60.0,
      weights_used: {
        assessment: 0.4,
        interest: 0.25,
        preference: 0.15,
        experience: 0.1,
        prerequisite: 0.1,
      },
    },
    verified_matched_skills: ['Applied AI & LLM Engineering'],
    self_reported_matched_skills: ['Python Service Engineering'],
    unassessed_skills: ['API & Full-Stack Integration'],
    missing_skills: [],
    recommended_next_assessments: ['Web Development'],
    explanation_reasons: ['Interest alignment (100%) matches Artificial Intelligence.'],
    ai_personalized_explanation: null,
    is_saved: false,
  },
  {
    rank: 2,
    career_id: 'cybersecurity_analyst',
    title: 'Cybersecurity Analyst',
    domain: 'Security & Infrastructure',
    description: 'Protects applications and systems via security audits.',
    alignment_score: 34.0,
    evidence_coverage: 0.0,
    evidence_status: 'insufficient',
    readiness_note: 'Early directional alignment only.',
    score_breakdown: {
      assessment_alignment: 0.0,
      interest_alignment: 0.0,
      preference_alignment: 0.0,
      experience_alignment: 20.0,
      prerequisite_alignment: 0.0,
      weights_used: {
        assessment: 0.4,
        interest: 0.25,
        preference: 0.15,
        experience: 0.1,
        prerequisite: 0.1,
      },
    },
    verified_matched_skills: [],
    self_reported_matched_skills: [],
    unassessed_skills: ['Web & Application Security'],
    missing_skills: [],
    recommended_next_assessments: ['Web Development'],
    explanation_reasons: ['No relevant Phase 2 skill assessments completed yet.'],
    ai_personalized_explanation: null,
    is_saved: false,
  },
];

function mockBackendApiFetch() {
  let activeRoadmapCompleted = false;
  let hasGeneratedRoadmap = false;

  const buildMockRoadmap = () => ({
    client_id: 'test-client',
    roadmap_id: 'roadmap-1',
    version_number: 1,
    career_id: 'ai_engineer',
    career_title: 'AI Engineer',
    domain: 'Artificial Intelligence',
    daily_learning_minutes: 60,
    total_tasks: 1,
    completed_tasks: activeRoadmapCompleted ? 1 : 0,
    completion_percentage: activeRoadmapCompleted ? 100 : 0,
    estimated_total_minutes: 45,
    estimated_remaining_minutes: activeRoadmapCompleted ? 0 : 45,
    explanation_engine: 'rule_based_deterministic',
    ai_provider_active: false,
    ai_provider_label: 'Rule-Based Adaptive Roadmap Engine (no external LLM configured)',
    ai_personalized_summary: null,
    adaptation_summary: 'Generated initial 1-week roadmap for AI Engineer.',
    adaptation_reasons: ['Prioritized Applied AI & LLM Engineering.'],
    weeks: [
      {
        week_number: 1,
        week_label: 'Week 1',
        focus_theme: 'Foundational Gaps & Baseline Verification',
        total_minutes: 45,
        tasks: [
          {
            task_id: 'task_concept_1234567890',
            week_number: 1,
            day_number: 1,
            title: 'Master Applied AI & LLM Engineering Fundamentals',
            skill: 'Applied AI & LLM Engineering',
            task_type: 'Concept',
            estimated_minutes: 45,
            priority: 'high',
            learning_objectives: ['Build RAG schema validation pipelines.'],
            practical_exercise: 'Implement typed prompt validation in Python.',
            resource_guidance: ['Applied LLM Engineering Guide: RAG Grounding & Schema Validation'],
            reassessment_category: 'ai_machine_learning',
            completed: activeRoadmapCompleted,
            completed_at: activeRoadmapCompleted ? '2026-12-18T10:00:00Z' : null,
            preserved_from_previous: false,
            adaptation_note: 'Prioritized gap.',
          },
        ],
      },
    ],
    history: [
      {
        version_number: 1,
        career_id: 'ai_engineer',
        career_title: 'AI Engineer',
        trigger_source: 'career_selected',
        change_summary: 'Generated initial 1-week roadmap for AI Engineer.',
        reasons: ['Prioritized Applied AI & LLM Engineering.'],
        created_at: '2026-12-18T09:50:00Z',
      },
    ],
    disclaimer: 'Diagnostic guidance only.',
  });

  return vi.spyOn(globalThis, 'fetch').mockImplementation((input, init) => {
    const url = getRequestUrl(input);
    const method = init?.method ?? 'GET';

    if (url.endsWith('/api/v1/auth/login') && method === 'POST') {
      const bodyStr = typeof init?.body === 'string' ? init.body : '{}';
      const parsed = JSON.parse(bodyStr) as { email?: string; password?: string };
      if (parsed.password === 'WrongPass1') {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              error: { code: 'INVALID_CREDENTIALS', message: 'Invalid email or password.' },
            }),
            { status: 401, headers: { 'Content-Type': 'application/json' } },
          ),
        );
      }
      return Promise.resolve(
        new Response(
          JSON.stringify({
            access_token: 'mock.jwt.token',
            expires_in: 3600,
            user: {
              user_id: '11111111-1111-4111-8111-111111111111',
              email: parsed.email ?? 'student@example.edu',
              full_name: 'Aarav Test',
              email_verified: true,
              role: 'authenticated',
              auth_mode: 'isolated_test',
            },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.endsWith('/api/v1/auth/session')) {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            user_id: '11111111-1111-4111-8111-111111111111',
            email: 'student@example.edu',
            full_name: 'Aarav Test',
            email_verified: true,
            role: 'authenticated',
            auth_mode: 'isolated_test',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.endsWith('/api/v1/auth/register') && method === 'POST') {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            user_id: '11111111-1111-4111-8111-111111111111',
            email: 'new.student@example.edu',
            full_name: 'New Student',
            email_verified: false,
            requires_email_verification: true,
            verification_token_preview: 'verify-token-123456',
            message: 'Verify your email token before signing in.',
          }),
          { status: 201, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.endsWith('/api/v1/auth/verify-email') && method === 'POST') {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            verified: true,
            message: 'Email verified cleanly. You can now sign in.',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.endsWith('/api/v1/account/profile')) {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            user_id: '11111111-1111-4111-8111-111111111111',
            email: 'student@example.edu',
            email_verified: true,
            display_name: 'Aarav Test',
            daily_learning_minutes: 60,
            weekly_digest_enabled: true,
            telemetry_opt_in: false,
            auth_mode: 'isolated_test',
            updated_at: '2026-12-18T10:00:00Z',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.endsWith('/api/v1/roadmaps/current')) {
      return Promise.resolve(
        new Response(
          JSON.stringify(hasGeneratedRoadmap ? buildMockRoadmap() : null),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.endsWith('/api/v1/roadmaps/generate') && method === 'POST') {
      hasGeneratedRoadmap = true;
      return Promise.resolve(
        new Response(JSON.stringify(buildMockRoadmap()), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }

    if (url.includes('/api/v1/roadmaps/tasks/') && method === 'POST') {
      activeRoadmapCompleted = !activeRoadmapCompleted;
      return Promise.resolve(
        new Response(JSON.stringify(buildMockRoadmap()), {
          status: 200,
          headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.endsWith('/api/v1/interviews/history')) {
      return Promise.resolve(
        new Response(JSON.stringify({ client_id: 'test-client', history: [] }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }

    if (url.endsWith('/api/v1/interviews/sessions') && method === 'POST') {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            session_id: '22222222-2222-4222-8222-222222222222',
            client_id: 'test-client',
            career_id: 'ai_engineer',
            career_title: 'AI Engineer',
            mode: 'technical',
            status: 'in_progress',
            total_questions: 1,
            answered_count: 0,
            overall_rubric_score: null,
            evaluation_engine: 'rule_based_deterministic',
            ai_provider_active: false,
            ai_provider_label: 'Rule-Based Rubric Interview Evaluator (no external LLM configured)',
            questions: [
              {
                question_id: 'tech-ai-rag-prompt-safety',
                order_index: 1,
                mode: 'technical',
                skill_focus: 'Applied AI & LLM Engineering',
                difficulty: 'intermediate',
                prompt: 'How do you guard against prompt injection and schema hallucinations?',
                personalization_reason: 'Prioritized for AI Engineer.',
                evaluation_criteria: ['Sanitize untrusted input', 'Validate schema with Pydantic'],
                answered: false,
              },
            ],
            evaluations: [],
            improvement_recommendations: [],
            disclaimer: 'Practice rubric coverage only.',
            created_at: '2026-12-18T10:15:00Z',
            completed_at: null,
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.includes('/api/v1/interviews/sessions/') && url.endsWith('/answers') && method === 'POST') {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            session_id: '22222222-2222-4222-8222-222222222222',
            client_id: 'test-client',
            career_id: 'ai_engineer',
            career_title: 'AI Engineer',
            mode: 'technical',
            status: 'completed',
            total_questions: 1,
            answered_count: 1,
            overall_rubric_score: 78.0,
            evaluation_engine: 'rule_based_deterministic',
            ai_provider_active: false,
            ai_provider_label: 'Rule-Based Rubric Interview Evaluator (no external LLM configured)',
            questions: [
              {
                question_id: 'tech-ai-rag-prompt-safety',
                order_index: 1,
                mode: 'technical',
                skill_focus: 'Applied AI & LLM Engineering',
                difficulty: 'intermediate',
                prompt: 'How do you guard against prompt injection and schema hallucinations?',
                personalization_reason: 'Prioritized for AI Engineer.',
                evaluation_criteria: ['Sanitize untrusted input', 'Validate schema with Pydantic'],
                answered: true,
              },
            ],
            evaluations: [
              {
                question_id: 'tech-ai-rag-prompt-safety',
                skill_focus: 'Applied AI & LLM Engineering',
                prompt: 'How do you guard against prompt injection and schema hallucinations?',
                answer_word_count: 14,
                rubric_score: 78.0,
                matched_concepts: ['pydantic', 'sanitize'],
                missing_concepts: ['timeout'],
                criterion_breakdown: [
                  { criterion: 'Sanitize untrusted input', met: true, detail: 'Matched concepts.' },
                ],
                feedback_summary: 'Covered 2/3 expected rubric concepts.',
                suggested_improvements: ['Mention bounded HTTP timeouts and fallback.'],
                reference_answer: 'Sanitize untrusted delimiters and validate JSON with Pydantic.',
                ai_semantic_feedback: null,
                evaluation_engine: 'rule_based_deterministic',
                limitation_note: 'Evaluated with the rule-based rubric baseline.',
              },
            ],
            improvement_recommendations: ['Mention bounded HTTP timeouts and fallback.'],
            disclaimer: 'Practice rubric coverage only.',
            created_at: '2026-12-18T10:15:00Z',
            completed_at: '2026-12-18T10:16:00Z',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.endsWith('/api/v1/analytics/overview')) {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            user_id: '11111111-1111-4111-8111-111111111111',
            target_career_id: 'ai_engineer',
            target_career_title: 'AI Engineer',
            assessments_completed: 2,
            overall_mastery_score: 76.5,
            daily_learning_minutes: 60,
            roadmap_completion_percentage: 25.0,
            roadmap_completed_tasks: 1,
            roadmap_total_tasks: 4,
            estimated_completed_minutes: 30,
            estimated_remaining_minutes: 90,
            self_reported_skills: ['Python'],
            demonstrated_skills: ['Python Programming'],
            unassessed_categories: ['Database Management'],
            skill_gap_distribution: { demonstrated_strength: 2, unassessed: 2 },
            skill_mastery_series: [
              {
                category: 'python_programming',
                category_label: 'Python Programming',
                proficiency_score: 85.0,
                demonstrated_level: 'Advanced',
                questions_answered: 5,
                is_assessed: true,
              },
            ],
            career_alignment_comparison: [
              { career_id: 'ai_engineer', title: 'AI Engineer', alignment_score: 78, evidence_coverage: 50 },
            ],
            assessment_history_series: [
              {
                session_id: 's1',
                assessment_title: 'Python Programming',
                category_label: 'Python Programming',
                overall_score: 85.0,
                raw_accuracy: 80.0,
                questions_answered: 5,
                completed_at: '2026-12-18T10:00:00Z',
                date_label: '2026-12-18',
              },
            ],
            reassessment_improvements: [
              {
                category: 'python_programming',
                category_label: 'Python Programming',
                attempts_count: 2,
                first_score: 65.0,
                latest_score: 85.0,
                score_delta: 20.0,
              },
            ],
            roadmap_version_trends: [],
            interview_performance_series: [],
            resume_history_series: [],
            milestones: [
              {
                key: 'first_assessment',
                label: 'First Skill Assessment Verified',
                completed: true,
                detail: '2 diagnostic assessment(s) recorded.',
              },
            ],
            disclaimer: 'Verified student analytics only.',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.endsWith('/api/v1/ai/status')) {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            provider: 'mock',
            mode: 'simulated_mock',
            mode_label: 'Simulated AI — development mode',
            is_live_ai: false,
            is_simulated: true,
            model: 'careertwin-simulated-mock-v1',
            daily_limit: 120,
            requests_today: 1,
            feature_flags: { mentor: true },
            limitations: 'Simulated AI development mode active.',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.endsWith('/api/v1/mentor/conversations') && method === 'GET') {
      return Promise.resolve(
        new Response(JSON.stringify({ conversations: [] }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }

    if (
      (url.endsWith('/api/v1/mentor/chat') || url.endsWith('/api/v1/mentor/chat/stream')) &&
      method === 'POST'
    ) {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            conversation_id: '44444444-4444-4444-8444-444444444444',
            title: 'What should I study today?',
            user_message: {
              message_id: 'u1',
              role: 'user',
              content: 'What should I study today?',
              ai_mode: 'rule_based',
              mode_label: 'Student Question',
              cited_evidence: [],
              limitations: '',
              fallback_used: false,
              created_at: '2026-12-18T12:00:00Z',
            },
            assistant_message: {
              message_id: 'a1',
              role: 'assistant',
              content: '[Simulated AI] Focus on AI Engineer roadmap Milestone 1 today.',
              ai_mode: 'simulated_mock',
              mode_label: 'Simulated AI — development mode',
              cited_evidence: [
                { evidence_id: 'evidence:rec:ai_engineer', label: 'Top recommendation: AI Engineer' },
              ],
              limitations: 'Simulated AI response grounded on your local records.',
              fallback_used: false,
              created_at: '2026-12-18T12:00:01Z',
            },
            suggested_follow_ups: ['What skills am I missing for my target career?'],
            advisory_only_notice: 'Advisory only.',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.endsWith('/api/v1/resumes/history')) {
      return Promise.resolve(
        new Response(JSON.stringify({ client_id: 'test-client', history: [] }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }

    if (url.endsWith('/api/v1/resumes/analyze') && method === 'POST') {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            analysis_id: '33333333-3333-4333-8333-333333333333',
            client_id: 'test-client',
            career_id: 'ai_engineer',
            career_title: 'AI Engineer',
            source_type: 'txt',
            extracted_word_count: 65,
            extracted_char_count: 420,
            keyword_coverage_percentage: 75.0,
            jd_keyword_overlap_percentage: 50.0,
            matched_skills: ['Applied AI & LLM Engineering', 'Python Service Engineering'],
            missing_keywords: ['Evaluation & Structured Data'],
            matched_jd_keywords: ['python'],
            missing_jd_keywords: ['docker'],
            present_sections: ['Technical Skills', 'Projects'],
            incomplete_sections: ['Education'],
            improvement_opportunities: ['Add missing section: Education.'],
            recommended_projects: ['Build an evaluated RAG pipeline.'],
            recommended_learning_actions: ['Verify Python skills in assessments.'],
            analysis_engine: 'rule_based_deterministic',
            ai_provider_active: false,
            ai_provider_label: 'Rule-Based Resume Keyword Analyzer (no external LLM configured)',
            ai_tailored_advice: null,
            privacy_notice: 'Original files omitted.',
            disclaimer: 'Keyword overlap does not guarantee ATS selection.',
            created_at: '2026-12-18T10:18:00Z',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.includes('/api/v1/health')) {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            status: 'healthy',
            service: 'CareerTwin AI API',
            environment: 'test',
            phase: 'Phase 3 — Intelligent Career Recommendation Engine',
            timestamp: '2026-12-18T00:00:00Z',
            dependencies: [],
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.includes('/api/v1/version')) {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            name: 'CareerTwin AI API',
            version: '0.3.0',
            api_prefix: '/api/v1',
            environment: 'test',
            python_version: '3.12.10',
            ai_provider: 'none',
            phase: 'Phase 3 — Intelligent Career Recommendation Engine',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.endsWith('/api/v1/profile') && method === 'GET') {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            client_id: 'test-client',
            configured: false,
            department: '',
            academic_year: '',
            self_reported_skills: [],
            assessment_verified_skills: ['Python Programming (85%)'],
            career_interests: [],
            preferred_roles: [],
            experience_level: 'beginner',
            daily_learning_minutes: 60,
            short_term_goal: '',
            long_term_goal: '',
            updated_at: null,
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.endsWith('/api/v1/profile') && method === 'PUT') {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            client_id: 'test-client',
            configured: true,
            department: 'Computer Science',
            academic_year: 'Undergraduate (3rd Year)',
            self_reported_skills: ['Python'],
            assessment_verified_skills: ['Python Programming (85%)'],
            career_interests: ['Applied AI & LLMs'],
            preferred_roles: ['AI Engineer'],
            experience_level: 'beginner',
            daily_learning_minutes: 60,
            short_term_goal: 'Build AI services',
            long_term_goal: '',
            updated_at: '2026-12-18T00:00:00Z',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.endsWith('/api/v1/recommendations')) {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            client_id: 'test-client',
            snapshot_id: 'snap-1',
            generated_at: '2026-12-18T00:00:00Z',
            trigger_source: 'auto_sync',
            profile_configured: true,
            assessments_completed: 1,
            explanation_engine: 'rule_based_deterministic',
            ai_provider_active: false,
            ai_provider_label: 'Rule-Based Hybrid Recommendation Engine (no external LLM configured)',
            recommendations: MOCK_RECOMMENDATIONS,
            disclaimer: 'Alignment scores are educational guidance only.',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.endsWith('/api/v1/recommendations/history')) {
      return Promise.resolve(
        new Response(
          JSON.stringify({ client_id: 'test-client', history: [] }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.endsWith('/api/v1/careers/saved/list')) {
      return Promise.resolve(
        new Response(
          JSON.stringify({ client_id: 'test-client', saved_careers: [] }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.endsWith('/api/v1/careers')) {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            careers: [
              {
                id: 'ai_engineer',
                title: 'AI Engineer',
                domain: 'Artificial Intelligence',
                description: 'Integrates LLM pipelines.',
                required_technical_skills: [],
                relevant_soft_skills: [],
                foundational_prerequisites: [],
                learning_objectives: [],
                is_saved: false,
              },
            ],
            total_count: 1,
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.endsWith('/api/v1/careers/ai_engineer')) {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            id: 'ai_engineer',
            title: 'AI Engineer',
            domain: 'Artificial Intelligence',
            description: 'Integrates foundation models and evaluation pipelines.',
            required_technical_skills: [
              {
                skill: 'Python Service Engineering',
                weight: 0.25,
                assessment_category: 'python_programming',
              },
            ],
            relevant_soft_skills: ['Experimentation discipline'],
            foundational_prerequisites: ['Python programming'],
            typical_responsibilities: ['Build provider-agnostic AI adapters'],
            beginner_projects: ['Document Q&A assistant'],
            learning_objectives: ['Prevent hallucinations'],
            is_saved: false,
            personalized_alignment: MOCK_RECOMMENDATIONS[0],
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.includes('/api/v1/skill-gaps/history/list')) {
      return Promise.resolve(
        new Response(
          JSON.stringify({ client_id: 'test-client', history: [] }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.includes('/api/v1/skill-gaps/ai_engineer')) {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            client_id: 'test-client',
            snapshot_id: 'gap-1',
            generated_at: '2026-12-18T00:00:00Z',
            trigger_source: 'career_selected',
            career_id: 'ai_engineer',
            career_title: 'AI Engineer',
            domain: 'Artificial Intelligence',
            assessment_evidence_coverage: 25.0,
            career_preparation_progress: 35.0,
            evidence_sufficiency: 'partial',
            explanation_engine: 'rule_based_deterministic',
            ai_provider_active: false,
            ai_provider_label: 'Rule-Based Skill Gap Engine (no external LLM configured)',
            ai_personalized_summary: null,
            counts_by_classification: {
              demonstrated_strength: 1,
              developing_skill: 0,
              verified_skill_gap: 0,
              self_reported_unverified: 0,
              unassessed: 1,
            },
            skills: [
              {
                skill: 'Python Service Engineering',
                weight: 0.25,
                tier: 'foundational',
                classification: 'demonstrated_strength',
                classification_label: 'Demonstrated Strength',
                priority: 'low',
                priority_score: 2.0,
                current_proficiency: 90.0,
                target_proficiency: 80.0,
                gap_points: 0.0,
                domain_context_score: 90.0,
                is_framework_specific: false,
                assessment_category: 'python_programming',
                assessment_category_label: 'Python Programming',
                questions_answered: 5,
                uncertainty_flag: false,
                prerequisite_blocked: false,
                prerequisites: [],
                why_it_matters: 'AI services rely on Python.',
                evidence_note: 'Verified by Python Programming assessment (90%).',
                recommended_action: 'Maintain clean async patterns.',
                practical_exercise: 'Build async adapter.',
                relevant_reassessment: 'Python Programming',
              },
              {
                skill: 'Applied AI & LLM Engineering',
                weight: 0.35,
                tier: 'advanced',
                classification: 'unassessed',
                classification_label: 'Unassessed',
                priority: 'high',
                priority_score: 24.8,
                current_proficiency: null,
                target_proficiency: 80.0,
                gap_points: null,
                domain_context_score: null,
                is_framework_specific: true,
                assessment_category: 'ai_machine_learning',
                assessment_category_label: 'Artificial Intelligence and Machine Learning',
                questions_answered: 0,
                uncertainty_flag: true,
                prerequisite_blocked: false,
                prerequisites: ['Python Service Engineering'],
                why_it_matters: 'RAG and evaluation matter.',
                evidence_note: 'Not yet assessed; treated as unknown rather than weak.',
                recommended_action: 'Practice RAG pipelines.',
                practical_exercise: 'Build fallback adapter.',
                relevant_reassessment: 'Artificial Intelligence and Machine Learning',
              },
            ],
            missing_prerequisites: [],
            learning_priorities: [
              {
                rank: 1,
                skill: 'Applied AI & LLM Engineering',
                priority: 'high',
                priority_score: 24.8,
                classification: 'unassessed',
                target_proficiency: 80.0,
                current_proficiency: null,
                recommended_action: 'Practice RAG pipelines.',
                practical_exercise: 'Build fallback adapter.',
                relevant_reassessment: 'Artificial Intelligence and Machine Learning',
                rationale: 'Not yet assessed; treated as unknown.',
              },
            ],
            recommended_next_assessments: ['Artificial Intelligence and Machine Learning'],
            evidence_and_uncertainty_notes: ['25% evidence coverage.'],
            roadmap_handoff: {
              target_career_id: 'ai_engineer',
              target_career_title: 'AI Engineer',
              daily_learning_minutes: 60,
              ordered_focus_categories: ['ai_machine_learning'],
              foundational_first_skills: [],
              assessments_needed_first: ['Artificial Intelligence and Machine Learning'],
            },
            disclaimer: 'Diagnostic guidance only.',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.endsWith('/api/v1/assessments')) {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            assessments: [
              {
                id: 'python_programming',
                title: 'Python Programming',
                category: 'python_programming',
                category_group: 'Technical',
                description: 'Core syntax, data structures, and OOP.',
                question_count: 1,
                estimated_minutes: 8,
                available_question_pool: 9,
                instructions: ['Select starting level before beginning.'],
              },
            ],
            total_curated_questions: 72,
            evaluation_method: 'Rule-based deterministic adaptive engine (non-ML)',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.endsWith('/api/v1/assessments/history')) {
      return Promise.resolve(
        new Response(
          JSON.stringify({ client_id: 'test-client', sessions: [] }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.endsWith('/api/v1/skills/profile')) {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            client_id: 'test-client',
            assessments_completed: 0,
            categories_assessed: 0,
            total_categories: 8,
            overall_mastery_score: null,
            strongest_categories: [],
            focus_categories: [],
            skills: [],
            evaluation_method: 'Rule-based deterministic aggregation',
            disclaimer: 'Diagnostic only.',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.endsWith('/api/v1/assessments/sessions') && method === 'POST') {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            session_id: '11111111-1111-4111-8111-111111111111',
            session_token: 'mock-session-token',
            assessment_id: 'python_programming',
            assessment_title: 'Python Programming',
            starting_level: 'beginner',
            current_difficulty: 'beginner',
            total_questions: 1,
            instructions: ['Select starting level.'],
            first_question: {
              question_id: 'py-beg-01',
              category: 'python_programming',
              category_label: 'Python Programming',
              difficulty: 'beginner',
              prompt: 'Which Python collection is ordered and mutable?',
              options: ['tuple', 'set', 'list', 'frozenset'],
              skill_tags: ['Data Types'],
              question_number: 1,
              total_questions: 1,
            },
          }),
          { status: 201, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.includes('/answer') && method === 'POST') {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            session_id: '11111111-1111-4111-8111-111111111111',
            question_id: 'py-beg-01',
            accepted: true,
            skipped: false,
            previous_difficulty: 'beginner',
            next_difficulty: 'beginner',
            difficulty_changed: false,
            adjustment_reason: 'Maintained current difficulty.',
            answered_count: 1,
            total_questions: 1,
            ready_to_complete: true,
            next_question: null,
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    if (url.includes('/complete') && method === 'POST') {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            session_id: '11111111-1111-4111-8111-111111111111',
            assessment_id: 'python_programming',
            assessment_title: 'Python Programming',
            starting_level: 'beginner',
            completed_at: '2026-12-18T00:00:00Z',
            overall_score: 100,
            raw_accuracy: 100,
            completion_rate: 100,
            questions_planned: 1,
            questions_delivered: 1,
            questions_answered: 1,
            questions_correct: 1,
            questions_skipped: 0,
            is_incomplete: false,
            demonstrated_level: 'Insufficient Evidence',
            evidence_sufficiency: 'insufficient',
            evaluation_method: 'Rule-based deterministic adaptive engine (non-ML)',
            topic_breakdown: [],
            strongest_skills: [],
            weakest_skills: [],
            recommended_topics: [],
            evidence_and_limitations: ['Evaluated 1 answered question.'],
            difficulty_progression: [],
            question_reviews: [
              {
                question_id: 'py-beg-01',
                question_order: 1,
                category: 'python_programming',
                category_label: 'Python Programming',
                difficulty: 'beginner',
                prompt: 'Which Python collection is ordered and mutable?',
                options: ['tuple', 'set', 'list', 'frozenset'],
                selected_index: 2,
                skipped: false,
                is_correct: true,
                correct_index: 2,
                explanation: 'A Python list is ordered and mutable.',
                skill_tags: ['Data Types'],
              },
            ],
            disclaimer: 'Diagnostic only; not a placement prediction.',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }

    return Promise.resolve(new Response('{}', { status: 404 }));
  });
}

describe('CareerTwin AI Phase 1-3 Frontend', () => {
  it('renders LandingPage with core CTA actions and cycle stages', () => {
    render(
      <MemoryRouter>
        <LandingPage />
      </MemoryRouter>,
    );

    expect(
      screen.getByRole('heading', { name: /career guidance that adapts as your skills grow/i }),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /get started/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /sign in/i })).toBeInTheDocument();
    expect(screen.getByText('Assess')).toBeInTheDocument();
    expect(screen.getByText('Adapt')).toBeInTheDocument();
  });

  it('validates SignInPage form fields and handles auth error responses', async () => {
    window.localStorage.clear();
    mockBackendApiFetch();
    const user = userEvent.setup();
    render(
      <AuthProvider>
        <MemoryRouter>
          <SignInPage />
        </MemoryRouter>
      </AuthProvider>,
    );

    await user.click(screen.getByRole('button', { name: /^sign in$/i }));
    expect(screen.getByText('Email address is required.')).toBeInTheDocument();
    expect(screen.getByText('Password is required.')).toBeInTheDocument();

    await user.type(screen.getByLabelText(/email address/i), 'student@example.edu');
    await user.type(screen.getByLabelText(/password/i), 'WrongPass1');
    await user.click(screen.getByRole('button', { name: /^sign in$/i }));

    await waitFor(() => {
      expect(screen.getByText(/invalid email or password/i)).toBeInTheDocument();
    });
  });

  it('enforces step validation and displays verified skills on OnboardingPage', async () => {
    mockBackendApiFetch();
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <OnboardingPage />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /continue/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(
      screen.getByText(/select your academic year and enter your department/i),
    ).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /undergraduate \(3rd year\)/i }));
    await user.type(screen.getByLabelText(/department or field of study/i), 'Computer Science');
    await user.click(screen.getByRole('button', { name: /continue/i }));

    expect(screen.getByText(/existing technical skills \(self-reported\)/i)).toBeInTheDocument();
    expect(screen.getByText('Python Programming (85%)')).toBeInTheDocument();
  });

  it('loads and filters live recommendations on CareerExplorerPage', async () => {
    mockBackendApiFetch();
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <CareerExplorerPage />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByRole('heading', { level: 2, name: 'AI Engineer' })).toBeInTheDocument();
    });

    const searchInput = screen.getByLabelText(/search career roles or skills/i);
    await user.type(searchInput, 'Cybersecurity');

    expect(
      screen.getByRole('heading', { level: 2, name: 'Cybersecurity Analyst' }),
    ).toBeInTheDocument();
    expect(screen.queryByRole('heading', { level: 2, name: 'AI Engineer' })).not.toBeInTheDocument();
  });

  it('displays student career workspace and Top Recommended Career without developer status clutter', async () => {
    window.localStorage.setItem(
      'careertwin_isolated_auth_session',
      JSON.stringify({
        accessToken: 'mock.jwt.token',
        expiresAtMs: Date.now() + 3600_000,
        user: {
          userId: '11111111-1111-4111-8111-111111111111',
          email: 'student@example.edu',
          fullName: 'Aarav Test',
          emailVerified: true,
          authMode: 'isolated_test',
        },
      }),
    );
    mockBackendApiFetch();

    const protectedGroup = routerConfig[2];
    const shellGroup = protectedGroup?.children[0];

    render(
      <BackendStatusProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={['/dashboard']}>
            <Routes>
              <Route element={protectedGroup?.element}>
                <Route element={shellGroup?.element}>
                  <Route path="/dashboard" element={<DashboardPage />} />
                </Route>
              </Route>
            </Routes>
          </MemoryRouter>
        </AuthProvider>
      </BackendStatusProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText('AI Engineer')).toBeInTheDocument();
    });
    expect(screen.getByText(/welcome back, aarav test/i)).toBeInTheDocument();
    expect(screen.queryByText(/Live Backend Connection Status/i)).not.toBeInTheDocument();
    expect(screen.getByText(/AI Career Mentor Quick Access/i)).toBeInTheDocument();
  });

  it('displays assessment discovery prompt on Dashboard when no assessment evidence exists', async () => {
    mockBackendApiFetch();
    const origFetch = globalThis.fetch;
    vi.spyOn(globalThis, 'fetch').mockImplementation((input, init) => {
      const url = getRequestUrl(input);
      if (url.endsWith('/api/v1/skills/profile')) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              client_id: 'test-client',
              assessments_completed: 0,
              categories_assessed: 0,
              total_categories: 8,
              overall_mastery_score: null,
              strongest_categories: [],
              focus_categories: [],
              skills: [],
              evaluation_method: 'Rule-based deterministic aggregation',
              disclaimer: 'Diagnostic only.',
            }),
            { status: 200, headers: { 'Content-Type': 'application/json' } },
          ),
        );
      }
      if (url.endsWith('/api/v1/recommendations')) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              client_id: 'test-client',
              snapshot_id: 'snap-0',
              generated_at: '2026-12-18T00:00:00Z',
              trigger_source: 'profile_only',
              profile_configured: true,
              assessments_completed: 0,
              explanation_engine: 'rule_based_deterministic',
              ai_provider_active: false,
              ai_provider_label: 'Rule-based analysis',
              recommendations: MOCK_RECOMMENDATIONS,
              disclaimer: 'Alignment scores are educational guidance only.',
            }),
            { status: 200, headers: { 'Content-Type': 'application/json' } },
          ),
        );
      }
      return origFetch(input, init);
    });

    render(
      <AuthProvider>
        <MemoryRouter>
          <DashboardPage />
        </MemoryRouter>
      </AuthProvider>,
    );

    await waitFor(() => {
      expect(
        screen.getByText('Complete your assessment to discover your recommended career'),
      ).toBeInTheDocument();
    });
  });

  it('renders development System Status inside SettingsPage', async () => {
    mockBackendApiFetch();
    render(
      <BackendStatusProvider>
        <AuthProvider>
          <MemoryRouter>
            <SettingsPage />
          </MemoryRouter>
        </AuthProvider>
      </BackendStatusProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText(/System Status \(Development\)/i)).toBeInTheDocument();
    });
    await waitFor(() => {
      expect(screen.getByText(/API v0\.3\.0/i)).toBeInTheDocument();
    });
  });

  it('redirects unauthenticated users from protected routes to SignInPage', async () => {
    window.localStorage.clear();
    mockBackendApiFetch();

    render(
      <AuthProvider>
        <MemoryRouter initialEntries={['/dashboard']}>
          <Routes>
            <Route path="/auth/sign-in" element={<SignInPage />} />
            <Route element={<ProtectedRoute />}>
              <Route path="/dashboard" element={<div>Private Content</div>} />
            </Route>
          </Routes>
        </MemoryRouter>
      </AuthProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText(/sign in to careertwin ai/i)).toBeInTheDocument();
    });
    expect(screen.queryByText('Private Content')).not.toBeInTheDocument();
  });

  it('registers and verifies student email on SignUpPage', async () => {
    window.localStorage.clear();
    mockBackendApiFetch();
    const user = userEvent.setup();

    render(
      <AuthProvider>
        <MemoryRouter>
          <SignUpPage />
        </MemoryRouter>
      </AuthProvider>,
    );

    await user.type(screen.getByLabelText(/full name/i), 'New Student');
    await user.type(screen.getByLabelText(/email address/i), 'new.student@example.edu');
    await user.type(screen.getByLabelText(/^password$/i), 'Password123');
    await user.type(screen.getByLabelText(/confirm password/i), 'Password123');
    await user.click(screen.getByRole('button', { name: /create account/i }));

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /confirm email verification/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /confirm email verification/i }));

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /proceed to sign in/i })).toBeInTheDocument();
    });
  });

  it('runs a full SkillAssessmentPage workflow from start to results and explanations', async () => {
    mockBackendApiFetch();
    const user = userEvent.setup();

    render(
      <MemoryRouter>
        <SkillAssessmentPage />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByRole('heading', { level: 2, name: 'Python Programming' })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /start adaptive assessment/i }));

    await waitFor(() => {
      expect(
        screen.getAllByText('Which Python collection is ordered and mutable?').length,
      ).toBeGreaterThan(0);
    });

    await user.click(screen.getByRole('radio', { name: 'list' }));
    await user.click(screen.getByRole('button', { name: /submit & view results/i }));

    await waitFor(() => {
      expect(screen.getByText('Python Programming — Results')).toBeInTheDocument();
    });
    expect(screen.getByText(/a python list is ordered and mutable\./i)).toBeInTheDocument();
  });

  it('renders Phase 4 Skill Gap Analysis on CareerDetailPage', async () => {
    mockBackendApiFetch();

    render(
      <MemoryRouter initialEntries={['/careers/ai_engineer']}>
        <Routes>
          <Route path="/careers/:careerId" element={<CareerDetailPage />} />
        </Routes>
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(
        screen.getByRole('heading', { name: /skill gap diagnostics & learning priorities/i }),
      ).toBeInTheDocument();
    });
    expect(screen.getByText('35%')).toBeInTheDocument();
    expect(screen.getByText('25%')).toBeInTheDocument();
    expect(screen.getByText('#1 Applied AI & LLM Engineering')).toBeInTheDocument();
  });

  it('generates and toggles tasks in Phase 5 LearningRoadmapPage', async () => {
    mockBackendApiFetch();
    const user = userEvent.setup();

    render(
      <MemoryRouter>
        <LearningRoadmapPage />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /generate roadmap/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /generate roadmap/i }));

    await waitFor(() => {
      expect(
        screen.getByText('Master Applied AI & LLM Engineering Fundamentals'),
      ).toBeInTheDocument();
    });

    await user.click(
      screen.getByRole('button', {
        name: /mark master applied ai & llm engineering fundamentals complete/i,
      }),
    );

    await waitFor(() => {
      expect(screen.getByText('1 of 1 tasks completed')).toBeInTheDocument();
    });
  });

  it('starts a Phase 6 MockInterviewPage session and evaluates an answer', async () => {
    mockBackendApiFetch();
    const user = userEvent.setup();

    render(
      <MemoryRouter>
        <MockInterviewPage />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(
        screen.getByRole('button', { name: /start personalized interview/i }),
      ).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /start personalized interview/i }));

    await waitFor(() => {
      expect(
        screen.getByText('How do you guard against prompt injection and schema hallucinations?'),
      ).toBeInTheDocument();
    });

    await user.type(
      screen.getByLabelText(/your written answer/i),
      'We sanitize untrusted text and validate structured outputs with Pydantic schemas.',
    );
    await user.click(screen.getByRole('button', { name: /submit & view feedback/i }));

    await waitFor(() => {
      expect(screen.getByText(/rubric coverage: 78%/i)).toBeInTheDocument();
    });
    expect(
      screen.getAllByText(/mention bounded http timeouts and fallback/i).length,
    ).toBeGreaterThan(0);
  });

  it('analyzes a synthetic resume upload on Phase 6 ResumeAnalyzerPage', async () => {
    mockBackendApiFetch();
    const user = userEvent.setup();

    render(
      <MemoryRouter>
        <ResumeAnalyzerPage />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /analyze resume/i })).toBeInTheDocument();
    });

    const file = new File(
      ['Skills: Python FastAPI Pydantic Projects: Evaluated RAG service'],
      'synthetic_resume.txt',
      { type: 'text/plain' },
    );
    const fileInput = document.querySelector('#resume-file-upload') as HTMLInputElement;
    await user.upload(fileInput, file);
    await user.click(screen.getByRole('button', { name: /analyze resume/i }));

    await waitFor(() => {
      expect(screen.getByText('75%')).toBeInTheDocument();
    });
    expect(screen.getByText('Applied AI & LLM Engineering')).toBeInTheDocument();
  });

  it('sends a question and renders Simulated AI grounded response on Phase 8 CareerMentorPage', async () => {
    mockBackendApiFetch();
    const user = userEvent.setup();

    render(
      <MemoryRouter>
        <CareerMentorPage />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText('What should I study today?')).toBeInTheDocument();
    });

    await user.click(screen.getByText('What should I study today?'));

    await waitFor(() => {
      expect(
        screen.getByText('[Simulated AI] Focus on AI Engineer roadmap Milestone 1 today.'),
      ).toBeInTheDocument();
    });
    expect(screen.getByText('Top recommendation: AI Engineer')).toBeInTheDocument();
    expect(screen.getAllByText('Simulated AI — development mode').length).toBeGreaterThan(0);
  });

  it('renders account-scoped charts and reassessment deltas on Phase 9 StudentAnalyticsPage', async () => {
    mockBackendApiFetch();

    render(
      <MemoryRouter>
        <StudentAnalyticsPage />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText('Student Analytics')).toBeInTheDocument();
    });
    expect(screen.getByText('76.5%')).toBeInTheDocument();
    expect(screen.getByText(/65% → 85% \(\+20%\)/)).toBeInTheDocument();
    expect(screen.getByText('First Skill Assessment Verified')).toBeInTheDocument();
  });

  it('enforces 8-character minimum password validation cleanly', () => {
    expect(validatePassword('Pass123')).toBe('Password must be at least 8 characters.');
    expect(validatePassword('Pass1234', true)).toBeUndefined();
  });
});
