import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Lightbulb,
  RotateCcw,
  ShieldAlert,
  TrendingUp,
  XCircle,
} from 'lucide-react';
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
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import type { AssessmentResultResponse, DifficultyLevel } from '@/types/domain';

const DIFFICULTY_RANK: Record<DifficultyLevel, number> = {
  beginner: 1,
  intermediate: 2,
  advanced: 3,
};

function formatDifficultyLabel(level: string): string {
  return level.charAt(0).toUpperCase() + level.slice(1);
}

interface AssessmentResultsViewProps {
  result: AssessmentResultResponse;
  onRetake: () => void;
  onBackToCatalog: () => void;
}

export function AssessmentResultsView({
  result,
  onRetake,
  onBackToCatalog,
}: AssessmentResultsViewProps) {
  const progressionChartData = result.difficulty_progression.map((point) => ({
    stepLabel: `Q${String(point.step)}`,
    difficultyTier: DIFFICULTY_RANK[point.difficulty],
    difficultyName: formatDifficultyLabel(point.difficulty),
    outcome: point.outcome,
  }));

  const evidenceBadgeVariant =
    result.evidence_sufficiency === 'sufficient'
      ? 'success'
      : result.evidence_sufficiency === 'moderate'
        ? 'warning'
        : 'error';

  return (
    <div className="space-y-6">
      {/* Action Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-5 py-4 shadow-card">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-lg font-bold text-navy-900">{result.assessment_title} — Results</h2>
            <Badge variant={evidenceBadgeVariant}>
              Evidence: {formatDifficultyLabel(result.evidence_sufficiency)}
            </Badge>
            {result.is_incomplete && <Badge variant="warning">Incomplete / Skipped Items</Badge>}
          </div>
          <p className="mt-1 text-xs text-slate-600">{result.evaluation_method}</p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" onClick={onBackToCatalog}>
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            All Assessments
          </Button>
          <Button variant="primary" size="sm" onClick={onRetake}>
            <RotateCcw className="h-4 w-4" aria-hidden="true" />
            Retake Assessment
          </Button>
        </div>
      </div>

      {/* Overall Score Summary Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardContent className="p-5">
            <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
              Weighted Overall Score
            </p>
            <p className="mt-2 text-3xl font-bold tabular-nums text-navy-900">
              {result.overall_score}%
            </p>
            <p className="mt-1 text-xs text-slate-600">
              {result.questions_correct} of {result.questions_delivered} delivered items correct
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-5">
            <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
              Demonstrated Level
            </p>
            <p className="mt-2 text-xl font-bold text-royal-700">{result.demonstrated_level}</p>
            <p className="mt-1 text-xs text-slate-600">
              Started at {formatDifficultyLabel(result.starting_level)}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-5">
            <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
              Answered Accuracy
            </p>
            <p className="mt-2 text-3xl font-bold tabular-nums text-navy-900">
              {result.raw_accuracy}%
            </p>
            <p className="mt-1 text-xs text-slate-600">
              {result.questions_answered} answered • {result.questions_skipped} skipped
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-5">
            <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
              Session Completion
            </p>
            <p className="mt-2 text-3xl font-bold tabular-nums text-navy-900">
              {result.completion_rate}%
            </p>
            <p className="mt-1 text-xs text-slate-600">
              {result.questions_delivered} / {result.questions_planned} planned questions
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Charts: Topic Proficiency & Difficulty Progression */}
      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-7">
          <CardHeader>
            <CardTitle>Skill Proficiency Breakdown</CardTitle>
            <CardDescription>
              Weighted difficulty score and raw accuracy across evaluated categories.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {result.topic_breakdown.length === 0 ? (
              <p className="py-10 text-center text-sm text-slate-500">
                No questions were answered in this session.
              </p>
            ) : (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={result.topic_breakdown}
                    margin={{ top: 8, right: 12, left: -12, bottom: 0 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="category_label" tick={{ fontSize: 11, fill: '#475569' }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#475569' }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: '12px' }} />
                    <Bar
                      dataKey="weighted_score"
                      name="Weighted Score (%)"
                      fill="#1D4ED8"
                      radius={[4, 4, 0, 0]}
                    />
                    <Bar
                      dataKey="accuracy"
                      name="Accuracy (%)"
                      fill="#7C3AED"
                      radius={[4, 4, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <TrendingUp className="h-4 w-4 text-ai-600" aria-hidden="true" />
              Difficulty Progression
            </CardTitle>
            <CardDescription>
              Question difficulty tier per step (1 = Beginner, 2 = Intermediate, 3 = Advanced).
            </CardDescription>
          </CardHeader>
          <CardContent>
            {progressionChartData.length === 0 ? (
              <p className="py-10 text-center text-sm text-slate-500">
                No progression steps recorded.
              </p>
            ) : (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart
                    data={progressionChartData}
                    margin={{ top: 8, right: 16, left: -16, bottom: 0 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="stepLabel" tick={{ fontSize: 11, fill: '#475569' }} />
                    <YAxis
                      domain={[1, 3]}
                      ticks={[1, 2, 3]}
                      tickFormatter={(val: number) =>
                        val === 1 ? 'Beg' : val === 2 ? 'Int' : 'Adv'
                      }
                      tick={{ fontSize: 11, fill: '#475569' }}
                    />
                    <Tooltip />
                    <Line
                      type="monotone"
                      dataKey="difficultyTier"
                      name="Difficulty Tier"
                      stroke="#7C3AED"
                      strokeWidth={2.5}
                      dot={{ r: 4, fill: '#0B1933' }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Topic-Wise Performance Table */}
      <Card>
        <CardHeader>
          <CardTitle>Topic-Wise Performance Breakdown</CardTitle>
          <CardDescription>
            Observed metrics for every category sampled during this session.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-3 md:grid-cols-2">
            {result.topic_breakdown.map((topic) => (
              <div
                key={topic.category}
                className="rounded-lg border border-slate-200 bg-slate-50/50 p-4"
              >
                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold text-navy-900">{topic.category_label}</h3>
                  <Badge
                    variant={
                      topic.status === 'Strong'
                        ? 'success'
                        : topic.status === 'Developing'
                          ? 'royal'
                          : 'warning'
                    }
                  >
                    {topic.status}
                  </Badge>
                </div>
                <div className="mt-2 grid grid-cols-3 gap-2 text-xs text-slate-600">
                  <div>
                    <span className="block text-slate-400">Weighted</span>
                    <span className="font-semibold tabular-nums text-navy-900">
                      {topic.weighted_score}%
                    </span>
                  </div>
                  <div>
                    <span className="block text-slate-400">Correct</span>
                    <span className="font-semibold tabular-nums text-navy-900">
                      {topic.correct} / {topic.attempted}
                    </span>
                  </div>
                  <div>
                    <span className="block text-slate-400">Highest Cleared</span>
                    <span className="font-semibold text-navy-900">
                      {formatDifficultyLabel(topic.highest_difficulty_cleared)}
                    </span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Strengths, Weaknesses & Personalized Next Actions */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Strongest &amp; Improvement Areas</CardTitle>
            <CardDescription>Backed strictly by observed session answers.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wider text-emerald-700">
                Strongest Skills
              </h3>
              {result.strongest_skills.length === 0 ? (
                <p className="mt-1.5 text-xs text-slate-500">
                  Insufficient strong-evidence categories recorded in this session.
                </p>
              ) : (
                <ul className="mt-2 space-y-2">
                  {result.strongest_skills.map((item) => (
                    <li
                      key={item.category}
                      className="rounded-lg border border-emerald-200 bg-emerald-50/50 p-3"
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-sm font-semibold text-navy-900">{item.skill}</span>
                        <Badge variant="success">{item.score}%</Badge>
                      </div>
                      <p className="mt-1 text-xs text-slate-600">{item.evidence}</p>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wider text-amber-800">
                Weakest / Priority Skills
              </h3>
              {result.weakest_skills.length === 0 ? (
                <p className="mt-1.5 text-xs text-slate-500">
                  No low-scoring categories flagged in this session.
                </p>
              ) : (
                <ul className="mt-2 space-y-2">
                  {result.weakest_skills.map((item) => (
                    <li
                      key={item.category}
                      className="rounded-lg border border-amber-200 bg-amber-50/50 p-3"
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-sm font-semibold text-navy-900">{item.skill}</span>
                        <Badge variant="warning">{item.score}%</Badge>
                      </div>
                      <p className="mt-1 text-xs text-slate-600">{item.evidence}</p>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Lightbulb className="h-4 w-4 text-ai-600" aria-hidden="true" />
              Recommended Next Learning Actions
            </CardTitle>
            <CardDescription>
              Each recommendation includes the exact evidence reason from your responses.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {result.recommended_topics.length === 0 ? (
              <p className="text-xs text-slate-600">
                Complete more questions to generate targeted improvement recommendations.
              </p>
            ) : (
              result.recommended_topics.map((rec) => (
                <div
                  key={`${rec.category}-${rec.topic}`}
                  className="rounded-lg border border-ai-200 bg-ai-50/40 p-3.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-navy-900">{rec.topic}</span>
                    <Badge variant={rec.priority === 'High' ? 'error' : 'ai'}>
                      {rec.priority} Priority
                    </Badge>
                  </div>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-700">{rec.reason}</p>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      {/* Evidence, Limitations & Disclaimer */}
      <Card className="border-slate-200 bg-slate-50/70">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-sm">
            <ShieldAlert className="h-4 w-4 text-navy-700" aria-hidden="true" />
            Assessment Evidence &amp; Limitations
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-2.5 text-xs text-slate-700">
          <ul className="list-disc space-y-1 pl-4">
            {result.evidence_and_limitations.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
          <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-amber-950">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
            <span>{result.disclaimer}</span>
          </div>
        </CardContent>
      </Card>

      {/* Post-Completion Question Review & Explanations */}
      <Card>
        <CardHeader>
          <CardTitle>Question-by-Question Review &amp; Explanations</CardTitle>
          <CardDescription>
            Authoritative answers and rationales unlocked after completing the session.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {result.question_reviews.map((item) => (
            <div
              key={item.question_id}
              className="rounded-xl border border-slate-200 bg-white p-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs font-semibold text-slate-500">
                    Q{item.question_order}
                  </span>
                  <Badge variant="navy">{item.category_label}</Badge>
                  <Badge variant="neutral">{formatDifficultyLabel(item.difficulty)}</Badge>
                </div>
                {item.skipped ? (
                  <Badge variant="warning">Skipped</Badge>
                ) : item.is_correct ? (
                  <Badge variant="success">
                    <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                    Correct
                  </Badge>
                ) : (
                  <Badge variant="error">
                    <XCircle className="h-3 w-3" aria-hidden="true" />
                    Incorrect
                  </Badge>
                )}
              </div>

              <p className="mt-3 text-sm font-medium text-navy-900">{item.prompt}</p>

              <div className="mt-3 grid gap-2 sm:grid-cols-2">
                {item.options.map((option, idx) => {
                  const isCorrectOption = idx === item.correct_index;
                  const isSelectedOption = item.selected_index === idx;
                  return (
                    <div
                      key={option}
                      className={`rounded-lg border px-3 py-2 text-xs ${
                        isCorrectOption
                          ? 'border-emerald-300 bg-emerald-50 font-medium text-emerald-950'
                          : isSelectedOption
                            ? 'border-rose-300 bg-rose-50 text-rose-950'
                            : 'border-slate-200 bg-slate-50/50 text-slate-700'
                      }`}
                    >
                      {option}
                      {isCorrectOption && ' (Correct Answer)'}
                      {!isCorrectOption && isSelectedOption && ' (Your Answer)'}
                    </div>
                  );
                })}
              </div>

              <p className="mt-3 rounded-lg bg-slate-50 px-3 py-2 text-xs leading-relaxed text-slate-700">
                <strong className="text-navy-900">Explanation: </strong>
                {item.explanation}
              </p>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
