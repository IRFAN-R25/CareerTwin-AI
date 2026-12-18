import {
  AlertTriangle,
  CheckCircle2,
  ClipboardCheck,
  History,
  Layers,
  Lightbulb,
  RefreshCw,
  ShieldAlert,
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
import { AIModeBadge } from '@/components/ui/AIModeBadge';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { PhaseNotice } from '@/components/ui/StatusStates';
import type {
  SkillGapAnalysisResponse,
  SkillGapClassification,
  SkillGapHistoryEntry,
} from '@/types/domain';

interface SkillGapPanelProps {
  analysis: SkillGapAnalysisResponse;
  history: SkillGapHistoryEntry[];
  refreshing: boolean;
  onRefresh: () => void;
}

const CLASSIFICATION_BADGE: Record<
  SkillGapClassification,
  'success' | 'royal' | 'error' | 'warning' | 'neutral'
> = {
  demonstrated_strength: 'success',
  developing_skill: 'royal',
  verified_skill_gap: 'error',
  self_reported_unverified: 'warning',
  unassessed: 'neutral',
};

export function SkillGapPanel({
  analysis,
  history,
  refreshing,
  onRefresh,
}: SkillGapPanelProps) {
  const chartData = analysis.skills.map((item) => ({
    skillLabel: item.skill.length > 18 ? `${item.skill.slice(0, 16)}…` : item.skill,
    verifiedProficiency: item.current_proficiency ?? 0,
    requiredProficiency: item.target_proficiency,
    statusLabel: item.classification_label,
  }));

  const highPriorities = analysis.learning_priorities.filter((p) => p.priority === 'high');
  const mediumPriorities = analysis.learning_priorities.filter((p) => p.priority === 'medium');
  const lowPriorities = analysis.learning_priorities.filter((p) => p.priority === 'low');

  const unassessedOrUnverified = analysis.skills.filter(
    (s) => s.classification === 'unassessed' || s.classification === 'self_reported_unverified',
  );

  const strengths = analysis.skills.filter((s) => s.classification === 'demonstrated_strength');

  return (
    <div className="space-y-6">
      {/* Header & Summary KPIs */}
      <Card className="border-royal-200 bg-royal-50/20">
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="ai">Phase 4 Skill Gap Analysis</Badge>
              <Badge variant="navy">{analysis.career_title}</Badge>
              <Badge
                variant={
                  analysis.evidence_sufficiency === 'strong'
                    ? 'success'
                    : analysis.evidence_sufficiency === 'partial'
                      ? 'warning'
                      : 'neutral'
                }
              >
                Evidence: {analysis.evidence_sufficiency}
              </Badge>
            </div>
            <CardTitle className="mt-2">Skill Gap Diagnostics &amp; Learning Priorities</CardTitle>
            <CardDescription>{analysis.ai_provider_label}</CardDescription>
          </div>

          <Button variant="outline" size="sm" isLoading={refreshing} onClick={onRefresh}>
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            Recalculate Gaps
          </Button>
        </CardHeader>

        <CardContent className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-lg border border-slate-200 bg-white p-3.5">
              <p className="text-xs font-medium text-slate-500">Career Preparation Progress</p>
              <p className="mt-1 text-2xl font-bold tabular-nums text-navy-900">
                {analysis.career_preparation_progress}%
              </p>
              <p className="mt-0.5 text-[11px] text-slate-500">Verified attainment vs targets</p>
            </div>

            <div className="rounded-lg border border-slate-200 bg-white p-3.5">
              <p className="text-xs font-medium text-slate-500">Evidence Coverage</p>
              <p className="mt-1 text-2xl font-bold tabular-nums text-ai-700">
                {analysis.assessment_evidence_coverage}%
              </p>
              <p className="mt-0.5 text-[11px] text-slate-500">Weighted assessment backing</p>
            </div>

            <div className="rounded-lg border border-slate-200 bg-white p-3.5">
              <p className="text-xs font-medium text-slate-500">Verified Gaps</p>
              <p className="mt-1 text-2xl font-bold tabular-nums text-rose-700">
                {analysis.counts_by_classification.verified_skill_gap ?? 0}
              </p>
              <p className="mt-0.5 text-[11px] text-slate-500">
                Developing: {analysis.counts_by_classification.developing_skill ?? 0}
              </p>
            </div>

            <div className="rounded-lg border border-slate-200 bg-white p-3.5">
              <p className="text-xs font-medium text-slate-500">Unverified / Unknown</p>
              <p className="mt-1 text-2xl font-bold tabular-nums text-slate-800">
                {unassessedOrUnverified.length}
              </p>
              <p className="mt-0.5 text-[11px] text-slate-500">
                Demonstrated strengths: {strengths.length}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <AIModeBadge
              mode={analysis.ai_mode}
              label={analysis.ai_mode_label}
              fallbackUsed={analysis.ai_fallback_used}
            />
          </div>

          {analysis.ai_personalized_summary && (
            <PhaseNotice message={analysis.ai_personalized_summary} />
          )}

          {analysis.ai_insights && (
            <div className="rounded-lg border border-ai-200 bg-ai-50/40 p-3 text-xs text-navy-900 space-y-1.5">
              <p>
                <span className="font-semibold">Dependency Logic: </span>
                {analysis.ai_insights.dependency_explanation}
              </p>
              <p>
                <span className="font-semibold">Suggested Effort: </span>
                {analysis.ai_insights.estimated_effort_range}
              </p>
              {analysis.ai_insights.project_ideas.length > 0 && (
                <p>
                  <span className="font-semibold">Recommended Mini-Project: </span>
                  {analysis.ai_insights.project_ideas[0]}
                </p>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Current vs Required Skill Chart + Strengths & Unassessed */}
      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-7">
          <CardHeader>
            <CardTitle>Current Verified vs Required Proficiency</CardTitle>
            <CardDescription>
              Unassessed or framework-unverified skills show 0% verified bar and are flagged
              explicitly below rather than penalized as gaps.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="skillLabel" tick={{ fontSize: 10, fill: '#475569' }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#475569' }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                  <Bar
                    dataKey="verifiedProficiency"
                    name="Verified Proficiency (%)"
                    fill="#7C3AED"
                    radius={[4, 4, 0, 0]}
                  />
                  <Bar
                    dataKey="requiredProficiency"
                    name="Target Requirement (%)"
                    fill="#0B1933"
                    radius={[4, 4, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>

        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Layers className="h-4 w-4 text-royal-600" aria-hidden="true" />
              Strengths &amp; Unassessed Skills
            </CardTitle>
            <CardDescription>
              Separates confirmed strengths from unverified or unknown competencies.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            <div>
              <h3 className="font-semibold uppercase tracking-wider text-emerald-800">
                Demonstrated Strengths ({strengths.length})
              </h3>
              {strengths.length === 0 ? (
                <p className="mt-1 text-slate-500">
                  No verified strengths confirmed for this career yet.
                </p>
              ) : (
                <ul className="mt-1.5 space-y-1.5">
                  {strengths.map((s) => (
                    <li
                      key={s.skill}
                      className="flex items-center justify-between rounded-lg border border-emerald-200 bg-emerald-50/50 px-3 py-2"
                    >
                      <span className="font-medium text-navy-900">{s.skill}</span>
                      <Badge variant="success">{s.current_proficiency}%</Badge>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div>
              <h3 className="font-semibold uppercase tracking-wider text-slate-600">
                Unassessed / Unverified Skills ({unassessedOrUnverified.length})
              </h3>
              {unassessedOrUnverified.length === 0 ? (
                <p className="mt-1 text-slate-500">All required technical skills have verified evidence.</p>
              ) : (
                <ul className="mt-1.5 space-y-1.5">
                  {unassessedOrUnverified.map((s) => (
                    <li
                      key={s.skill}
                      className="rounded-lg border border-slate-200 bg-slate-50/70 px-3 py-2"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-medium text-navy-900">{s.skill}</span>
                        <Badge variant={CLASSIFICATION_BADGE[s.classification]}>
                          {s.classification_label}
                        </Badge>
                      </div>
                      <p className="mt-1 text-[11px] text-slate-600">{s.evidence_note}</p>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {analysis.recommended_next_assessments.length > 0 && (
              <div className="rounded-lg border border-royal-200 bg-royal-50/60 p-3">
                <p className="font-semibold text-navy-900">Recommended Next Assessments</p>
                <p className="mt-1 text-slate-700">
                  {analysis.recommended_next_assessments.join(', ')}
                </p>
                <Link
                  to="/assessments"
                  className="mt-2 inline-flex items-center gap-1 font-semibold text-royal-700 underline"
                >
                  <ClipboardCheck className="h-3.5 w-3.5" aria-hidden="true" />
                  Launch Assessment
                </Link>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Detailed Skill Classification Cards */}
      <Card>
        <CardHeader>
          <CardTitle>Competency-by-Competency Gap Breakdown</CardTitle>
          <CardDescription>
            Every requirement shows tier, classification, observed evidence, and tailored exercise.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {analysis.skills.map((item) => (
            <div key={item.skill} className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-semibold text-navy-900">{item.skill}</span>
                  <Badge variant={CLASSIFICATION_BADGE[item.classification]}>
                    {item.classification_label}
                  </Badge>
                  <Badge variant="neutral">{item.tier}</Badge>
                  {item.is_framework_specific && (
                    <Badge variant="ai">Framework-Specific</Badge>
                  )}
                </div>

                <div className="flex items-center gap-2 text-xs">
                  <span className="text-slate-500">
                    Current:{' '}
                    <strong className="text-navy-900">
                      {item.current_proficiency !== null
                        ? `${String(item.current_proficiency)}%`
                        : 'Unverified'}
                    </strong>
                  </span>
                  <span className="text-slate-400">|</span>
                  <span className="text-slate-500">
                    Target: <strong className="text-navy-900">{item.target_proficiency}%</strong>
                  </span>
                </div>
              </div>

              <p className="mt-2 text-xs text-slate-600">{item.why_it_matters}</p>
              <p className="mt-1 text-xs font-medium text-slate-700">{item.evidence_note}</p>
            </div>
          ))}
        </CardContent>
      </Card>

      {/* High / Medium / Low Learning Priorities */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Lightbulb className="h-4 w-4 text-ai-600" aria-hidden="true" />
            Prioritized Improvement Plan (High / Medium / Low)
          </CardTitle>
          <CardDescription>
            Ordered by skill weight, verified gap severity, prerequisite dependencies, and evidence
            uncertainty.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          {[
            { label: 'High Priority', items: highPriorities, variant: 'error' as const },
            { label: 'Medium Priority', items: mediumPriorities, variant: 'warning' as const },
            { label: 'Low Priority', items: lowPriorities, variant: 'neutral' as const },
          ].map((group) => (
            <div key={group.label}>
              <div className="mb-2 flex items-center gap-2">
                <Badge variant={group.variant}>{group.label}</Badge>
                <span className="text-xs text-slate-500">({group.items.length})</span>
              </div>
              {group.items.length === 0 ? (
                <p className="text-xs text-slate-500">No items in this priority tier.</p>
              ) : (
                <div className="space-y-2.5">
                  {group.items.map((p) => (
                    <div
                      key={p.skill}
                      className="rounded-lg border border-slate-200 bg-slate-50/50 p-3.5 text-xs"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-sm font-semibold text-navy-900">
                          #{p.rank} {p.skill}
                        </span>
                        <span className="font-mono text-[11px] text-slate-500">
                          Priority Score: {p.priority_score}
                        </span>
                      </div>
                      <p className="mt-1.5 text-slate-700">{p.rationale}</p>
                      <p className="mt-1.5 text-navy-900">
                        <strong>Action:</strong> {p.recommended_action}
                      </p>
                      <p className="mt-1 text-slate-700">
                        <strong>Practical Exercise:</strong> {p.practical_exercise}
                      </p>
                      {p.relevant_reassessment && (
                        <p className="mt-1 text-royal-700">
                          <strong>Relevant Reassessment:</strong> {p.relevant_reassessment}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </CardContent>
      </Card>

      {/* Prerequisites, Uncertainty & History */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <ShieldAlert className="h-4 w-4 text-navy-700" aria-hidden="true" />
              Prerequisites &amp; Evidence Uncertainty
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-xs text-slate-700">
            {analysis.missing_prerequisites.length > 0 && (
              <div>
                <p className="font-semibold text-navy-900">Flagged Prerequisites</p>
                <ul className="mt-1.5 space-y-1.5">
                  {analysis.missing_prerequisites.map((mp) => (
                    <li key={mp.prerequisite} className="rounded-md border border-amber-200 bg-amber-50/50 p-2.5">
                      <span className="font-medium text-navy-900">{mp.prerequisite}</span>
                      <p className="mt-0.5 text-slate-600">{mp.reason}</p>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <ul className="list-disc space-y-1 pl-4">
              {analysis.evidence_and_uncertainty_notes.map((note) => (
                <li key={note}>{note}</li>
              ))}
            </ul>

            <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-amber-950">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
              <span>{analysis.disclaimer}</span>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <History className="h-4 w-4 text-ai-600" aria-hidden="true" />
              Skill Gap Calculation History
            </CardTitle>
            <CardDescription>
              Recalculated automatically when assessments or profiles change.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {history.length === 0 ? (
              <p className="text-xs text-slate-500">No historical gap snapshots recorded yet.</p>
            ) : (
              history.slice(0, 5).map((entry) => (
                <div
                  key={entry.snapshot_id}
                  className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 px-3 py-2 text-xs"
                >
                  <div>
                    <p className="font-medium text-navy-900">
                      {entry.career_title} ({entry.trigger_source})
                    </p>
                    <p className="text-[11px] text-slate-500">
                      Prep: {entry.career_preparation_progress}% • Coverage:{' '}
                      {entry.assessment_evidence_coverage}%
                    </p>
                  </div>
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
