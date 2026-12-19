import { useEffect, useState } from 'react';
import {
  ArrowRight,
  Award,
  BarChart3,
  Bot,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Compass,
  FileSearch,
  History,
  Map,
  MessageSquareCode,
  Sparkles,
  Target,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useAuth } from '@/app/useAuth';
import { PageHeader } from '@/components/layout/PageHeader';
import { AIModeBadge } from '@/components/ui/AIModeBadge';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { EmptyState, PageSkeleton } from '@/components/ui/StatusStates';
import { fetchAssessmentHistory, fetchSkillProfile } from '@/services/assessmentService';
import {
  fetchCareerProfile,
  fetchRecommendationHistory,
  fetchRecommendations,
  fetchSavedCareers,
} from '@/services/careerService';
import { fetchInterviewHistory } from '@/services/interviewService';
import { fetchResumeHistory } from '@/services/resumeService';
import { fetchCurrentRoadmap } from '@/services/roadmapService';
import { fetchSkillGapAnalysis } from '@/services/skillGapService';
import type {
  AssessmentHistoryEntry,
  InterviewHistoryEntry,
  LearningRoadmapResponse,
  RecommendationHistoryEntry,
  RecommendationListResponse,
  ResumeHistoryEntry,
  SkillGapAnalysisResponse,
  StudentCareerProfileResponse,
  StudentSkillProfileResponse,
} from '@/types/domain';

const MENTOR_QUICK_PROMPTS = [
  'What should I study today?',
  'What skills am I missing for my target career?',
  'How can I improve my interview performance?',
];

export function DashboardPage() {
  const { session } = useAuth();
  const [loading, setLoading] = useState(true);
  const [skillProfile, setSkillProfile] = useState<StudentSkillProfileResponse | null>(null);
  const [careerProfile, setCareerProfile] = useState<StudentCareerProfileResponse | null>(null);
  const [latestSession, setLatestSession] = useState<AssessmentHistoryEntry | null>(null);
  const [recResponse, setRecResponse] = useState<RecommendationListResponse | null>(null);
  const [recHistory, setRecHistory] = useState<RecommendationHistoryEntry[]>([]);
  const [savedCount, setSavedCount] = useState(0);
  const [gapAnalysis, setGapAnalysis] = useState<SkillGapAnalysisResponse | null>(null);
  const [roadmap, setRoadmap] = useState<LearningRoadmapResponse | null>(null);
  const [latestInterview, setLatestInterview] = useState<InterviewHistoryEntry | null>(null);
  const [latestResume, setLatestResume] = useState<ResumeHistoryEntry | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    void Promise.allSettled([
      fetchSkillProfile(controller.signal),
      fetchCareerProfile(controller.signal),
      fetchAssessmentHistory(controller.signal),
      fetchRecommendations(controller.signal),
      fetchRecommendationHistory(controller.signal),
      fetchSavedCareers(controller.signal),
      fetchCurrentRoadmap(controller.signal),
      fetchInterviewHistory(controller.signal),
      fetchResumeHistory(controller.signal),
    ])
      .then((results) => {
        if (controller.signal.aborted) {
          return undefined;
        }
        const [
          profileRes,
          cProfileRes,
          historyRes,
          recRes,
          recHistRes,
          savedRes,
          roadmapRes,
          interviewRes,
          resumeRes,
        ] = results;
        const profile = profileRes.status === 'fulfilled' ? profileRes.value : null;
        const cProfile = cProfileRes.status === 'fulfilled' ? cProfileRes.value : null;
        const history = historyRes.status === 'fulfilled' ? historyRes.value : null;
        const recommendations = recRes.status === 'fulfilled' ? recRes.value : null;
        const recHist = recHistRes.status === 'fulfilled' ? recHistRes.value : null;
        const saved = savedRes.status === 'fulfilled' ? savedRes.value : null;
        const activeRoadmap = roadmapRes.status === 'fulfilled' ? roadmapRes.value : null;
        const interviewHist = interviewRes.status === 'fulfilled' ? interviewRes.value : null;
        const resumeHist = resumeRes.status === 'fulfilled' ? resumeRes.value : null;

        if (profile) setSkillProfile(profile);
        if (cProfile) setCareerProfile(cProfile);
        if (history) setLatestSession(history.sessions[0] ?? null);
        if (recommendations) setRecResponse(recommendations);
        if (recHist) setRecHistory(recHist.history);
        if (saved) setSavedCount(saved.saved_careers.length);
        setRoadmap(activeRoadmap);
        if (interviewHist) setLatestInterview(interviewHist.history[0] ?? null);
        if (resumeHist) setLatestResume(resumeHist.history[0] ?? null);

        const targetCareerId =
          activeRoadmap?.career_id ??
          saved?.saved_careers[0]?.career_id ??
          ((profile?.assessments_completed ?? 0) > 0
            ? recommendations?.recommendations[0]?.career_id
            : undefined);
        if (targetCareerId) {
          return fetchSkillGapAnalysis(targetCareerId, controller.signal)
            .then((gapRes) => {
              setGapAnalysis(gapRes);
            })
            .catch(() => undefined);
        }
        return undefined;
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });

    return () => {
      controller.abort();
    };
  }, []);

  if (loading) {
    return <PageSkeleton label="Loading your student career workspace..." />;
  }

  const assessmentsCompleted = Math.max(
    skillProfile?.assessments_completed ?? 0,
    recResponse?.assessments_completed ?? 0,
  );
  const hasAssessmentEvidence = assessmentsCompleted > 0;
  const topCareer = hasAssessmentEvidence ? (recResponse?.recommendations[0] ?? null) : null;

  const todaysTasks =
    roadmap?.weeks
      .flatMap((w) => w.tasks)
      .filter((t) => !t.completed)
      .slice(0, 3) ?? [];

  const isOnboardingConfigured = Boolean(
    careerProfile?.configured || recResponse?.profile_configured,
  );

  const nextActionTitle = !isOnboardingConfigured
    ? 'Complete Career Onboarding'
    : !hasAssessmentEvidence
      ? 'Take Your First Skill Assessment'
      : todaysTasks[0]
        ? `Today: ${todaysTasks[0].title}`
        : gapAnalysis && gapAnalysis.learning_priorities.length > 0
          ? `Priority Skill Gap: ${gapAnalysis.learning_priorities[0]?.skill ?? 'Skill Gap'}`
          : `Explore ${topCareer?.title ?? 'Recommended Careers'}`;

  const nextActionDescription = !isOnboardingConfigured
    ? 'Tell CareerTwin about your academic year, skills, and daily study budget to personalize guidance.'
    : !hasAssessmentEvidence
      ? 'Verify your foundational proficiency in Python, Web Development, or DSA to unlock career rankings.'
      : todaysTasks[0]
        ? `Scheduled Week ${String(todaysTasks[0].week_number)}, Day ${String(todaysTasks[0].day_number)} (${String(todaysTasks[0].estimated_minutes)} min) toward ${roadmap?.career_title ?? 'your goal'}.`
        : gapAnalysis && gapAnalysis.learning_priorities[0]
          ? gapAnalysis.learning_priorities[0].recommended_action
          : 'Review career rankings and generate an adaptive learning roadmap.';

  const nextActionTarget = !isOnboardingConfigured
    ? '/onboarding'
    : !hasAssessmentEvidence
      ? '/assessments'
      : roadmap
        ? '/roadmap'
        : `/careers/${gapAnalysis?.career_id ?? topCareer?.career_id ?? 'ai_engineer'}`;

  const nextActionCta = !isOnboardingConfigured
    ? 'Complete Onboarding'
    : !hasAssessmentEvidence
      ? 'Start Skill Assessment'
      : roadmap
        ? 'Continue Roadmap'
        : 'Inspect Skill Gaps';

  const skillChartData =
    skillProfile?.skills.slice(0, 6).map((item) => ({
      name: item.category_label.split(' ')[0] ?? item.category_label,
      score: Math.round(item.proficiency_score ?? 0),
    })) ?? [];

  const roadmapProgressPct = roadmap ? roadmap.completion_percentage : 0;

  return (
    <div className="ct-page-enter space-y-6">
      <PageHeader
        title={
          session?.user.fullName
            ? `Welcome back, ${session.user.fullName}`
            : 'Student Career Workspace'
        }
        description={
          careerProfile?.configured
            ? `${careerProfile.department} (${careerProfile.academic_year}) • ${String(careerProfile.daily_learning_minutes)} min/day study plan`
            : 'Personalize your skills, verify diagnostic readiness, and track steady weekly growth.'
        }
        badgeText={roadmap ? `Goal: ${roadmap.career_title}` : 'Student Workspace'}
        badgeVariant="royal"
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {recResponse && (
              <AIModeBadge
                mode={recResponse.ai_mode}
                label={recResponse.ai_mode_label}
                fallbackUsed={recResponse.ai_fallback_used}
              />
            )}
            <Link to="/mentor">
              <Button variant="ai" size="sm">
                <Bot className="h-3.5 w-3.5" aria-hidden="true" />
                Ask AI Mentor
              </Button>
            </Link>
            <Link to="/assessments">
              <Button variant="primary" size="sm">
                Launch Assessment
              </Button>
            </Link>
          </div>
        }
      />

      {/* Hero Next Action + Career Goal Banner */}
      <Card className="overflow-hidden border-royal-200/80 bg-gradient-to-br from-white via-royal-50/35 to-ai-50/35">
        <CardContent className="flex flex-col justify-between gap-5 p-5 sm:p-6 lg:flex-row lg:items-center">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="ai">
                <Sparkles className="h-3 w-3" aria-hidden="true" />
                Recommended Next Step
              </Badge>
              {careerProfile?.configured && careerProfile.preferred_roles[0] && (
                <Badge variant="navy">Target Role: {careerProfile.preferred_roles[0]}</Badge>
              )}
            </div>
            <h2 className="text-xl font-bold tracking-tight text-navy-900">{nextActionTitle}</h2>
            <p className="max-w-2xl text-sm leading-relaxed text-slate-600">
              {nextActionDescription}
            </p>
          </div>

          <div className="flex shrink-0 flex-wrap gap-2.5">
            <Link to={nextActionTarget}>
              <Button variant="primary" size="md">
                {nextActionCta}
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </Link>
            <Link to="/analytics">
              <Button variant="outline" size="md">
                <BarChart3 className="h-4 w-4" aria-hidden="true" />
                Student Analytics
              </Button>
            </Link>
          </div>
        </CardContent>
      </Card>

      {/* Core 4 Student Metrics Bento Row */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="hover:border-royal-200 hover:shadow-elevated">
          <CardContent className="p-5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-500">Top Recommended Career</span>
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-royal-50 text-royal-600">
                <Compass className="h-4 w-4" aria-hidden="true" />
              </div>
            </div>
            {topCareer ? (
              <>
                <p className="mt-2.5 text-lg font-bold text-navy-900">{topCareer.title}</p>
                <p className="mt-1 text-xs text-slate-600">
                  {String(topCareer.alignment_score)}% alignment • {String(topCareer.evidence_coverage)}% verified evidence
                </p>
              </>
            ) : (
              <>
                <p className="mt-2.5 text-sm font-semibold leading-snug text-navy-900">
                  Complete your assessment to discover your recommended career
                </p>
                <Link
                  to="/assessments"
                  className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-royal-600 hover:text-royal-700"
                >
                  Start first diagnostic
                  <ArrowRight className="h-3 w-3" aria-hidden="true" />
                </Link>
              </>
            )}
          </CardContent>
        </Card>

        <Card className="hover:border-royal-200 hover:shadow-elevated">
          <CardContent className="p-5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-500">Verified Skill Mastery</span>
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-navy-50 text-navy-900">
                <Award className="h-4 w-4" aria-hidden="true" />
              </div>
            </div>
            <p className="mt-2.5 text-2xl font-bold tabular-nums text-navy-900">
              {hasAssessmentEvidence
                ? `${String(skillProfile?.overall_mastery_score ?? 0)}%`
                : 'Unassessed'}
            </p>
            <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
              <div
                className="h-full rounded-full bg-royal-600 transition-[width] duration-500 ease-out"
                style={{ width: `${String(skillProfile?.overall_mastery_score ?? 0)}%` }}
              />
            </div>
            <p className="mt-1.5 text-xs text-slate-600">
              {latestSession
                ? `${String(skillProfile?.categories_assessed ?? 0)} / 8 domains • Latest: ${latestSession.assessment_title}`
                : '0 / 8 domains verified yet'}
            </p>
          </CardContent>
        </Card>

        <Card className="hover:border-ai-200 hover:shadow-elevated">
          <CardContent className="p-5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-500">Learning Roadmap</span>
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-ai-50 text-ai-600">
                <Map className="h-4 w-4" aria-hidden="true" />
              </div>
            </div>
            <p className="mt-2.5 text-2xl font-bold tabular-nums text-navy-900">
              {roadmap ? `${String(roadmapProgressPct)}%` : 'Not Started'}
            </p>
            <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
              <div
                className="h-full rounded-full bg-ai-600 transition-[width] duration-500 ease-out"
                style={{ width: `${String(roadmapProgressPct)}%` }}
              />
            </div>
            <p className="mt-1.5 text-xs text-slate-600">
              {roadmap
                ? `${String(roadmap.completed_tasks)}/${String(roadmap.total_tasks)} tasks • ${String(roadmap.estimated_remaining_minutes)} min left`
                : 'Select a target career to build a study plan'}
            </p>
          </CardContent>
        </Card>

        <Card className="hover:border-royal-200 hover:shadow-elevated">
          <CardContent className="p-5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-500">Target Prep &amp; Interviews</span>
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
                <Target className="h-4 w-4" aria-hidden="true" />
              </div>
            </div>
            <p className="mt-2.5 text-2xl font-bold tabular-nums text-navy-900">
              {latestInterview?.overall_rubric_score !== null &&
              latestInterview?.overall_rubric_score !== undefined
                ? `${String(latestInterview.overall_rubric_score)}%`
                : gapAnalysis
                  ? `${String(gapAnalysis.career_preparation_progress)}% Ready`
                  : 'Ready to Start'}
            </p>
            <p className="mt-1.5 text-xs text-slate-600">
              {latestInterview
                ? `Latest interview rubric • ${latestResume ? `Resume ${String(latestResume.keyword_coverage_percentage)}%` : 'Try Resume Check'}`
                : gapAnalysis
                  ? `${gapAnalysis.career_title} • ${String(gapAnalysis.counts_by_classification.verified_skill_gap ?? 0)} gap(s) • ${String(savedCount)} saved`
                  : 'Practice mock interviews & analyze resumes'}
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Main Student Workspace Bento Split */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left 7 Columns: Skill Chart + Upcoming Tasks */}
        <div className="space-y-6 lg:col-span-7">
          <Card>
            <CardHeader className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <ClipboardCheck className="h-4 w-4 text-royal-600" aria-hidden="true" />
                  Skill Mastery Overview
                </CardTitle>
                <CardDescription>
                  Demonstrated scores recorded from your completed diagnostic assessments.
                </CardDescription>
              </div>
              <Link to="/analytics">
                <Button variant="ghost" size="sm">
                  Full Analytics
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Button>
              </Link>
            </CardHeader>
            <CardContent>
              {skillChartData.length === 0 ? (
                <EmptyState
                  title="No diagnostic skill evidence recorded yet"
                  description="Complete any adaptive skill assessment to populate your verified mastery breakdown without fabricated placeholders."
                  action={
                    <Link to="/assessments">
                      <Button variant="primary" size="sm">
                        Launch First Assessment
                      </Button>
                    </Link>
                  }
                />
              ) : (
                <div
                  className="h-56 w-full"
                  role="img"
                  aria-label="Bar chart showing your verified skill mastery percentages across completed domains"
                >
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={skillChartData} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                      <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#475569' }} />
                      <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#475569' }} />
                      <Tooltip />
                      <Bar dataKey="score" name="Verified Score (%)" fill="#1D4ED8" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 text-royal-600" aria-hidden="true" />
                  Upcoming Learning Tasks
                </CardTitle>
                <CardDescription>
                  {roadmap
                    ? `${roadmap.career_title} • Version ${String(roadmap.version_number)}`
                    : 'Your personalized study milestones appear here once you generate a roadmap.'}
                </CardDescription>
              </div>
              <Link to="/roadmap">
                <Button variant="outline" size="sm">
                  {roadmap ? 'Open Roadmap' : 'Build Roadmap'}
                </Button>
              </Link>
            </CardHeader>
            <CardContent className="space-y-3">
              {roadmap ? (
                todaysTasks.length === 0 ? (
                  <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-4 text-xs text-emerald-800">
                    All active roadmap tasks completed! Retake a skill assessment or select another
                    career to adapt your plan further.
                  </div>
                ) : (
                  todaysTasks.map((task) => (
                    <div
                      key={task.task_id}
                      className="flex flex-col justify-between gap-2 rounded-xl border border-slate-200/90 bg-slate-50/40 p-3.5 transition-colors hover:bg-slate-50 sm:flex-row sm:items-center"
                    >
                      <div className="min-w-0">
                        <p className="text-sm font-semibold text-navy-900">{task.title}</p>
                        <p className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                          <span>
                            Week {String(task.week_number)} • Day {String(task.day_number)}
                          </span>
                          <span className="inline-flex items-center gap-1">
                            <Clock className="h-3 w-3" aria-hidden="true" />
                            {String(task.estimated_minutes)} min
                          </span>
                          <span>{task.skill}</span>
                        </p>
                      </div>
                      <Badge variant={task.priority === 'high' ? 'error' : 'royal'}>
                        {task.task_type}
                      </Badge>
                    </div>
                  ))
                )
              ) : gapAnalysis && gapAnalysis.learning_priorities.length > 0 ? (
                gapAnalysis.learning_priorities.slice(0, 3).map((item) => (
                  <div key={item.skill} className="rounded-xl border border-slate-200 p-3.5">
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-sm font-semibold text-navy-900">{item.skill}</p>
                      <Badge
                        variant={
                          item.priority === 'high'
                            ? 'error'
                            : item.priority === 'medium'
                              ? 'warning'
                              : 'neutral'
                        }
                      >
                        {item.priority}
                      </Badge>
                    </div>
                    <p className="mt-1 text-xs text-slate-600">{item.recommended_action}</p>
                  </div>
                ))
              ) : (
                <EmptyState
                  title="No upcoming tasks scheduled"
                  description="Pick a career target in Career Explorer and generate an adaptive roadmap sized to your daily study time."
                  action={
                    <Link to="/roadmap">
                      <Button variant="primary" size="sm">
                        Generate Learning Roadmap
                      </Button>
                    </Link>
                  }
                />
              )}
            </CardContent>
          </Card>
        </div>

        {/* Right 5 Columns: AI Mentor Quick Access + Job Prep + Career Snapshots */}
        <div className="space-y-6 lg:col-span-5">
          <Card className="border-ai-200/90 bg-gradient-to-b from-ai-50/45 to-white">
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <CardTitle className="flex items-center gap-2">
                  <Bot className="h-4 w-4 text-ai-600" aria-hidden="true" />
                  AI Career Mentor Quick Access
                </CardTitle>
                {recResponse && (
                  <AIModeBadge mode={recResponse.ai_mode} label={recResponse.ai_mode_label} />
                )}
              </div>
              <CardDescription>
                Ask contextual questions grounded in your verified assessments, roadmaps, and resume
                evidence.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {MENTOR_QUICK_PROMPTS.map((prompt) => (
                <Link
                  key={prompt}
                  to={`/mentor?prompt=${encodeURIComponent(prompt)}`}
                  className="flex items-center justify-between gap-2 rounded-xl border border-ai-200/80 bg-white px-3.5 py-2.5 text-xs font-medium text-navy-900 shadow-subtle transition-all hover:border-ai-400 hover:bg-ai-50/40"
                >
                  <span>{prompt}</span>
                  <ArrowRight className="h-3.5 w-3.5 shrink-0 text-ai-600" aria-hidden="true" />
                </Link>
              ))}
              <Link to="/mentor" className="block pt-1">
                <Button variant="ai" size="sm" className="w-full">
                  Open Full Mentor Workspace
                </Button>
              </Link>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Interview &amp; Resume Preparation</CardTitle>
              <CardDescription>
                Direct access to role-aligned mock interviews and privacy-first resume checks.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <Link
                to="/interview"
                className="flex items-center justify-between rounded-xl border border-slate-200 p-3.5 transition-colors hover:border-ai-200 hover:bg-slate-50"
              >
                <div className="flex items-center gap-3">
                  <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-ai-50 text-ai-600">
                    <MessageSquareCode className="h-4 w-4" aria-hidden="true" />
                  </div>
                  <div>
                    <p className="text-sm font-semibold text-navy-900">AI Mock Interview</p>
                    <p className="text-xs text-slate-500">
                      {latestInterview
                        ? `${latestInterview.career_title} (${latestInterview.mode.toUpperCase()}) • ${String(latestInterview.overall_rubric_score ?? 0)}% rubric`
                        : 'Practice technical & HR questions'}
                    </p>
                  </div>
                </div>
                <ArrowRight className="h-4 w-4 text-slate-400" aria-hidden="true" />
              </Link>

              <Link
                to="/resume"
                className="flex items-center justify-between rounded-xl border border-slate-200 p-3.5 transition-colors hover:border-royal-200 hover:bg-slate-50"
              >
                <div className="flex items-center gap-3">
                  <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-royal-50 text-royal-600">
                    <FileSearch className="h-4 w-4" aria-hidden="true" />
                  </div>
                  <div>
                    <p className="text-sm font-semibold text-navy-900">Resume Analyzer</p>
                    <p className="text-xs text-slate-500">
                      {latestResume
                        ? `${latestResume.career_title} • ${String(latestResume.keyword_coverage_percentage)}% keyword coverage`
                        : 'Upload PDF/TXT without storing PII'}
                    </p>
                  </div>
                </div>
                <ArrowRight className="h-4 w-4 text-slate-400" aria-hidden="true" />
              </Link>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle className="flex items-center gap-2">
                  <History className="h-4 w-4 text-royal-600" aria-hidden="true" />
                  Recent Recommendation Updates
                </CardTitle>
                <Link to="/careers" className="text-xs font-semibold text-royal-600 hover:text-royal-700">
                  Explore 15 Roles
                </Link>
              </div>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {recHistory.length === 0 ? (
                <p className="text-xs text-slate-600">
                  Recommendation updates will appear here automatically after you complete an
                  assessment or update your profile.
                </p>
              ) : (
                recHistory.slice(0, 3).map((snap) => (
                  <div
                    key={snap.snapshot_id}
                    className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2.5"
                  >
                    <div>
                      <p className="text-xs font-semibold text-navy-900">{snap.top_career_title}</p>
                      <p className="text-[11px] text-slate-500">Trigger: {snap.trigger_source}</p>
                    </div>
                    <Badge variant="royal">{snap.top_score}%</Badge>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
