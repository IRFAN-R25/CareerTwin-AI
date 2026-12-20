import { useEffect, useState } from 'react';
import {
  Activity,
  Award,
  BarChart3,
  CheckCircle2,
  Circle,
  Clock,
  Compass,
  FileSearch,
  MessageSquareCode,
  TrendingUp,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { PageHeader } from '@/components/layout/PageHeader';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { EmptyState, ErrorState, PageSkeleton, PhaseNotice } from '@/components/ui/StatusStates';
import { fetchAnalyticsOverview } from '@/services/analyticsService';
import type { StudentAnalyticsOverviewResponse } from '@/types/domain';

export function StudentAnalyticsPage() {
  const [data, setData] = useState<StudentAnalyticsOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setErrorMsg(null);
    fetchAnalyticsOverview(controller.signal)
      .then((res) => {
        setData(res);
      })
      .catch((err: unknown) => {
        if (err instanceof Error && err.name === 'AbortError') return;
        setErrorMsg(err instanceof Error ? err.message : 'Unable to load Student Analytics.');
      })
      .finally(() => {
        setLoading(false);
      });

    return () => {
      controller.abort();
    };
  }, []);

  if (loading) {
    return <PageSkeleton label="Loading student analytics..." />;
  }

  if (errorMsg || !data) {
    return (
      <div className="space-y-4">
        <PageHeader
          title="Student Analytics"
          description="Evidence-backed visualization of your assessments, skill gaps, career alignments, roadmap effort, and interview/resume history."
          badgeText="Account Analytics"
          badgeVariant="royal"
        />
        <ErrorState
          title="Analytics Unavailable"
          message={errorMsg ?? 'Could not aggregate analytics overview.'}
        />
      </div>
    );
  }

  const shortDomainLabel: Record<string, string> = {
    python_programming: 'Python',
    web_development: 'Web Dev',
    data_structures_algorithms: 'DSA',
    database_management: 'Databases',
    ai_machine_learning: 'AI / ML',
    logical_reasoning: 'Logic',
    quantitative_aptitude: 'Quant',
    communication_skills: 'Comm',
  };

  const assessedChartData = data.skill_mastery_series.map((s) => ({
    label: shortDomainLabel[s.category] ?? s.category_label.split(' ')[0] ?? s.category_label,
    fullLabel: s.category_label,
    score: s.is_assessed ? (s.proficiency_score ?? 0) : null,
    status: s.is_assessed ? 'Verified' : 'Unassessed (no evidence)',
  }));

  const gapDistData = Object.entries(data.skill_gap_distribution).map(([key, count]) => ({
    category: key.replace(/_/g, ' '),
    count,
  }));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Student Analytics"
        description="Real-time, account-scoped analytics aggregated exclusively from your persisted assessments, roadmaps, interviews, and resume checks."
        badgeText={data.target_career_title ? `Target: ${data.target_career_title}` : 'Evidence Overview'}
        badgeVariant="royal"
        actions={
          <div className="flex flex-wrap gap-2">
            <Link to="/assessments">
              <Button variant="outline" size="sm">
                Take Assessment
              </Button>
            </Link>
            <Link to="/mentor">
              <Button variant="ai" size="sm">
                Discuss in AI Mentor
              </Button>
            </Link>
          </div>
        }
      />

      <PhaseNotice message={data.disclaimer} />

      {/* Summary KPI Grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Verified Skill Mastery (Recency-Weighted)</CardDescription>
            <CardTitle className="flex items-center gap-2 text-2xl tabular-nums">
              <Award className="h-5 w-5 text-royal-600" aria-hidden="true" />
              {data.overall_mastery_score !== null ? `${String(data.overall_mastery_score)}%` : '—'}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-600">
            {String(data.assessments_completed)} diagnostic assessment(s) completed (decay 0.25)
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Roadmap Completion</CardDescription>
            <CardTitle className="flex items-center gap-2 text-2xl tabular-nums">
              <Activity className="h-5 w-5 text-ai-600" aria-hidden="true" />
              {String(data.roadmap_completion_percentage)}%
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-600">
            {String(data.roadmap_completed_tasks)} of {String(data.roadmap_total_tasks)} tasks finished
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Estimated Completed Learning Effort</CardDescription>
            <CardTitle className="flex items-center gap-2 text-2xl tabular-nums">
              <Clock className="h-5 w-5 text-emerald-600" aria-hidden="true" />
              {String(data.estimated_completed_minutes)} min
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-600">
            Remaining: {String(data.estimated_remaining_minutes)} min ({String(data.daily_learning_minutes)} min/day)
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Job Prep Checkpoints</CardDescription>
            <CardTitle className="flex items-center gap-2 text-2xl tabular-nums">
              <TrendingUp className="h-5 w-5 text-navy-800" aria-hidden="true" />
              {String(data.interview_performance_series.length + data.resume_history_series.length)}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-600">
            {String(data.interview_performance_series.length)} interviews •{' '}
            {String(data.resume_history_series.length)} resume checks
          </CardContent>
        </Card>
      </div>

      {/* Primary Charts: Skill Mastery & Career Alignment Comparison */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <BarChart3 className="h-4 w-4 text-royal-600" aria-hidden="true" />
              Domain Skill Mastery Overview
            </CardTitle>
            <CardDescription>
              Recency-weighted mastery across the 8 curated domains (latest attempt weighted highest). Unassessed categories are omitted rather than scored as 0%.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div
              className="h-64 w-full"
              role="img"
              aria-label="Bar chart displaying verified skill mastery across 8 assessment categories"
            >
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={assessedChartData} margin={{ top: 8, right: 12, left: -16, bottom: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="label" interval={0} tick={{ fontSize: 10, fill: '#475569' }} angle={-18} textAnchor="end" />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#475569' }} />
                  <Tooltip
                    formatter={(value: number | string) => [`${String(value)}%`, 'Verified Mastery (Recency-Weighted)']}
                    labelFormatter={(_lbl, payload) => {
                      const entry = payload[0]?.payload as { fullLabel?: string; status?: string } | undefined;
                      return entry ? `${entry.fullLabel ?? ''} — ${entry.status ?? ''}` : '';
                    }}
                  />
                  <Bar dataKey="score" name="Verified Mastery (%)" fill="#1D4ED8" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Compass className="h-4 w-4 text-ai-600" aria-hidden="true" />
              Top Career Alignment vs Evidence Coverage
            </CardTitle>
            <CardDescription>
              Compares your deterministic alignment score with actual assessment evidence coverage for top ranked paths.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {data.career_alignment_comparison.length === 0 ? (
              <EmptyState
                title="No Career Comparison Yet"
                description="Visit Career Explorer or complete Onboarding to generate ranked career alignments."
                action={
                  <Link to="/careers">
                    <Button variant="outline" size="sm">
                      Open Career Explorer
                    </Button>
                  </Link>
                }
              />
            ) : (
              <div
                className="h-64 w-full"
                role="img"
                aria-label="Bar chart comparing alignment score and evidence coverage across top careers"
              >
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={data.career_alignment_comparison}
                    margin={{ top: 8, right: 12, left: -16, bottom: 32 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis
                      dataKey="title"
                      interval={0}
                      angle={-18}
                      textAnchor="end"
                      height={54}
                      tick={{ fontSize: 10, fill: '#475569' }}
                      tickFormatter={(t: string) => (t.length > 16 ? `${t.slice(0, 15)}…` : t)}
                    />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#475569' }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: '12px' }} />
                    <Bar dataKey="alignment_score" name="Alignment (%)" fill="#0B1933" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="evidence_coverage" name="Evidence (%)" fill="#7C3AED" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Assessment History Trend & Skill Gap Distribution */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Assessment Performance History</CardTitle>
            <CardDescription>
              Chronological adaptive assessment scores and raw accuracy without fabricated points.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {data.assessment_history_series.length === 0 ? (
              <EmptyState
                title="No Assessment History"
                description="Complete your first adaptive assessment to chart verified score progression."
                action={
                  <Link to="/assessments">
                    <Button variant="primary" size="sm">
                      Start Assessment
                    </Button>
                  </Link>
                }
              />
            ) : (
              <div
                className="h-60 w-full"
                role="img"
                aria-label="Line chart of chronological adaptive assessment scores"
              >
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart
                    data={data.assessment_history_series}
                    margin={{ top: 8, right: 12, left: -16, bottom: 0 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="date_label" tick={{ fontSize: 10, fill: '#475569' }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#475569' }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: '12px' }} />
                    <Line
                      type="monotone"
                      dataKey="overall_score"
                      name="Weighted Score (%)"
                      stroke="#1D4ED8"
                      strokeWidth={2}
                      dot={{ r: 4 }}
                    />
                    <Line
                      type="monotone"
                      dataKey="raw_accuracy"
                      name="Raw Accuracy (%)"
                      stroke="#10B981"
                      strokeWidth={2}
                      dot={{ r: 3 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Skill Gap &amp; Evidence Distribution</CardTitle>
            <CardDescription>
              Breaks down skills into verified strengths, gaps, self-reported only, and unassessed areas.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {gapDistData.length === 0 ? (
              <EmptyState
                title="No Skill Gap Snapshot"
                description="Inspect any career blueprint to compute verified skill gap counts."
              />
            ) : (
              <div
                className="h-48 w-full"
                role="img"
                aria-label="Bar chart showing counts of skill gap classifications"
              >
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={gapDistData} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="category" tick={{ fontSize: 10, fill: '#475569' }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#475569' }} />
                    <Tooltip />
                    <Bar dataKey="count" name="Skills" fill="#6D28D9" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}

            <div className="space-y-2 border-t border-slate-100 pt-3 text-xs">
              <div>
                <span className="font-semibold text-emerald-800">Demonstrated Categories: </span>
                <span className="text-slate-600">
                  {data.demonstrated_skills.length > 0 ? data.demonstrated_skills.join(', ') : 'None yet'}
                </span>
              </div>
              <div>
                <span className="font-semibold text-royal-700">Self-Reported Skills: </span>
                <span className="text-slate-600">
                  {data.self_reported_skills.length > 0 ? data.self_reported_skills.join(', ') : 'None listed'}
                </span>
              </div>
              <div>
                <span className="font-semibold text-slate-700">Unassessed Categories: </span>
                <span className="text-slate-600">
                  {data.unassessed_categories.length > 0 ? data.unassessed_categories.join(', ') : 'All 8 assessed'}
                </span>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Interview & Resume Trends + Reassessment Improvements */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <MessageSquareCode className="h-4 w-4 text-royal-600" aria-hidden="true" />
              Mock Interview Rubric Trend
            </CardTitle>
            <CardDescription>
              Historical rubric concept coverage across completed sessions (distinct from hiring forecasts).
            </CardDescription>
          </CardHeader>
          <CardContent>
            {data.interview_performance_series.length === 0 ? (
              <EmptyState
                title="No Scored Interviews"
                description="Complete a Technical or HR interview practice session to track rubric trends."
                action={
                  <Link to="/interview">
                    <Button variant="outline" size="sm">
                      Open Mock Interview
                    </Button>
                  </Link>
                }
              />
            ) : (
              <div
                className="h-52 w-full"
                role="img"
                aria-label="Bar chart of mock interview rubric scores"
              >
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={data.interview_performance_series}
                    margin={{ top: 8, right: 12, left: -16, bottom: 0 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="date_label" tick={{ fontSize: 10, fill: '#475569' }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#475569' }} />
                    <Tooltip />
                    <Bar dataKey="rubric_score" name="Rubric Coverage (%)" fill="#0B1933" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <FileSearch className="h-4 w-4 text-ai-600" aria-hidden="true" />
              Resume Coverage &amp; Reassessment Deltas
            </CardTitle>
            <CardDescription>
              Sanitized resume keyword alignment checks alongside score gains across repeated category assessments.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            {data.resume_history_series.length > 0 && (
              <div>
                <p className="mb-2 font-semibold text-navy-900">Resume Keyword Alignment History</p>
                <div className="space-y-1.5">
                  {data.resume_history_series.map((r) => (
                    <div
                      key={r.analysis_id}
                      className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2"
                    >
                      <span>
                        {r.career_title} ({r.date_label})
                      </span>
                      <Badge variant="ai">{String(r.keyword_coverage)}% skills match</Badge>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div>
              <p className="mb-2 font-semibold text-navy-900">Observed Reassessment Improvements</p>
              {data.reassessment_improvements.length === 0 ? (
                <p className="text-slate-500">
                  Retake an assessment in any category to measure verified score deltas over time.
                </p>
              ) : (
                <div className="space-y-1.5">
                  {data.reassessment_improvements.map((item) => (
                    <div
                      key={item.category}
                      className="flex items-center justify-between rounded-lg border border-emerald-200 bg-emerald-50/40 px-3 py-2"
                    >
                      <span>
                        {item.category_label} ({String(item.attempts_count)} attempts)
                      </span>
                      <Badge variant={item.score_delta >= 0 ? 'success' : 'warning'}>
                        {String(item.first_score)}% → {String(item.latest_score)}% (
                        {item.score_delta >= 0 ? '+' : ''}
                        {String(item.score_delta)}%)
                      </Badge>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Preparation Milestones & Roadmap Version History */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Career Preparation Milestones</CardTitle>
            <CardDescription>End-to-end progression across CareerTwin intelligence modules.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {data.milestones.map((m) => (
              <div
                key={m.key}
                className="flex items-start justify-between gap-3 rounded-lg border border-slate-200 px-3 py-2.5"
              >
                <div className="flex items-start gap-2.5">
                  {m.completed ? (
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />
                  ) : (
                    <Circle className="mt-0.5 h-4 w-4 shrink-0 text-slate-300" aria-hidden="true" />
                  )}
                  <div>
                    <p className="font-semibold text-navy-900">{m.label}</p>
                    <p className="text-slate-500">{m.detail}</p>
                  </div>
                </div>
                <Badge variant={m.completed ? 'success' : 'neutral'}>
                  {m.completed ? 'Done' : 'Pending'}
                </Badge>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Roadmap Adaptation Timeline</CardTitle>
            <CardDescription>Versioned adaptation log triggered by assessments, profile edits, or switches.</CardDescription>
          </CardHeader>
          <CardContent>
            {data.roadmap_version_trends.length === 0 ? (
              <EmptyState
                title="No Roadmap Versions Yet"
                description="Generate an adaptive learning roadmap to track version updates here."
                action={
                  <Link to="/roadmap">
                    <Button variant="outline" size="sm">
                      Open Roadmap
                    </Button>
                  </Link>
                }
              />
            ) : (
              <div className="space-y-2 text-xs">
                {data.roadmap_version_trends.map((rv) => (
                  <div
                    key={`${String(rv.version_number)}-${rv.created_at}`}
                    className="rounded-lg border border-slate-200 bg-slate-50/70 p-3"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <Badge variant="navy">
                        v{String(rv.version_number)} • {rv.career_title}
                      </Badge>
                      <span className="text-[11px] text-slate-500">{rv.date_label}</span>
                    </div>
                    <p className="mt-1.5 text-slate-700">{rv.change_summary}</p>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
