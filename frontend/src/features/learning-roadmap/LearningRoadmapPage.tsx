import { useEffect, useMemo, useState } from 'react';
import {
  ArrowRight,
  BookOpen,
  CalendarClock,
  CheckCircle2,
  Circle,
  Compass,
  History,
  RefreshCw,
  Sparkles,
  Target,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { PageHeader } from '@/components/layout/PageHeader';
import { AIModeBadge } from '@/components/ui/AIModeBadge';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { ErrorState, LoadingState } from '@/components/ui/StatusStates';
import { fetchCareerCatalog, fetchRecommendations } from '@/services/careerService';
import {
  fetchCurrentRoadmap,
  generateRoadmap,
  toggleRoadmapTask,
} from '@/services/roadmapService';
import { fetchSkillGapAnalysis } from '@/services/skillGapService';
import type {
  CareerSummaryView,
  LearningRoadmapResponse,
  RoadmapTaskItem,
  SkillGapAnalysisResponse,
} from '@/types/domain';

function priorityVariant(priority: RoadmapTaskItem['priority']): 'error' | 'warning' | 'neutral' {
  if (priority === 'high') return 'error';
  if (priority === 'medium') return 'warning';
  return 'neutral';
}

function taskTypeVariant(
  taskType: RoadmapTaskItem['task_type'],
): 'ai' | 'royal' | 'success' | 'neutral' {
  if (taskType === 'Assessment') return 'ai';
  if (taskType === 'Project') return 'success';
  if (taskType === 'Practice') return 'royal';
  return 'neutral';
}

export function LearningRoadmapPage() {
  const [careers, setCareers] = useState<CareerSummaryView[]>([]);
  const [selectedCareerId, setSelectedCareerId] = useState<string>('');
  const [roadmap, setRoadmap] = useState<LearningRoadmapResponse | null>(null);
  const [gapAnalysis, setGapAnalysis] = useState<SkillGapAnalysisResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [togglingTaskId, setTogglingTaskId] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setErrorMsg(null);

    Promise.all([
      fetchCareerCatalog(undefined, controller.signal),
      fetchRecommendations(controller.signal),
      fetchCurrentRoadmap(controller.signal),
    ])
      .then(async ([catalog, recs, activeRoadmap]) => {
        setCareers(catalog.careers);
        setRoadmap(activeRoadmap);

        const defaultCareer =
          activeRoadmap?.career_id ??
          recs.recommendations[0]?.career_id ??
          catalog.careers[0]?.id ??
          '';
        setSelectedCareerId(defaultCareer);

        if (defaultCareer) {
          const gap = await fetchSkillGapAnalysis(defaultCareer, controller.signal);
          setGapAnalysis(gap);
        }
      })
      .catch((err: unknown) => {
        if (err instanceof Error && err.name === 'AbortError') return;
        setErrorMsg(err instanceof Error ? err.message : 'Failed to load roadmap workspace.');
      })
      .finally(() => {
        setLoading(false);
      });

    return () => {
      controller.abort();
    };
  }, []);

  const handleGenerate = async () => {
    if (!selectedCareerId) return;
    setSubmitting(true);
    setErrorMsg(null);
    try {
      const [generated, gap] = await Promise.all([
        generateRoadmap(selectedCareerId),
        fetchSkillGapAnalysis(selectedCareerId),
      ]);
      setRoadmap(generated);
      setGapAnalysis(gap);
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Unable to generate adaptive roadmap.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleToggleTask = async (task: RoadmapTaskItem) => {
    if (!roadmap) return;
    setTogglingTaskId(task.task_id);
    setErrorMsg(null);
    try {
      const updated = await toggleRoadmapTask(
        task.task_id,
        !task.completed,
        roadmap.career_id,
      );
      setRoadmap(updated);
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to update task progress.');
    } finally {
      setTogglingTaskId(null);
    }
  };

  const chartData = useMemo(() => {
    if (!gapAnalysis) return [];
    return gapAnalysis.skills.slice(0, 8).map((item) => ({
      skill: item.skill,
      current: item.current_proficiency ?? 0,
      target: item.target_proficiency,
    }));
  }, [gapAnalysis]);

  if (loading) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Adaptive Learning Roadmap"
          description="Loading your target career milestones, skill gaps, and progress..."
          badgeText="Adaptive Roadmap"
          badgeVariant="ai"
        />
        <LoadingState label="Synchronizing adaptive learning roadmap..." />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Adaptive Learning Roadmap"
        description="Personalized weekly milestones generated from your live skill gaps, prerequisites, and daily study time."
        badgeText={roadmap ? `Version ${String(roadmap.version_number)}` : 'Adaptive Roadmap'}
        badgeVariant="ai"
        actions={
          <div className="flex flex-wrap gap-2">
            <Link to="/assessments">
              <Button variant="outline" size="sm">
                Take / Retake Assessment
              </Button>
            </Link>
            <Button
              variant="primary"
              size="sm"
              disabled={!selectedCareerId || submitting}
              onClick={() => {
                void handleGenerate();
              }}
            >
              <RefreshCw
                className={`mr-1.5 h-3.5 w-3.5 ${submitting ? 'animate-spin' : ''}`}
                aria-hidden="true"
              />
              {roadmap && roadmap.career_id === selectedCareerId
                ? 'Sync & Adapt Roadmap'
                : 'Generate Adaptive Roadmap'}
            </Button>
          </div>
        }
      />

      {errorMsg && (
        <ErrorState
          title="Roadmap action failed"
          message={errorMsg}
          onRetry={() => {
            void handleGenerate();
          }}
        />
      )}

      {/* Career Selection & Generation Controls */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Compass className="h-4 w-4 text-royal-600" aria-hidden="true" />
            Target Career &amp; Adaptation Engine
          </CardTitle>
          <CardDescription>
            Select any supported career path to generate or adapt weekly milestones using your verified assessments and daily learning budget.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <div className="flex-1 space-y-1.5">
            <label htmlFor="roadmap-career-select" className="text-xs font-semibold text-navy-900">
              Target Career Path
            </label>
            <select
              id="roadmap-career-select"
              value={selectedCareerId}
              onChange={(e) => {
                const nextCareer = e.target.value;
                setSelectedCareerId(nextCareer);
                if (nextCareer) {
                  void fetchSkillGapAnalysis(nextCareer)
                    .then((gap) => {
                      setGapAnalysis(gap);
                    })
                    .catch(() => {
                      // Handled if user triggers generate
                    });
                }
              }}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-navy-900 focus:border-royal-600 focus:outline-none focus:ring-2 focus:ring-royal-100"
            >
              {careers.map((career) => (
                <option key={career.id} value={career.id}>
                  {career.title} ({career.domain})
                </option>
              ))}
            </select>
          </div>
          <Button
            variant="primary"
            disabled={!selectedCareerId || submitting}
            onClick={() => {
              void handleGenerate();
            }}
          >
            {submitting
              ? 'Generating...'
              : roadmap && roadmap.career_id === selectedCareerId
                ? 'Refresh & Adapt Plan'
                : 'Generate Roadmap'}
          </Button>
          {selectedCareerId && (
            <Link to={`/careers/${selectedCareerId}`}>
              <Button variant="outline">Inspect Skill Gaps</Button>
            </Link>
          )}
        </CardContent>
      </Card>

      {!roadmap ? (
        <Card className="border-dashed border-royal-300 bg-royal-50/20">
          <CardHeader>
            <CardTitle>Ready to Build Your Adaptive Roadmap</CardTitle>
            <CardDescription>
              Select a target career above and click <strong>Generate Roadmap</strong>. Your completed tasks are preserved automatically even when assessments adapt future weeks.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-3">
            <Button
              variant="primary"
              disabled={!selectedCareerId || submitting}
              onClick={() => {
                void handleGenerate();
              }}
            >
              Generate First Adaptive Roadmap
            </Button>
            <Link to="/onboarding">
              <Button variant="outline">Update Daily Study Time</Button>
            </Link>
          </CardContent>
        </Card>
      ) : (
        <>
          {/* Progress KPI Strip */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Active Career Target</CardDescription>
                <CardTitle className="text-lg">{roadmap.career_title}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-slate-600">{roadmap.domain}</CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Completion Progress</CardDescription>
                <CardTitle className="text-2xl tabular-nums">
                  {String(roadmap.completion_percentage)}%
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200">
                  <div
                    className="h-full rounded-full bg-royal-600 transition-all"
                    style={{ width: `${String(roadmap.completion_percentage)}%` }}
                  />
                </div>
                <p className="mt-1.5 text-xs text-slate-600">
                  {String(roadmap.completed_tasks)} of {String(roadmap.total_tasks)} tasks completed
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Remaining Effort</CardDescription>
                <CardTitle className="flex items-center gap-1.5 text-2xl tabular-nums">
                  <CalendarClock className="h-5 w-5 text-royal-600" aria-hidden="true" />
                  {String(roadmap.estimated_remaining_minutes)} min
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-slate-600">
                Total plan: {String(roadmap.estimated_total_minutes)} min • Budget:{' '}
                {String(roadmap.daily_learning_minutes)} min/day
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Active Roadmap Engine</CardDescription>
                <CardTitle className="text-sm leading-snug">{roadmap.ai_provider_label}</CardTitle>
              </CardHeader>
              <CardContent>
                <AIModeBadge
                  mode={roadmap.ai_mode}
                  label={roadmap.ai_mode_label}
                  fallbackUsed={roadmap.ai_fallback_used}
                />
              </CardContent>
            </Card>
          </div>

          {/* Why the Roadmap Looks Like This / Adaptation Summary */}
          <Card className="border-ai-200 bg-ai-50/30">
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <CardTitle className="flex items-center gap-2 text-base">
                  <Sparkles className="h-4 w-4 text-ai-600" aria-hidden="true" />
                  Adaptation Rationale (Version {String(roadmap.version_number)})
                </CardTitle>
                <Badge variant="ai">{roadmap.career_title}</Badge>
              </div>
              <CardDescription className="text-navy-900">{roadmap.adaptation_summary}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2">
              {roadmap.ai_personalized_summary && (
                <p className="rounded-lg border border-ai-200 bg-white px-3 py-2 text-sm text-navy-900">
                  {roadmap.ai_personalized_summary}
                </p>
              )}
              <ul className="list-disc space-y-1 pl-5 text-xs text-slate-700">
                {roadmap.adaptation_reasons.map((reason) => (
                  <li key={reason}>{reason}</li>
                ))}
              </ul>
              <p className="text-xs text-slate-500">{roadmap.disclaimer}</p>
            </CardContent>
          </Card>

          {/* Weekly & Daily Task Plans */}
          <div className="space-y-4">
            {roadmap.weeks.map((week) => {
              const weekDone = week.tasks.filter((t) => t.completed).length;
              return (
                <Card key={week.week_number}>
                  <CardHeader>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <Badge variant="royal">{week.week_label}</Badge>
                        <CardTitle className="mt-1.5">{week.focus_theme}</CardTitle>
                      </div>
                      <div className="text-right text-xs text-slate-600">
                        <p className="font-semibold text-navy-900">
                          {String(weekDone)}/{String(week.tasks.length)} done
                        </p>
                        <p>{String(week.total_minutes)} min total</p>
                      </div>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    {week.tasks.map((task) => (
                      <div
                        key={task.task_id}
                        className={`rounded-lg border p-4 transition-colors ${
                          task.completed
                            ? 'border-emerald-200 bg-emerald-50/40'
                            : 'border-slate-200 bg-white'
                        }`}
                      >
                        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                          <div className="flex items-start gap-3">
                            <button
                              type="button"
                              aria-label={
                                task.completed
                                  ? `Mark ${task.title} incomplete`
                                  : `Mark ${task.title} complete`
                              }
                              disabled={togglingTaskId === task.task_id}
                              onClick={() => {
                                void handleToggleTask(task);
                              }}
                              className="mt-0.5 shrink-0 text-royal-600 hover:text-royal-800 disabled:opacity-50"
                            >
                              {task.completed ? (
                                <CheckCircle2
                                  className="h-5 w-5 text-emerald-600"
                                  aria-hidden="true"
                                />
                              ) : (
                                <Circle className="h-5 w-5 text-slate-400" aria-hidden="true" />
                              )}
                            </button>
                            <div className="space-y-1.5">
                              <div className="flex flex-wrap items-center gap-2">
                                <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                                  Day {String(task.day_number)}
                                </span>
                                <Badge variant={taskTypeVariant(task.task_type)}>
                                  {task.task_type}
                                </Badge>
                                <Badge variant={priorityVariant(task.priority)}>
                                  {task.priority} priority
                                </Badge>
                                <span className="text-xs text-slate-500">
                                  {String(task.estimated_minutes)} min
                                </span>
                                {task.preserved_from_previous && (
                                  <Badge variant="success">Preserved Completed</Badge>
                                )}
                              </div>
                              <h3
                                className={`text-sm font-semibold ${
                                  task.completed
                                    ? 'text-slate-600 line-through'
                                    : 'text-navy-900'
                                }`}
                              >
                                {task.title}
                              </h3>
                              <p className="text-xs text-slate-600">
                                <strong>Skill:</strong> {task.skill}
                                {task.adaptation_note ? ` — ${task.adaptation_note}` : ''}
                              </p>
                            </div>
                          </div>

                          {task.reassessment_category && (
                            <Link to="/assessments" className="shrink-0">
                              <Button variant="outline" size="sm">
                                Reassess Skill
                                <ArrowRight className="ml-1 h-3.5 w-3.5" aria-hidden="true" />
                              </Button>
                            </Link>
                          )}
                        </div>

                        <div className="mt-3 grid gap-3 border-t border-slate-100 pt-3 text-xs sm:grid-cols-2">
                          <div>
                            <p className="font-semibold text-navy-900">Practical Exercise</p>
                            <p className="mt-1 text-slate-600">{task.practical_exercise}</p>
                            {task.learning_objectives.length > 0 && (
                              <ul className="mt-2 list-disc space-y-0.5 pl-4 text-slate-600">
                                {task.learning_objectives.map((obj) => (
                                  <li key={obj}>{obj}</li>
                                ))}
                              </ul>
                            )}
                          </div>
                          <div>
                            <p className="flex items-center gap-1 font-semibold text-navy-900">
                              <BookOpen className="h-3.5 w-3.5 text-royal-600" aria-hidden="true" />
                              Curated Study References
                            </p>
                            <ul className="mt-1 list-disc space-y-0.5 pl-4 text-slate-600">
                              {task.resource_guidance.map((res) => (
                                <li key={res}>{res}</li>
                              ))}
                            </ul>
                          </div>
                        </div>
                      </div>
                    ))}
                  </CardContent>
                </Card>
              );
            })}
          </div>
        </>
      )}

      {/* Live Skill Gap Chart & Roadmap Adaptation History */}
      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Target className="h-4 w-4 text-royal-600" aria-hidden="true" />
              Live Skill Gap Profile ({gapAnalysis?.career_title ?? 'Target Career'})
            </CardTitle>
            <CardDescription>
              Demonstrated proficiency vs required role benchmark (0% shown for unassessed skills until assessed).
            </CardDescription>
          </CardHeader>
          <CardContent className="h-80">
            {chartData.length === 0 ? (
              <p className="text-xs text-slate-600">
                Select a target career to inspect live competency benchmarks.
              </p>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 8, right: 16, left: 4, bottom: 48 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis
                    dataKey="skill"
                    height={56}
                    tick={{ fontSize: 11, fill: '#475569' }}
                    tickFormatter={(val: string) =>
                      val.length > 14 ? `${val.slice(0, 13)}…` : val
                    }
                    interval={0}
                    angle={-18}
                    textAnchor="end"
                  />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#475569' }} />
                  <Tooltip />
                  <Legend
                    verticalAlign="top"
                    align="right"
                    wrapperStyle={{ fontSize: 12, paddingBottom: 8 }}
                  />
                  <Bar
                    dataKey="current"
                    name="Current Assessed (%)"
                    fill="#2563eb"
                    radius={[4, 4, 0, 0]}
                  />
                  <Bar
                    dataKey="target"
                    name="Target Benchmark (%)"
                    fill="#7c3aed"
                    radius={[4, 4, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <History className="h-4 w-4 text-ai-600" aria-hidden="true" />
              Roadmap Adaptation History
            </CardTitle>
            <CardDescription>
              Audit trail showing how assessments, career switches, and profile changes updated your plan.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {roadmap && roadmap.history.length >= 2 && roadmap.history[0] && roadmap.history[1] && (
              <div className="rounded-lg border border-royal-200 bg-royal-50/60 p-3 text-xs text-navy-900">
                <p className="font-semibold">
                  Latest Version Comparison (v{String(roadmap.history[0].version_number)} vs v
                  {String(roadmap.history[1].version_number)})
                </p>
                <p className="mt-1 text-slate-700">
                  <strong>Latest ({roadmap.history[0].trigger_source}):</strong>{' '}
                  {roadmap.history[0].change_summary}
                </p>
                <p className="mt-0.5 text-slate-500">
                  <strong>Prior ({roadmap.history[1].trigger_source}):</strong>{' '}
                  {roadmap.history[1].change_summary}
                </p>
              </div>
            )}
            {!roadmap || roadmap.history.length === 0 ? (
              <p className="text-xs text-slate-600">
                No roadmap versions recorded yet. Generate a roadmap to start tracking adaptations.
              </p>
            ) : (
              roadmap.history.map((entry) => (
                <div
                  key={`${String(entry.version_number)}-${entry.created_at}`}
                  className="rounded-lg border border-slate-200 p-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-navy-900">
                      v{String(entry.version_number)} • {entry.career_title}
                    </span>
                    <Badge variant="ai">{entry.trigger_source}</Badge>
                  </div>
                  <p className="mt-1 text-xs text-slate-700">{entry.change_summary}</p>
                  {entry.reasons.length > 0 && (
                    <ul className="mt-1.5 list-disc space-y-0.5 pl-4 text-xs text-slate-500">
                      {entry.reasons.slice(0, 2).map((reason) => (
                        <li key={reason}>{reason}</li>
                      ))}
                    </ul>
                  )}
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
