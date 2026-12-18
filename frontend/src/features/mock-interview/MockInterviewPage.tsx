import { useEffect, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Compass,
  History,
  MessageSquareCode,
  Send,
  Sparkles,
} from 'lucide-react';
import { PageHeader } from '@/components/layout/PageHeader';
import { AIModeBadge } from '@/components/ui/AIModeBadge';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { ErrorState, LoadingState } from '@/components/ui/StatusStates';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { fetchCareerCatalog, fetchRecommendations } from '@/services/careerService';
import {
  fetchInterviewHistory,
  fetchInterviewSession,
  startInterviewSession,
  submitInterviewAnswer,
} from '@/services/interviewService';
import type {
  CareerSummaryView,
  InterviewHistoryEntry,
  InterviewMode,
  InterviewSessionDetail,
} from '@/types/domain';

export function MockInterviewPage() {
  const [careers, setCareers] = useState<CareerSummaryView[]>([]);
  const [selectedCareerId, setSelectedCareerId] = useState<string>('');
  const [mode, setMode] = useState<InterviewMode>('technical');
  const [session, setSession] = useState<InterviewSessionDetail | null>(null);
  const [history, setHistory] = useState<InterviewHistoryEntry[]>([]);
  const [answerDraft, setAnswerDraft] = useState('');
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    Promise.all([
      fetchCareerCatalog(undefined, controller.signal),
      fetchRecommendations(controller.signal),
      fetchInterviewHistory(controller.signal),
    ])
      .then(([catalog, recs, hist]) => {
        setCareers(catalog.careers);
        setHistory(hist.history);
        const defaultCareer =
          recs.recommendations[0]?.career_id ?? catalog.careers[0]?.id ?? '';
        setSelectedCareerId(defaultCareer);
      })
      .catch((err: unknown) => {
        if (err instanceof Error && err.name === 'AbortError') return;
        setErrorMsg(err instanceof Error ? err.message : 'Failed to load interview workspace.');
      })
      .finally(() => {
        setLoading(false);
      });

    return () => {
      controller.abort();
    };
  }, []);

  const nextUnansweredQuestion = session?.questions.find((q) => !q.answered) ?? null;
  const wordCount = answerDraft.trim() ? answerDraft.trim().split(/\s+/).length : 0;

  const handleStartSession = async () => {
    if (!selectedCareerId) return;
    setStarting(true);
    setErrorMsg(null);
    try {
      const started = await startInterviewSession(selectedCareerId, mode);
      setSession(started);
      setAnswerDraft('');
      const hist = await fetchInterviewHistory();
      setHistory(hist.history);
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Could not start mock interview session.');
    } finally {
      setStarting(false);
    }
  };

  const handleSubmitAnswer = async () => {
    if (!session || !nextUnansweredQuestion) return;
    if (answerDraft.trim().length < 10) {
      setErrorMsg('Please write at least 10 characters before submitting your answer.');
      return;
    }

    setSubmitting(true);
    setErrorMsg(null);
    try {
      const updated = await submitInterviewAnswer(
        session.session_id,
        nextUnansweredQuestion.question_id,
        answerDraft.trim(),
      );
      setSession(updated);
      setAnswerDraft('');
      const hist = await fetchInterviewHistory();
      setHistory(hist.history);
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Unable to evaluate answer.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleLoadPastSession = async (sessionId: string) => {
    setErrorMsg(null);
    try {
      const loaded = await fetchInterviewSession(sessionId);
      setSession(loaded);
      setAnswerDraft('');
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Could not load interview session.');
    }
  };

  if (loading) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Intelligent Mock Interview"
          description="Loading curated technical and HR interview sessions across all 15 careers..."
          badgeText="Interview Studio"
          badgeVariant="ai"
        />
        <LoadingState label="Loading mock interview studio..." />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Intelligent Mock Interview"
        description="Practice career-personalized Technical and HR questions prioritized from your verified skill gaps, with transparent concept rubrics and reference answers."
        badgeText={session ? session.career_title : 'Interview Studio'}
        badgeVariant="ai"
      />

      {errorMsg && <ErrorState title="Interview action notice" message={errorMsg} />}

      {/* Role & Mode Selector */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Compass className="h-4 w-4 text-royal-600" aria-hidden="true" />
            Configure Practice Session
          </CardTitle>
          <CardDescription>
            Questions adapt automatically to your target career and prioritized skill gaps.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-3 sm:items-end">
          <div>
            <label htmlFor="interview-career-select" className="text-xs font-semibold text-navy-900">
              Target Career Path
            </label>
            <select
              id="interview-career-select"
              value={selectedCareerId}
              onChange={(e) => {
                setSelectedCareerId(e.target.value);
              }}
              className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-navy-900 focus:border-royal-600 focus:outline-none"
            >
              {careers.map((career) => (
                <option key={career.id} value={career.id}>
                  {career.title} ({career.domain})
                </option>
              ))}
            </select>
          </div>

          <div>
            <span className="text-xs font-semibold text-navy-900">Interview Mode</span>
            <div className="mt-1.5 grid grid-cols-2 gap-2">
              {(['technical', 'hr'] as const).map((item) => (
                <button
                  key={item}
                  type="button"
                  onClick={() => {
                    setMode(item);
                  }}
                  className={`rounded-lg border px-3 py-2 text-sm font-medium capitalize transition-colors ${
                    mode === item
                      ? 'border-navy-900 bg-navy-900 text-white'
                      : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                  }`}
                >
                  {item === 'hr' ? 'HR Mode' : 'Technical'}
                </button>
              ))}
            </div>
          </div>

          <Button
            variant="primary"
            disabled={!selectedCareerId || starting}
            onClick={() => {
              void handleStartSession();
            }}
          >
            {starting ? 'Starting Session...' : 'Start Personalized Interview'}
          </Button>
        </CardContent>
      </Card>

      {/* Active Interview Session */}
      {session && (
        <div className="space-y-5">
          <Card className="border-ai-200 bg-ai-50/30">
            <CardContent className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant="royal">{session.career_title}</Badge>
                  <Badge variant="ai" className="uppercase">
                    {session.mode}
                  </Badge>
                  <Badge variant={session.status === 'completed' ? 'success' : 'neutral'}>
                    {String(session.answered_count)} / {String(session.total_questions)} Answered
                  </Badge>
                </div>
                <p className="text-xs text-slate-600">{session.ai_provider_label}</p>
              </div>
              {session.overall_rubric_score !== null && (
                <div className="text-left sm:text-right">
                  <p className="text-xs font-medium text-slate-500">Session Rubric Coverage</p>
                  <p className="text-2xl font-bold tabular-nums text-navy-900">
                    {String(session.overall_rubric_score)}%
                  </p>
                </div>
              )}
            </CardContent>
          </Card>

          {nextUnansweredQuestion ? (
            <div className="grid gap-6 lg:grid-cols-12">
              <Card className="lg:col-span-7">
                <CardHeader>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <Badge variant="royal">
                      Question {String(nextUnansweredQuestion.order_index)} of{' '}
                      {String(session.total_questions)}
                    </Badge>
                    <Badge variant="neutral">{nextUnansweredQuestion.skill_focus}</Badge>
                  </div>
                  <CardTitle className="mt-2 flex items-start gap-2 text-base">
                    <MessageSquareCode
                      className="mt-0.5 h-5 w-5 shrink-0 text-ai-600"
                      aria-hidden="true"
                    />
                    <span>{nextUnansweredQuestion.prompt}</span>
                  </CardTitle>
                  <CardDescription>{nextUnansweredQuestion.personalization_reason}</CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div>
                    <div className="flex items-center justify-between">
                      <label htmlFor="interview-answer" className="text-sm font-medium text-navy-900">
                        Your Written Answer
                      </label>
                      <span className="text-xs tabular-nums text-slate-500">
                        {String(wordCount)} words
                      </span>
                    </div>
                    <textarea
                      id="interview-answer"
                      rows={6}
                      value={answerDraft}
                      onChange={(e) => {
                        setAnswerDraft(e.target.value);
                      }}
                      placeholder="Explain your technical reasoning, edge cases, trade-offs, or STAR structure..."
                      className="mt-1.5 w-full rounded-lg border border-slate-300 p-3.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-royal-600 focus:outline-none focus:ring-2 focus:ring-royal-100"
                    />
                  </div>
                  <div className="flex justify-end">
                    <Button
                      variant="ai"
                      disabled={submitting}
                      onClick={() => {
                        void handleSubmitAnswer();
                      }}
                    >
                      <Send className="mr-1.5 h-4 w-4" aria-hidden="true" />
                      {submitting ? 'Evaluating Answer...' : 'Submit & View Feedback'}
                    </Button>
                  </div>
                </CardContent>
              </Card>

              <Card className="lg:col-span-5">
                <CardHeader>
                  <CardTitle className="flex items-center gap-2 text-base">
                    <Sparkles className="h-4 w-4 text-ai-600" aria-hidden="true" />
                    Transparent Evaluation Criteria
                  </CardTitle>
                  <CardDescription>
                    Your answer will be checked against these structured criteria and reference concepts.
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <ul className="space-y-2.5 text-xs text-slate-700">
                    {nextUnansweredQuestion.evaluation_criteria.map((criterion) => (
                      <li
                        key={criterion}
                        className="rounded-lg border border-slate-200 bg-slate-50/70 p-2.5"
                      >
                        {criterion}
                      </li>
                    ))}
                  </ul>
                  <p className="mt-4 text-xs text-slate-500">{session.disclaimer}</p>
                </CardContent>
              </Card>
            </div>
          ) : (
            <Card className="border-emerald-200 bg-emerald-50/30">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <CheckCircle2 className="h-5 w-5 text-emerald-600" aria-hidden="true" />
                  Interview Session Complete ({String(session.overall_rubric_score ?? 0)}% Rubric Coverage)
                </CardTitle>
                <CardDescription>{session.disclaimer}</CardDescription>
              </CardHeader>
              <CardContent className="space-y-2">
                <p className="text-xs font-semibold text-navy-900">Top Improvement Recommendations</p>
                <ul className="list-disc space-y-1 pl-5 text-xs text-slate-700">
                  {session.improvement_recommendations.map((tip) => (
                    <li key={tip}>{tip}</li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          )}

          {/* Evaluated Answer Cards */}
          {session.evaluations.length > 0 && (
            <div className="space-y-4">
              <h2 className="text-base font-bold text-navy-900">Evaluated Responses &amp; Reference Answers</h2>
              {session.evaluations.map((ev) => (
                <Card key={ev.question_id}>
                  <CardHeader>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <Badge variant="royal">{ev.skill_focus}</Badge>
                      <Badge variant={ev.rubric_score >= 60 ? 'success' : 'warning'}>
                        Rubric Coverage: {String(ev.rubric_score)}%
                      </Badge>
                    </div>
                    <CardTitle className="mt-1.5 text-sm">{ev.prompt}</CardTitle>
                    <CardDescription>{ev.feedback_summary}</CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-4 text-xs">
                    {ev.ai_semantic_feedback && (
                      <div className="space-y-2 rounded-lg border border-ai-200 bg-ai-50/40 p-3 text-navy-900">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-semibold">Qualitative Semantic Feedback</span>
                          <AIModeBadge
                            mode={ev.ai_mode}
                            label={ev.ai_mode_label}
                            fallbackUsed={ev.ai_fallback_used}
                          />
                        </div>
                        <p>{ev.ai_semantic_feedback}</p>
                        {ev.semantic_feedback?.recognized_alternative_reasoning && (
                          <p className="text-[11px] text-emerald-800">
                            {ev.semantic_feedback.recognized_alternative_reasoning}
                          </p>
                        )}
                        {ev.semantic_feedback?.technical_inaccuracies &&
                          ev.semantic_feedback.technical_inaccuracies.length > 0 && (
                            <p className="text-[11px] text-rose-700">
                              Inaccuracies: {ev.semantic_feedback.technical_inaccuracies.join('; ')}
                            </p>
                          )}
                      </div>
                    )}
                    <div className="grid gap-4 sm:grid-cols-2">
                      <div>
                        <p className="font-semibold text-emerald-700">Matched Concepts</p>
                        <div className="mt-1.5 flex flex-wrap gap-1.5">
                          {ev.matched_concepts.length === 0 ? (
                            <span className="text-slate-500">None detected yet</span>
                          ) : (
                            ev.matched_concepts.map((c) => (
                              <Badge key={c} variant="success">
                                {c}
                              </Badge>
                            ))
                          )}
                        </div>
                      </div>
                      <div>
                        <p className="font-semibold text-amber-700">Missing Rubric Concepts</p>
                        <div className="mt-1.5 flex flex-wrap gap-1.5">
                          {ev.missing_concepts.length === 0 ? (
                            <span className="text-slate-500">All rubric concepts addressed</span>
                          ) : (
                            ev.missing_concepts.map((c) => (
                              <Badge key={c} variant="warning">
                                {c}
                              </Badge>
                            ))
                          )}
                        </div>
                      </div>
                    </div>

                    <div className="grid gap-2 sm:grid-cols-3">
                      {ev.criterion_breakdown.map((cb) => (
                        <div
                          key={cb.criterion}
                          className="rounded-lg border border-slate-200 bg-slate-50/60 p-2.5"
                        >
                          <p className="flex items-center gap-1 font-semibold text-navy-900">
                            {cb.met ? (
                              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                            ) : (
                              <AlertCircle className="h-3.5 w-3.5 text-amber-600" aria-hidden="true" />
                            )}
                            {cb.met ? 'Met' : 'Needs Depth'}
                          </p>
                          <p className="mt-1 font-medium text-slate-800">{cb.criterion}</p>
                          <p className="mt-0.5 text-slate-500">{cb.detail}</p>
                        </div>
                      ))}
                    </div>

                    <div>
                      <p className="font-semibold text-navy-900">Suggested Improvements</p>
                      <ul className="mt-1 list-disc space-y-0.5 pl-4 text-slate-700">
                        {ev.suggested_improvements.map((tip) => (
                          <li key={tip}>{tip}</li>
                        ))}
                      </ul>
                    </div>

                    <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                      <p className="font-semibold text-navy-900">Reference Concept Answer</p>
                      <p className="mt-1 text-slate-700">{ev.reference_answer}</p>
                    </div>

                    <p className="text-slate-500">{ev.limitation_note}</p>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Persisted Mock Interview History */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <History className="h-4 w-4 text-ai-600" aria-hidden="true" />
            Mock Interview History
          </CardTitle>
          <CardDescription>
            Persisted sessions scoped to your current workspace. Select any session to review feedback.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {history.some((h) => h.overall_rubric_score !== null) && (
            <div
              className="h-44 w-full"
              role="img"
              aria-label="Bar chart of persisted mock interview rubric coverage scores"
            >
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={history
                    .filter((h) => h.overall_rubric_score !== null)
                    .slice(0, 8)
                    .reverse()
                    .map((h, i) => ({
                      label: `#${String(i + 1)} ${h.mode.toUpperCase()}`,
                      score: h.overall_rubric_score ?? 0,
                    }))}
                  margin={{ top: 8, right: 12, left: -16, bottom: 0 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="label" tick={{ fontSize: 10, fill: '#475569' }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#475569' }} />
                  <Tooltip />
                  <Bar dataKey="score" name="Rubric Coverage (%)" fill="#1D4ED8" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
          {history.length === 0 ? (
            <p className="text-xs text-slate-600">
              No mock interviews completed yet. Pick a career above and start your first session.
            </p>
          ) : (
            history.map((item) => (
              <div
                key={item.session_id}
                className="flex flex-col gap-3 rounded-lg border border-slate-200 p-3.5 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-semibold text-navy-900">{item.career_title}</span>
                    <Badge variant="royal" className="uppercase">
                      {item.mode}
                    </Badge>
                    <Badge variant={item.status === 'completed' ? 'success' : 'neutral'}>
                      {String(item.answered_count)}/{String(item.total_questions)} answered
                    </Badge>
                    {item.overall_rubric_score !== null && (
                      <Badge variant="ai">{String(item.overall_rubric_score)}%</Badge>
                    )}
                  </div>
                  <p className="text-xs text-slate-600">{item.top_improvement}</p>
                </div>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    void handleLoadPastSession(item.session_id);
                  }}
                >
                  Open Session
                </Button>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
