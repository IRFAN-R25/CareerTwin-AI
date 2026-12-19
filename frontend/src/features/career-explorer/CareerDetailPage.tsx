import { useCallback, useEffect, useState } from 'react';
import {
  ArrowLeft,
  Bookmark,
  BookmarkCheck,
  Briefcase,
  CheckCircle2,
  ClipboardCheck,
  FolderGit2,
  GraduationCap,
} from 'lucide-react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { PageHeader } from '@/components/layout/PageHeader';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { ErrorState, PageSkeleton, PhaseNotice } from '@/components/ui/StatusStates';
import { SkillGapPanel } from '@/features/career-explorer/SkillGapPanel';
import {
  fetchCareerCatalog,
  fetchCareerDetail,
  removeSavedCareer,
  savePreferredCareer,
} from '@/services/careerService';
import {
  fetchSkillGapAnalysis,
  fetchSkillGapHistory,
  refreshSkillGapAnalysis,
} from '@/services/skillGapService';
import type {
  CareerDetailResponse,
  CareerSummaryView,
  SkillGapAnalysisResponse,
  SkillGapHistoryEntry,
} from '@/types/domain';

export function CareerDetailPage() {
  const { careerId } = useParams<{ careerId: string }>();
  const navigate = useNavigate();

  const [catalog, setCatalog] = useState<CareerSummaryView[]>([]);
  const [detail, setDetail] = useState<CareerDetailResponse | null>(null);
  const [gapAnalysis, setGapAnalysis] = useState<SkillGapAnalysisResponse | null>(null);
  const [gapHistory, setGapHistory] = useState<SkillGapHistoryEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [savingBookmark, setSavingBookmark] = useState(false);
  const [refreshingGaps, setRefreshingGaps] = useState(false);

  const loadDetail = useCallback(
    async (signal?: AbortSignal) => {
      if (!careerId) {
        return;
      }
      setLoading(true);
      setError(null);
      try {
        const [detailRes, gapRes, histRes, catalogRes] = await Promise.all([
          fetchCareerDetail(careerId, signal),
          fetchSkillGapAnalysis(careerId, signal),
          fetchSkillGapHistory(careerId, signal),
          fetchCareerCatalog(undefined, signal),
        ]);
        setDetail(detailRes);
        setGapAnalysis(gapRes);
        setGapHistory(histRes.history);
        setCatalog(catalogRes.careers);
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') {
          return;
        }
        setError(err instanceof Error ? err.message : 'Unable to load career details.');
      } finally {
        setLoading(false);
      }
    },
    [careerId],
  );

  useEffect(() => {
    const controller = new AbortController();
    void loadDetail(controller.signal);
    return () => {
      controller.abort();
    };
  }, [loadDetail]);

  const handleToggleSave = async () => {
    if (!detail) {
      return;
    }
    setSavingBookmark(true);
    try {
      if (detail.is_saved) {
        await removeSavedCareer(detail.id);
        setDetail((prev) => (prev ? { ...prev, is_saved: false } : prev));
      } else {
        await savePreferredCareer(detail.id);
        setDetail((prev) => (prev ? { ...prev, is_saved: true } : prev));
      }
    } finally {
      setSavingBookmark(false);
    }
  };

  const handleRefreshGaps = async () => {
    if (!careerId) {
      return;
    }
    setRefreshingGaps(true);
    try {
      const updated = await refreshSkillGapAnalysis(careerId);
      setGapAnalysis(updated);
      const hist = await fetchSkillGapHistory(careerId);
      setGapHistory(hist.history);
    } finally {
      setRefreshingGaps(false);
    }
  };

  if (loading) {
    return <PageSkeleton label="Loading career blueprint and skill gap analysis..." />;
  }

  if (error || !detail) {
    return (
      <div className="space-y-4">
        <Link to="/careers">
          <Button variant="outline" size="sm">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Back to Career Explorer
          </Button>
        </Link>
        <ErrorState
          title="Career not available"
          message={error ?? 'Requested career could not be found.'}
          onRetry={() => {
            void loadDetail();
          }}
        />
      </div>
    );
  }

  const alignment = detail.personalized_alignment;
  const chartData = alignment
    ? [
        { factor: 'Assessment (40%)', score: alignment.score_breakdown.assessment_alignment },
        { factor: 'Interest (25%)', score: alignment.score_breakdown.interest_alignment },
        { factor: 'Preference (15%)', score: alignment.score_breakdown.preference_alignment },
        { factor: 'Experience (10%)', score: alignment.score_breakdown.experience_alignment },
        { factor: 'Prereqs (10%)', score: alignment.score_breakdown.prerequisite_alignment },
      ]
    : [];

  return (
    <div className="space-y-6">
      <PageHeader
        title={detail.title}
        description={detail.description}
        badgeText={detail.domain}
        badgeVariant="navy"
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {catalog.length > 0 && (
              <select
                aria-label="Switch target career"
                value={detail.id}
                onChange={(e) => {
                  const nextId = e.target.value;
                  void navigate(`/careers/${nextId}`);
                }}
                className="h-8 rounded-md border border-slate-300 bg-white px-2.5 text-xs font-medium text-navy-900 focus:border-royal-600 focus:outline-none"
              >
                {catalog.map((c) => (
                  <option key={c.id} value={c.id}>
                    Target: {c.title}
                  </option>
                ))}
              </select>
            )}
            <Link to="/careers">
              <Button variant="outline" size="sm">
                <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                Back to Explorer
              </Button>
            </Link>
            <Button
              variant={detail.is_saved ? 'secondary' : 'primary'}
              size="sm"
              isLoading={savingBookmark}
              onClick={() => {
                void handleToggleSave();
              }}
            >
              {detail.is_saved ? (
                <>
                  <BookmarkCheck className="h-4 w-4" aria-hidden="true" />
                  Saved Career
                </>
              ) : (
                <>
                  <Bookmark className="h-4 w-4" aria-hidden="true" />
                  Save Career
                </>
              )}
            </Button>
          </div>
        }
      />

      {/* Phase 4 Skill Gap Analysis Section */}
      {gapAnalysis && (
        <SkillGapPanel
          analysis={gapAnalysis}
          history={gapHistory}
          refreshing={refreshingGaps}
          onRefresh={() => {
            void handleRefreshGaps();
          }}
        />
      )}

      {alignment && (
        <div className="grid gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-5">
            <CardHeader>
              <CardTitle>Career Recommendation Alignment</CardTitle>
              <CardDescription>{alignment.readiness_note}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-lg border border-royal-200 bg-royal-50/40 p-3.5">
                  <p className="text-xs font-medium text-slate-600">Alignment Score</p>
                  <p className="mt-1 text-2xl font-bold tabular-nums text-navy-900">
                    {alignment.alignment_score}%
                  </p>
                </div>
                <div className="rounded-lg border border-ai-200 bg-ai-50/40 p-3.5">
                  <p className="text-xs font-medium text-slate-600">Evidence Coverage</p>
                  <p className="mt-1 text-2xl font-bold tabular-nums text-ai-700">
                    {alignment.evidence_coverage}%
                  </p>
                </div>
              </div>

              <ul className="space-y-2 text-xs text-slate-700">
                {alignment.explanation_reasons.map((reason) => (
                  <li key={reason} className="flex items-start gap-2">
                    <CheckCircle2
                      className="mt-0.5 h-3.5 w-3.5 shrink-0 text-royal-600"
                      aria-hidden="true"
                    />
                    <span>{reason}</span>
                  </li>
                ))}
              </ul>

              {alignment.recommended_next_assessments.length > 0 && (
                <div className="rounded-lg border border-amber-200 bg-amber-50/70 p-3 text-xs text-amber-950">
                  <p className="font-semibold">Recommended Next Assessments</p>
                  <p className="mt-1">{alignment.recommended_next_assessments.join(', ')}</p>
                  <Link
                    to="/assessments"
                    className="mt-2 inline-flex items-center gap-1 font-semibold text-royal-700 underline"
                  >
                    <ClipboardCheck className="h-3.5 w-3.5" aria-hidden="true" />
                    Go to Assessments
                  </Link>
                </div>
              )}

              {gapAnalysis?.roadmap_handoff && (
                <div className="rounded-lg border border-royal-200 bg-royal-50/60 p-3 text-xs text-navy-900">
                  <p className="font-semibold">Preparation Roadmap Preview</p>
                  <p className="mt-1 text-slate-700">
                    Focus areas: {gapAnalysis.roadmap_handoff.foundational_first_skills.slice(0, 3).join(', ') || detail.title} ({String(gapAnalysis.roadmap_handoff.daily_learning_minutes)} min/day)
                  </p>
                  <Link
                    to="/roadmap"
                    className="mt-2 inline-flex items-center gap-1 font-semibold text-royal-700 underline"
                  >
                    Open Adaptive Learning Plan
                  </Link>
                </div>
              )}
            </CardContent>
          </Card>

          <Card className="lg:col-span-7">
            <CardHeader>
              <CardTitle>Transparent Recommendation Breakdown</CardTitle>
              <CardDescription>
                Weighted components contributing to your career recommendation score.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={chartData}
                    margin={{ top: 8, right: 12, left: -12, bottom: 0 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="factor" tick={{ fontSize: 11, fill: '#475569' }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#475569' }} />
                    <Tooltip />
                    <Bar
                      dataKey="score"
                      name="Component Score (%)"
                      fill="#1D4ED8"
                      radius={[4, 4, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {/* Skill Weights, Responsibilities, Projects & Objectives */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Required Technical Skills &amp; Importance Weights</CardTitle>
            <CardDescription>
              Weights show relative importance in deterministic alignment and gap scoring.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {detail.required_technical_skills.map((req) => (
              <div
                key={req.skill}
                className="flex items-center justify-between rounded-lg border border-slate-200 px-3.5 py-2.5 text-sm"
              >
                <span className="font-medium text-navy-900">{req.skill}</span>
                <Badge variant="royal">{Math.round(req.weight * 100)}% weight</Badge>
              </div>
            ))}

            <div className="pt-2">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Relevant Soft Skills
              </h3>
              <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-slate-700">
                {detail.relevant_soft_skills.map((soft) => (
                  <li key={soft}>{soft}</li>
                ))}
              </ul>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Briefcase className="h-4 w-4 text-royal-600" aria-hidden="true" />
              Typical Responsibilities &amp; Prerequisites
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Foundational Prerequisites
              </h3>
              <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-slate-700">
                {detail.foundational_prerequisites.map((prereq) => (
                  <li key={prereq}>{prereq}</li>
                ))}
              </ul>
            </div>

            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Typical Responsibilities
              </h3>
              <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-slate-700">
                {detail.typical_responsibilities.map((resp) => (
                  <li key={resp}>{resp}</li>
                ))}
              </ul>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <FolderGit2 className="h-4 w-4 text-ai-600" aria-hidden="true" />
              Suitable Beginner Projects
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="space-y-2 text-sm text-slate-700">
              {detail.beginner_projects.map((proj) => (
                <li
                  key={proj}
                  className="rounded-lg border border-slate-200 bg-slate-50/60 px-3.5 py-2.5 text-xs"
                >
                  {proj}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <GraduationCap className="h-4 w-4 text-royal-600" aria-hidden="true" />
              Career-Specific Learning Objectives
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <ul className="space-y-2 text-xs text-slate-700">
              {detail.learning_objectives.map((obj) => (
                <li
                  key={obj}
                  className="rounded-lg border border-royal-100 bg-royal-50/40 px-3.5 py-2.5"
                >
                  {obj}
                </li>
              ))}
            </ul>
            <PhaseNotice message="Alignment and skill gap scores are educational guidance, not job placement probabilities or salary predictions." />
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
