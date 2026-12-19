import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Award,
  BookOpen,
  Clock,
  History,
  PlayCircle,
  SkipForward,
  Sparkles,
} from 'lucide-react';
import { PageHeader } from '@/components/layout/PageHeader';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { EmptyState, ErrorState, PageSkeleton, PhaseNotice } from '@/components/ui/StatusStates';
import { AssessmentResultsView } from '@/features/skill-assessment/AssessmentResultsView';
import {
  completeAssessmentSession,
  fetchAssessmentCatalog,
  fetchAssessmentHistory,
  fetchAssessmentResults,
  fetchSkillProfile,
  startAssessmentSession,
  submitAssessmentAnswer,
} from '@/services/assessmentService';
import { getSessionToken } from '@/services/clientIdentity';
import type {
  ActiveQuestionPayload,
  AssessmentHistoryEntry,
  AssessmentResultResponse,
  AssessmentSummary,
  DifficultyLevel,
  StudentSkillProfileResponse,
  SubmitAnswerResponse,
} from '@/types/domain';

type ViewMode = 'catalog' | 'active' | 'results';

const EXPERIENCE_LEVELS: { value: DifficultyLevel; label: string; hint: string }[] = [
  { value: 'beginner', label: 'Beginner', hint: 'Start with foundational concepts' },
  { value: 'intermediate', label: 'Intermediate', hint: 'Start with practical application' },
  { value: 'advanced', label: 'Advanced', hint: 'Start with edge cases & architecture' },
];

function formatLevel(level: string): string {
  return level.charAt(0).toUpperCase() + level.slice(1);
}

export function SkillAssessmentPage() {
  const [viewMode, setViewMode] = useState<ViewMode>('catalog');
  const [loadingCatalog, setLoadingCatalog] = useState(true);
  const [catalogError, setCatalogError] = useState<string | null>(null);

  const [assessments, setAssessments] = useState<AssessmentSummary[]>([]);
  const [totalQuestionsInBank, setTotalQuestionsInBank] = useState(0);
  const [groupFilter, setGroupFilter] = useState('All');
  const [selectedAssessmentId, setSelectedAssessmentId] = useState<string>(
    'comprehensive_diagnostic',
  );
  const [startingLevel, setStartingLevel] = useState<DifficultyLevel>('beginner');

  const [history, setHistory] = useState<AssessmentHistoryEntry[]>([]);
  const [skillProfile, setSkillProfile] = useState<StudentSkillProfileResponse | null>(null);

  // Active session state
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [sessionToken, setSessionToken] = useState<string | null>(null);
  const [activeAssessmentTitle, setActiveAssessmentTitle] = useState('');
  const [currentDifficulty, setCurrentDifficulty] = useState<DifficultyLevel>('beginner');
  const [currentQuestion, setCurrentQuestion] = useState<ActiveQuestionPayload | null>(null);
  const [selectedOption, setSelectedOption] = useState<number | null>(null);
  const [answeredCount, setAnsweredCount] = useState(0);
  const [totalPlanned, setTotalPlanned] = useState(0);
  const [lastTransition, setLastTransition] = useState<SubmitAnswerResponse | null>(null);

  const [actionLoading, setActionLoading] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [completedResult, setCompletedResult] = useState<AssessmentResultResponse | null>(null);

  const loadWorkspaceData = useCallback(async (signal?: AbortSignal) => {
    setLoadingCatalog(true);
    setCatalogError(null);
    try {
      const [catalogRes, historyRes, profileRes] = await Promise.all([
        fetchAssessmentCatalog(signal),
        fetchAssessmentHistory(signal),
        fetchSkillProfile(signal),
      ]);
      setAssessments(catalogRes.assessments);
      setTotalQuestionsInBank(catalogRes.total_curated_questions);
      if (
        catalogRes.assessments.length > 0 &&
        !catalogRes.assessments.some((a) => a.id === selectedAssessmentId)
      ) {
        setSelectedAssessmentId(catalogRes.assessments[0]?.id ?? 'comprehensive_diagnostic');
      }
      setHistory(historyRes.sessions);
      setSkillProfile(profileRes);
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') {
        return;
      }
      setCatalogError(
        error instanceof Error ? error.message : 'Failed to load skill assessment workspace.',
      );
    } finally {
      setLoadingCatalog(false);
    }
  }, [selectedAssessmentId]);

  useEffect(() => {
    const controller = new AbortController();
    void loadWorkspaceData(controller.signal);
    return () => {
      controller.abort();
    };
  }, [loadWorkspaceData]);

  const groups = useMemo(
    () => ['All', ...new Set(assessments.map((item) => item.category_group))],
    [assessments],
  );

  const filteredAssessments = useMemo(() => {
    if (groupFilter === 'All') {
      return assessments;
    }
    return assessments.filter((item) => item.category_group === groupFilter);
  }, [assessments, groupFilter]);

  const selectedAssessment = useMemo(
    () => assessments.find((a) => a.id === selectedAssessmentId) ?? assessments[0] ?? null,
    [assessments, selectedAssessmentId],
  );

  const handleStartAssessment = async (targetId?: string) => {
    const assessmentToStart = targetId ?? selectedAssessment?.id;
    if (!assessmentToStart) {
      return;
    }
    setActionLoading(true);
    setActionError(null);
    try {
      const started = await startAssessmentSession(assessmentToStart, startingLevel);
      setSessionId(started.session_id);
      setSessionToken(started.session_token);
      setActiveAssessmentTitle(started.assessment_title);
      setCurrentDifficulty(started.current_difficulty);
      setCurrentQuestion(started.first_question);
      setTotalPlanned(started.total_questions);
      setAnsweredCount(0);
      setSelectedOption(null);
      setLastTransition(null);
      setCompletedResult(null);
      setViewMode('active');
    } catch (error) {
      setActionError(error instanceof Error ? error.message : 'Could not start assessment.');
    } finally {
      setActionLoading(false);
    }
  };

  const handleSubmitResponse = async (skip: boolean) => {
    if (!sessionId || !sessionToken || !currentQuestion) {
      return;
    }
    if (!skip && selectedOption === null) {
      setActionError('Select an answer choice or click Skip Question.');
      return;
    }

    setActionLoading(true);
    setActionError(null);
    try {
      const response = await submitAssessmentAnswer(sessionId, sessionToken, {
        question_id: currentQuestion.question_id,
        selected_index: skip ? null : selectedOption,
        skipped: skip,
      });
      setLastTransition(response);
      setAnsweredCount(response.answered_count);
      setCurrentDifficulty(response.next_difficulty);
      setSelectedOption(null);

      if (response.ready_to_complete || !response.next_question) {
        const result = await completeAssessmentSession(sessionId, sessionToken);
        setCompletedResult(result);
        setViewMode('results');
        void loadWorkspaceData();
      } else {
        setCurrentQuestion(response.next_question);
      }
    } catch (error) {
      setActionError(error instanceof Error ? error.message : 'Failed to submit answer.');
    } finally {
      setActionLoading(false);
    }
  };

  const handleFinishEarly = async () => {
    if (!sessionId || !sessionToken) {
      return;
    }
    setActionLoading(true);
    setActionError(null);
    try {
      const result = await completeAssessmentSession(sessionId, sessionToken);
      setCompletedResult(result);
      setViewMode('results');
      void loadWorkspaceData();
    } catch (error) {
      setActionError(error instanceof Error ? error.message : 'Could not complete session.');
    } finally {
      setActionLoading(false);
    }
  };

  const handleOpenSavedResult = async (targetSessionId: string) => {
    const token = getSessionToken(targetSessionId);
    if (!token) {
      setActionError(
        'Session token is only retained in the active browser tab session for security isolation.',
      );
      return;
    }
    setActionLoading(true);
    setActionError(null);
    try {
      const res = await fetchAssessmentResults(targetSessionId, token);
      setCompletedResult(res);
      setSelectedAssessmentId(res.assessment_id);
      setViewMode('results');
    } catch (error) {
      setActionError(error instanceof Error ? error.message : 'Unable to fetch saved results.');
    } finally {
      setActionLoading(false);
    }
  };

  const progressPercent =
    totalPlanned > 0 && currentQuestion
      ? Math.round((currentQuestion.question_number / totalPlanned) * 100)
      : 0;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Intelligent Skill Assessment"
        description="Rule-based adaptive diagnostics across 8 core technical, AI, aptitude, and communication domains."
        badgeText="Adaptive Engine"
        badgeVariant="ai"
      />

      {actionError && (
        <ErrorState
          title="Assessment Action Notice"
          message={actionError}
          onRetry={() => {
            setActionError(null);
          }}
        />
      )}

      {viewMode === 'results' && completedResult && (
        <AssessmentResultsView
          result={completedResult}
          onRetake={() => {
            void handleStartAssessment(completedResult.assessment_id);
          }}
          onBackToCatalog={() => {
            setViewMode('catalog');
          }}
        />
      )}

      {viewMode === 'active' && currentQuestion && (
        <div className="grid gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-8">
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle>{activeAssessmentTitle}</CardTitle>
                  <CardDescription>
                    Question {currentQuestion.question_number} of {totalPlanned} •{' '}
                    {answeredCount} submitted so far
                  </CardDescription>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant="navy">{currentQuestion.category_label}</Badge>
                  <Badge
                    variant={
                      currentDifficulty === 'advanced'
                        ? 'ai'
                        : currentDifficulty === 'intermediate'
                          ? 'royal'
                          : 'neutral'
                    }
                  >
                    Difficulty: {formatLevel(currentDifficulty)}
                  </Badge>
                </div>
              </div>

              <div className="mt-3">
                <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                  <div
                    className="h-full rounded-full bg-royal-600 transition-all duration-200"
                    style={{ width: `${String(progressPercent)}%` }}
                  />
                </div>
              </div>
            </CardHeader>

            <CardContent className="space-y-5">
              {lastTransition && (
                <div
                  role="status"
                  className={`flex items-start gap-2.5 rounded-lg border px-3.5 py-2.5 text-xs ${
                    lastTransition.difficulty_changed
                      ? 'border-ai-200 bg-ai-50 text-navy-900'
                      : 'border-slate-200 bg-slate-50 text-slate-700'
                  }`}
                >
                  <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-ai-600" aria-hidden="true" />
                  <span>{lastTransition.adjustment_reason}</span>
                </div>
              )}

              <div>
                <div className="mb-2 flex flex-wrap gap-1.5">
                  {currentQuestion.skill_tags.map((tag) => (
                    <Badge key={tag} variant="neutral">
                      {tag}
                    </Badge>
                  ))}
                </div>
                <p className="text-base font-medium leading-relaxed text-navy-900">
                  {currentQuestion.prompt}
                </p>
              </div>

              <fieldset className="space-y-2.5">
                <legend className="sr-only">{currentQuestion.prompt}</legend>
                {currentQuestion.options.map((option, idx) => {
                  const checked = selectedOption === idx;
                  return (
                    <label
                      key={option}
                      className={`flex cursor-pointer items-start gap-3 rounded-lg border p-3.5 text-sm transition-colors ${
                        checked
                          ? 'border-royal-600 bg-royal-50/70 text-navy-900'
                          : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                      }`}
                    >
                      <input
                        type="radio"
                        name={currentQuestion.question_id}
                        checked={checked}
                        onChange={() => {
                          setSelectedOption(idx);
                          setActionError(null);
                        }}
                        className="mt-1 h-4 w-4 text-royal-600 focus:ring-royal-600"
                      />
                      <span>{option}</span>
                    </label>
                  );
                })}
              </fieldset>

              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-4">
                <div className="flex flex-wrap gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={actionLoading}
                    onClick={() => {
                      void handleSubmitResponse(true);
                    }}
                  >
                    <SkipForward className="h-4 w-4" aria-hidden="true" />
                    Skip Question
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={actionLoading}
                    onClick={() => {
                      void handleFinishEarly();
                    }}
                  >
                    Finish Early
                  </Button>
                </div>

                <Button
                  variant="primary"
                  size="md"
                  isLoading={actionLoading}
                  onClick={() => {
                    void handleSubmitResponse(false);
                  }}
                >
                  {currentQuestion.question_number >= totalPlanned
                    ? 'Submit & View Results'
                    : 'Submit & Next Question'}
                </Button>
              </div>
            </CardContent>
          </Card>

          <Card className="h-fit lg:col-span-4">
            <CardHeader>
              <CardTitle className="text-sm">Adaptive Session Info</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-xs text-slate-600">
              <p>
                Difficulty adjusts deterministically based on consecutive correct or struggling
                answers.
              </p>
              <p>
                Correct answers and explanations remain protected on the server until completion.
              </p>
              <PhaseNotice message="Finishing early evaluates only the questions delivered so far and flags insufficient evidence honestly." />
            </CardContent>
          </Card>
        </div>
      )}

      {viewMode === 'catalog' && (
        <>
          {loadingCatalog && <PageSkeleton label="Loading curated assessments and skill profile..." />}
          {catalogError && (
            <ErrorState
              title="Unable to load assessments"
              message={catalogError}
              onRetry={() => {
                void loadWorkspaceData();
              }}
            />
          )}

          {!loadingCatalog && !catalogError && (
            <div className="space-y-6">
              {/* Group Filter */}
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap gap-1.5" role="group" aria-label="Assessment groups">
                  {groups.map((group) => (
                    <button
                      key={group}
                      type="button"
                      onClick={() => {
                        setGroupFilter(group);
                      }}
                      className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                        groupFilter === group
                          ? 'border-navy-900 bg-navy-900 text-white'
                          : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                      }`}
                    >
                      {group}
                    </button>
                  ))}
                </div>
                <span className="text-xs text-slate-500">
                  {totalQuestionsInBank} curated questions across 8 domains (Beginner / Intermediate / Advanced)
                </span>
              </div>

              <div className="grid gap-6 lg:grid-cols-12">
                {/* Assessment Selection Cards */}
                <div className="grid min-w-0 gap-3 sm:grid-cols-2 lg:col-span-7">
                  {filteredAssessments.map((item) => {
                    const isSelected = selectedAssessment?.id === item.id;
                    return (
                      <button
                        key={item.id}
                        type="button"
                        onClick={() => {
                          setSelectedAssessmentId(item.id);
                        }}
                        className={`rounded-xl border p-4 text-left transition-all ${
                          isSelected
                            ? 'border-royal-600 bg-royal-50/40 shadow-card ring-1 ring-royal-600/20'
                            : 'border-slate-200 bg-white hover:border-slate-300'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <Badge variant={item.category === 'comprehensive' ? 'ai' : 'royal'}>
                            {item.category_group}
                          </Badge>
                          <span className="inline-flex items-center gap-1 text-xs text-slate-500">
                            <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                            {item.estimated_minutes} min
                          </span>
                        </div>
                        <h2 className="mt-3 text-sm font-semibold text-navy-900">{item.title}</h2>
                        <p className="mt-1 text-xs leading-relaxed text-slate-600">
                          {item.description}
                        </p>
                        <p className="mt-2.5 text-[11px] font-medium text-slate-500">
                          {item.question_count} adaptive questions • Pool: {item.available_question_pool}
                        </p>
                      </button>
                    );
                  })}
                </div>

                {/* Instructions & Launch Panel */}
                <div className="min-w-0 lg:col-span-5">
                  {selectedAssessment && (
                    <Card className="sticky top-24">
                      <CardHeader>
                        <Badge variant="navy" className="w-fit">
                          <BookOpen className="h-3 w-3" aria-hidden="true" />
                          Assessment Instructions
                        </Badge>
                        <CardTitle className="mt-2">{selectedAssessment.title}</CardTitle>
                        <CardDescription>{selectedAssessment.description}</CardDescription>
                      </CardHeader>
                      <CardContent className="space-y-5">
                        <div>
                          <span className="block text-xs font-semibold uppercase tracking-wider text-slate-500">
                            Starting Experience Level
                          </span>
                          <div className="mt-2 grid grid-cols-3 gap-2">
                            {EXPERIENCE_LEVELS.map((lvl) => (
                              <button
                                key={lvl.value}
                                type="button"
                                onClick={() => {
                                  setStartingLevel(lvl.value);
                                }}
                                className={`rounded-lg border p-2.5 text-left transition-colors ${
                                  startingLevel === lvl.value
                                    ? 'border-royal-600 bg-royal-50 text-navy-900'
                                    : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                                }`}
                              >
                                <span className="block text-xs font-semibold">{lvl.label}</span>
                                <span className="mt-0.5 block text-[10px] leading-tight text-slate-500">
                                  {lvl.hint}
                                </span>
                              </button>
                            ))}
                          </div>
                        </div>

                        <ul className="space-y-2 rounded-lg border border-slate-200 bg-slate-50/70 p-3.5 text-xs text-slate-700">
                          {selectedAssessment.instructions.map((rule) => (
                            <li key={rule} className="flex items-start gap-2">
                              <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-royal-600" />
                              <span>{rule}</span>
                            </li>
                          ))}
                        </ul>

                        <Button
                          variant="primary"
                          size="lg"
                          className="w-full"
                          isLoading={actionLoading}
                          onClick={() => {
                            void handleStartAssessment(selectedAssessment.id);
                          }}
                        >
                          <PlayCircle className="h-4 w-4" aria-hidden="true" />
                          Start Adaptive Assessment
                        </Button>
                      </CardContent>
                    </Card>
                  )}
                </div>
              </div>

              {/* Persisted Skill Profile & Assessment History */}
              <div className="grid gap-6 lg:grid-cols-12">
                <Card className="lg:col-span-6">
                  <CardHeader>
                    <CardTitle className="flex items-center gap-2">
                      <Award className="h-4 w-4 text-ai-600" aria-hidden="true" />
                      Structured Skill Profile
                    </CardTitle>
                    <CardDescription>
                      Aggregated locally across your completed diagnostic sessions.
                    </CardDescription>
                  </CardHeader>
                  <CardContent>
                    {!skillProfile || skillProfile.assessments_completed === 0 ? (
                      <EmptyState
                        title="No skill profile generated yet"
                        description="Complete any assessment above to populate your multi-category skill profile."
                      />
                    ) : (
                      <div className="space-y-3">
                        <div className="flex items-center justify-between rounded-lg border border-ai-200 bg-ai-50/50 p-3.5">
                          <div>
                            <p className="text-xs font-medium text-slate-600">
                              Assessed Categories Mastery
                            </p>
                            <p className="text-xl font-bold tabular-nums text-navy-900">
                              {skillProfile.overall_mastery_score ?? 0}%
                            </p>
                          </div>
                          <Badge variant="ai">
                            {skillProfile.categories_assessed} / {skillProfile.total_categories}{' '}
                            Domains
                          </Badge>
                        </div>

                        <div className="grid gap-2 sm:grid-cols-2">
                          {skillProfile.skills.map((skill) => (
                            <div
                              key={skill.category}
                              className="flex min-w-0 items-center justify-between gap-2 rounded-lg border border-slate-200 px-3 py-2 text-xs"
                            >
                              <span className="min-w-0 truncate font-medium text-navy-900">
                                {skill.category_label}
                              </span>
                              <Badge
                                variant={
                                  skill.proficiency_score === null
                                    ? 'neutral'
                                    : skill.proficiency_score >= 75
                                      ? 'success'
                                      : skill.proficiency_score >= 50
                                        ? 'royal'
                                        : 'warning'
                                }
                              >
                                {skill.proficiency_score === null
                                  ? 'Unassessed'
                                  : `${String(skill.proficiency_score)}%`}
                              </Badge>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </CardContent>
                </Card>

                <Card className="lg:col-span-6">
                  <CardHeader>
                    <CardTitle className="flex items-center gap-2">
                      <History className="h-4 w-4 text-royal-600" aria-hidden="true" />
                      Assessment History
                    </CardTitle>
                    <CardDescription>
                      Completed assessment sessions synced with your account workspace.
                    </CardDescription>
                  </CardHeader>
                  <CardContent>
                    {history.length === 0 ? (
                      <EmptyState
                        title="No completed assessments yet"
                        description="Your completed diagnostic sessions and detailed reviews will appear here."
                      />
                    ) : (
                      <div className="space-y-2.5">
                        {history.map((entry) => {
                          const hasToken = Boolean(getSessionToken(entry.session_id));
                          return (
                            <div
                              key={entry.session_id}
                              className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 p-3.5"
                            >
                              <div>
                                <p className="text-sm font-semibold text-navy-900">
                                  {entry.assessment_title}
                                </p>
                                <p className="mt-0.5 text-xs text-slate-500">
                                  Score: {entry.overall_score}% • Level: {entry.demonstrated_level}{' '}
                                  • {entry.questions_answered}/{entry.questions_planned} answered
                                </p>
                              </div>
                              <div className="flex items-center gap-2">
                                {entry.is_incomplete && <Badge variant="warning">Incomplete</Badge>}
                                {hasToken && (
                                  <Button
                                    variant="outline"
                                    size="sm"
                                    onClick={() => {
                                      void handleOpenSavedResult(entry.session_id);
                                    }}
                                  >
                                    View Results
                                  </Button>
                                )}
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </CardContent>
                </Card>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
