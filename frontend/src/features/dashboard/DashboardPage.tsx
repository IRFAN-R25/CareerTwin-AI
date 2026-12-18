import { useEffect, useState } from 'react';
import {
  ArrowRight,
  Briefcase,
  CheckCircle2,
  ClipboardCheck,
  Compass,
  FileSearch,
  History,
  MessageSquareCode,
  Server,
  Target,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { useAuth } from '@/app/useAuth';
import { useBackendStatus } from '@/app/useBackendStatus';
import { PageHeader } from '@/components/layout/PageHeader';
import { AIModeBadge } from '@/components/ui/AIModeBadge';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { ErrorState, LoadingState, PreviewBanner } from '@/components/ui/StatusStates';
import { fetchAssessmentHistory, fetchSkillProfile } from '@/services/assessmentService';
import {
  fetchRecommendationHistory,
  fetchRecommendations,
  fetchSavedCareers,
} from '@/services/careerService';
import { fetchCurrentRoadmap } from '@/services/roadmapService';
import { fetchInterviewHistory } from '@/services/interviewService';
import { fetchResumeHistory } from '@/services/resumeService';
import { fetchSkillGapAnalysis } from '@/services/skillGapService';
import type {
  AssessmentHistoryEntry,
  InterviewHistoryEntry,
  LearningRoadmapResponse,
  RecommendationHistoryEntry,
  RecommendationListResponse,
  ResumeHistoryEntry,
  SkillGapAnalysisResponse,
  StudentSkillProfileResponse,
} from '@/types/domain';

export function DashboardPage() {
  const { session } = useAuth();
  const { snapshot, refresh } = useBackendStatus();
  const [skillProfile, setSkillProfile] = useState<StudentSkillProfileResponse | null>(null);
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
    Promise.all([
      fetchSkillProfile(controller.signal),
      fetchAssessmentHistory(controller.signal),
      fetchRecommendations(controller.signal),
      fetchRecommendationHistory(controller.signal),
      fetchSavedCareers(controller.signal),
      fetchCurrentRoadmap(controller.signal),
      fetchInterviewHistory(controller.signal),
      fetchResumeHistory(controller.signal),
    ])
      .then(
        ([
          profile,
          history,
          recommendations,
          recHist,
          saved,
          activeRoadmap,
          interviewHist,
          resumeHist,
        ]) => {
          setSkillProfile(profile);
          setLatestSession(history.sessions[0] ?? null);
          setRecResponse(recommendations);
          setRecHistory(recHist.history);
          setSavedCount(saved.saved_careers.length);
          setRoadmap(activeRoadmap);
          setLatestInterview(interviewHist.history[0] ?? null);
          setLatestResume(resumeHist.history[0] ?? null);

          const targetCareerId =
            activeRoadmap?.career_id ??
            saved.saved_careers[0]?.career_id ??
            recommendations.recommendations[0]?.career_id;
          if (targetCareerId) {
            return fetchSkillGapAnalysis(targetCareerId, controller.signal).then((gapRes) => {
              setGapAnalysis(gapRes);
            });
          }
          return undefined;
        },
      )
      .catch(() => {
        // Backend status banner already surfaces connectivity errors cleanly.
      });
    return () => {
      controller.abort();
    };
  }, []);

  const todaysTasks =
    roadmap?.weeks
      .flatMap((w) => w.tasks)
      .filter((t) => !t.completed)
      .slice(0, 3) ?? [];
  const assessmentsCompleted = skillProfile?.assessments_completed ?? 0;
  const topCareer = recResponse?.recommendations[0] ?? null;

  const nextActionTitle = !recResponse?.profile_configured
    ? 'Complete Career Onboarding'
    : assessmentsCompleted === 0
      ? 'Take Your First Assessment'
      : todaysTasks[0]
        ? `Today: ${todaysTasks[0].title}`
        : gapAnalysis && gapAnalysis.learning_priorities.length > 0
          ? `Priority: ${gapAnalysis.learning_priorities[0]?.skill ?? 'Skill Gap'}`
          : `Explore ${topCareer?.title ?? 'Top Career'}`;

  const nextActionTarget = !recResponse?.profile_configured
    ? '/onboarding'
    : assessmentsCompleted === 0
      ? '/assessments'
      : roadmap
        ? '/roadmap'
        : `/careers/${gapAnalysis?.career_id ?? topCareer?.career_id ?? 'ai_engineer'}`;

  return (
    <div className="space-y-6">
      <PageHeader
        title={
          session?.user.fullName
            ? `Welcome back, ${session.user.fullName}`
            : 'Student Dashboard'
        }
        description="Unified overview of your verified skill mastery, career recommendations, skill gaps, learning roadmap, mock interviews, and resume readiness."
        badgeText="Career Intelligence Workspace"
        badgeVariant="ai"
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {recResponse && (
              <AIModeBadge
                mode={recResponse.ai_mode}
                label={recResponse.ai_mode_label}
                fallbackUsed={recResponse.ai_fallback_used}
              />
            )}
            <Link to="/analytics">
              <Button variant="outline" size="sm">
                View Analytics
              </Button>
            </Link>
            <Link to="/mentor">
              <Button variant="ai" size="sm">
                Ask AI Mentor
              </Button>
            </Link>
            <Link to="/roadmap">
              <Button variant="outline" size="sm">
                Open Learning Roadmap
              </Button>
            </Link>
            <Link to="/assessments">
              <Button variant="primary" size="sm">
                Launch Skill Assessment
              </Button>
            </Link>
          </div>
        }
      />

      <PreviewBanner
        title="Authenticated Career Workspace"
        description="Your diagnostic assessments, skill gaps, adaptive roadmaps, mock interviews, resume checks, and AI Career Mentor threads are strictly isolated to your account."
      />

      {/* Live Backend Connectivity Section */}
      <Card>
        <CardHeader className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <Server className="h-4 w-4 text-royal-600" aria-hidden="true" />
              Live Backend Connection Status
            </CardTitle>
            <CardDescription>
              Real-time status from FastAPI <code>/api/v1/health</code> and{' '}
              <code>/api/v1/version</code>.
            </CardDescription>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              void refresh();
            }}
          >
            Re-check API
          </Button>
        </CardHeader>
        <CardContent>
          {snapshot.state === 'checking' && (
            <LoadingState label="Checking FastAPI backend connectivity..." />
          )}
          {snapshot.state === 'disconnected' && (
            <ErrorState
              title="Backend service unreachable"
              message={snapshot.errorMessage ?? 'Unable to connect to the FastAPI backend.'}
              onRetry={() => {
                void refresh();
              }}
            />
          )}
          {snapshot.state === 'connected' && snapshot.health && (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-lg border border-emerald-200 bg-emerald-50/70 p-3.5">
                <p className="text-xs font-medium text-emerald-800">API Service</p>
                <p className="mt-1 text-sm font-semibold text-navy-900">
                  {snapshot.health.service} ({snapshot.health.status})
                </p>
                <p className="mt-0.5 text-xs text-slate-600">
                  Version {snapshot.version?.version ?? '0.4.0'} • Env: {snapshot.health.environment}
                </p>
              </div>
              {snapshot.health.dependencies.map((dep) => (
                <div
                  key={dep.name}
                  className="rounded-lg border border-slate-200 bg-slate-50/60 p-3.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="truncate font-mono text-xs font-semibold text-navy-900">
                      {dep.name}
                    </p>
                    <Badge variant={dep.status === 'connected' ? 'success' : 'neutral'}>
                      {dep.status}
                    </Badge>
                  </div>
                  <p className="mt-1.5 text-xs text-slate-600">{dep.notes}</p>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Top Career + Skill Profile + Target Skill Gap Summary */}
      <div className="grid gap-5 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Career &amp; Skill Intelligence Summary</CardTitle>
            <CardDescription>
              Adaptive loop: Assess → Recommend → Gap Analysis → Learn → Adapt
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-4 sm:grid-cols-3">
            <div className="rounded-lg border border-royal-200 bg-royal-50/30 p-4">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-600">Top Recommended Career</span>
                <Compass className="h-4 w-4 text-royal-600" aria-hidden="true" />
              </div>
              <p className="mt-2 text-base font-bold text-navy-900">
                {topCareer ? topCareer.title : 'Pending Data'}
              </p>
              <p className="mt-1 text-xs text-slate-600">
                {topCareer
                  ? `${String(topCareer.alignment_score)}% alignment • ${String(topCareer.evidence_coverage)}% evidence`
                  : 'Configure profile or take assessments.'}
              </p>
            </div>

            <div className="rounded-lg border border-royal-200 bg-royal-50/30 p-4">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-600">Assessed Skill Profile</span>
                <ClipboardCheck className="h-4 w-4 text-royal-600" aria-hidden="true" />
              </div>
              <p className="mt-2 text-xl font-bold tabular-nums text-navy-900">
                {assessmentsCompleted > 0
                  ? `${String(skillProfile?.overall_mastery_score ?? 0)}% Mastery`
                  : '0 Completed'}
              </p>
              <p className="mt-1 text-xs text-slate-600">
                {latestSession
                  ? `${String(skillProfile?.categories_assessed ?? 0)} / 8 categories • Latest: ${latestSession.assessment_title}`
                  : 'Take a diagnostic to verify skills.'}
              </p>
            </div>

            <div className="rounded-lg border border-ai-200 bg-ai-50/30 p-4">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-600">Target Preparation</span>
                <Target className="h-4 w-4 text-ai-600" aria-hidden="true" />
              </div>
              <p className="mt-2 text-xl font-bold tabular-nums text-navy-900">
                {gapAnalysis ? `${String(gapAnalysis.career_preparation_progress)}% Ready` : '0% Ready'}
              </p>
              <p className="mt-1 text-xs text-slate-600">
                {gapAnalysis
                  ? `${gapAnalysis.career_title} • ${String(gapAnalysis.counts_by_classification.verified_skill_gap ?? 0)} verified gap(s) • ${String(savedCount)} saved`
                  : 'Open a career blueprint to inspect gaps.'}
              </p>
            </div>
          </CardContent>
        </Card>

        <Card className="border-royal-200 bg-royal-50/40">
          <CardHeader>
            <Badge variant="ai" className="w-fit">
              Recommended Next Action
            </Badge>
            <CardTitle className="mt-2">{nextActionTitle}</CardTitle>
            <CardDescription>
              {gapAnalysis && gapAnalysis.learning_priorities[0]
                ? gapAnalysis.learning_priorities[0].recommended_action
                : 'Complete onboarding and assessments to prioritize your target skill gaps.'}
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-2">
            <Link to={nextActionTarget}>
              <Button variant="primary" className="w-full justify-between">
                {!recResponse?.profile_configured
                  ? 'Complete Onboarding'
                  : assessmentsCompleted === 0
                    ? 'Start Assessment'
                    : 'Inspect Skill Gap Analysis'}
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </Link>
            <Link to="/careers">
              <Button variant="outline" className="w-full justify-between">
                Open Career Explorer
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </Link>
          </CardContent>
        </Card>
      </div>

      {/* Live Recommendations Updates + Upcoming Tasks + Placement Prep */}
      <div className="grid gap-5 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle className="flex items-center gap-2">
                <History className="h-4 w-4 text-ai-600" aria-hidden="true" />
                Latest Recommendation Updates
              </CardTitle>
              <Badge variant="ai">Live</Badge>
            </div>
            <CardDescription>
              Recalculated automatically on profile or assessment updates.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {recHistory.length === 0 ? (
              <p className="text-xs text-slate-600">
                No recommendation snapshots recorded yet.
              </p>
            ) : (
              recHistory.slice(0, 3).map((snap) => (
                <div key={snap.snapshot_id} className="rounded-lg border border-slate-200 p-3">
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-sm font-semibold text-navy-900">{snap.top_career_title}</p>
                    <Badge variant="royal">{snap.top_score}%</Badge>
                  </div>
                  <p className="mt-1 text-xs text-slate-500">Trigger: {snap.trigger_source}</p>
                </div>
              ))
            )}
            <Link
              to="/careers"
              className="inline-flex items-center gap-1 text-xs font-semibold text-royal-600 hover:text-royal-700"
            >
              View All 15 Ranked Careers
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-royal-600" aria-hidden="true" />
                Roadmap Progress &amp; Today&apos;s Tasks
              </CardTitle>
              <Badge variant={roadmap ? 'success' : 'ai'}>
                {roadmap ? `${String(roadmap.completion_percentage)}% Done` : 'Ready'}
              </Badge>
            </div>
            <CardDescription>
              {roadmap
                ? `${roadmap.career_title} • ${String(roadmap.completed_tasks)}/${String(roadmap.total_tasks)} tasks • ${String(roadmap.estimated_remaining_minutes)} min left`
                : gapAnalysis
                  ? `Ready to generate roadmap for ${gapAnalysis.career_title}`
                  : 'Select a target career to generate your adaptive roadmap'}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {roadmap ? (
              todaysTasks.length === 0 ? (
                <div className="rounded-lg border border-emerald-200 bg-emerald-50/50 p-3 text-xs text-emerald-800">
                  All active roadmap tasks completed! Retake an assessment or switch careers to adapt further.
                </div>
              ) : (
                todaysTasks.map((task) => (
                  <div key={task.task_id} className="rounded-lg border border-slate-200 p-3">
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-sm font-medium text-navy-900">{task.title}</p>
                      <Badge variant={task.priority === 'high' ? 'error' : 'royal'}>
                        {task.task_type}
                      </Badge>
                    </div>
                    <p className="mt-1 text-xs text-slate-500">
                      Week {String(task.week_number)} • Day {String(task.day_number)} •{' '}
                      {String(task.estimated_minutes)} min • {task.skill}
                    </p>
                  </div>
                ))
              )
            ) : gapAnalysis && gapAnalysis.learning_priorities.length > 0 ? (
              gapAnalysis.learning_priorities.slice(0, 3).map((item) => (
                <div key={item.skill} className="rounded-lg border border-slate-200 p-3">
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-sm font-medium text-navy-900">{item.skill}</p>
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
                  <p className="mt-1 text-xs text-slate-500">{item.recommended_action}</p>
                </div>
              ))
            ) : (
              <p className="text-xs text-slate-600">
                Open the Learning Roadmap page to generate your first career-aligned study plan.
              </p>
            )}
            <Link
              to="/roadmap"
              className="inline-flex items-center gap-1 text-xs font-semibold text-royal-600 hover:text-royal-700"
            >
              {roadmap ? 'Continue Learning Roadmap' : 'Generate Adaptive Roadmap'}
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle>Placement Preparation</CardTitle>
              <Badge variant="ai">Job Prep Active</Badge>
            </div>
            <CardDescription>Live mock interview practice and privacy-safe resume keyword analysis.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <Link
              to="/interview"
              className="flex items-center justify-between rounded-lg border border-slate-200 p-3.5 transition-colors hover:bg-slate-50"
            >
              <div className="flex items-center gap-3">
                <MessageSquareCode className="h-5 w-5 text-ai-600" aria-hidden="true" />
                <div>
                  <p className="text-sm font-semibold text-navy-900">AI Mock Interview</p>
                  <p className="text-xs text-slate-500">
                    {latestInterview
                      ? `${latestInterview.career_title} (${latestInterview.mode.toUpperCase()}) • ${String(latestInterview.overall_rubric_score ?? 0)}% rubric`
                      : 'Technical & HR practice sessions'}
                  </p>
                </div>
              </div>
              <ArrowRight className="h-4 w-4 text-slate-400" aria-hidden="true" />
            </Link>

            <Link
              to="/resume"
              className="flex items-center justify-between rounded-lg border border-slate-200 p-3.5 transition-colors hover:bg-slate-50"
            >
              <div className="flex items-center gap-3">
                <FileSearch className="h-5 w-5 text-royal-600" aria-hidden="true" />
                <div>
                  <p className="text-sm font-semibold text-navy-900">Resume Analyzer</p>
                  <p className="text-xs text-slate-500">
                    {latestResume
                      ? `${latestResume.career_title} • ${String(latestResume.keyword_coverage_percentage)}% keyword coverage`
                      : 'PDF/TXT upload & JD keyword match'}
                  </p>
                </div>
              </div>
              <ArrowRight className="h-4 w-4 text-slate-400" aria-hidden="true" />
            </Link>

            <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50/50 px-3 py-2 text-xs text-emerald-900">
              <Briefcase className="h-4 w-4 shrink-0 text-emerald-700" aria-hidden="true" />
              <span>Assess → Recommend → Gap Analysis → Learn → Prepare complete.</span>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
