import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  ArrowRight,
  Bookmark,
  BookmarkCheck,
  Compass,
  GitCompare,
  RefreshCw,
  Search,
  Sparkles,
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
import { PageHeader } from '@/components/layout/PageHeader';
import { AIModeBadge } from '@/components/ui/AIModeBadge';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { EmptyState, ErrorState, PageSkeleton, PhaseNotice } from '@/components/ui/StatusStates';
import {
  compareCareers,
  fetchRecommendations,
  refreshRecommendations,
  removeSavedCareer,
  savePreferredCareer,
} from '@/services/careerService';
import type {
  CareerCompareResponse,
  CareerRecommendationItem,
  RecommendationListResponse,
} from '@/types/domain';

type ExplorerTab = 'recommended' | 'all' | 'saved' | 'compare';

export function CareerExplorerPage() {
  const [activeTab, setActiveTab] = useState<ExplorerTab>('recommended');
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedDomain, setSelectedDomain] = useState('All');
  const [selectedSkill, setSelectedSkill] = useState('All');
  const [selectedCareerId, setSelectedCareerId] = useState<string>('');
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [compareResult, setCompareResult] = useState<CareerCompareResponse | null>(null);
  const [comparing, setComparing] = useState(false);

  const [data, setData] = useState<RecommendationListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadRecommendations = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchRecommendations(signal);
      setData(res);
      setSelectedCareerId((prev) => prev || res.recommendations[0]?.career_id || '');
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        return;
      }
      setError(err instanceof Error ? err.message : 'Unable to load career recommendations.');
    } finally {
      if (!signal?.aborted) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void loadRecommendations(controller.signal);
    return () => {
      controller.abort();
    };
  }, [loadRecommendations]);

  const handleRefresh = async () => {
    setRefreshing(true);
    setError(null);
    try {
      const res = await refreshRecommendations();
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to refresh recommendations.');
    } finally {
      setRefreshing(false);
    }
  };

  const handleToggleSave = async (item: CareerRecommendationItem) => {
    try {
      if (item.is_saved) {
        await removeSavedCareer(item.career_id);
      } else {
        await savePreferredCareer(item.career_id);
      }
      setData((prev) => {
        if (!prev) {
          return prev;
        }
        return {
          ...prev,
          recommendations: prev.recommendations.map((rec) =>
            rec.career_id === item.career_id ? { ...rec, is_saved: !rec.is_saved } : rec,
          ),
        };
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not update saved career.');
    }
  };

  const toggleCompareSelection = (careerId: string) => {
    setCompareIds((prev) => {
      if (prev.includes(careerId)) {
        return prev.filter((id) => id !== careerId);
      }
      if (prev.length >= 3) {
        return [...prev.slice(1), careerId];
      }
      return [...prev, careerId];
    });
  };

  const handleRunComparison = async () => {
    if (compareIds.length < 2) {
      return;
    }
    setComparing(true);
    setError(null);
    try {
      const res = await compareCareers(compareIds);
      setCompareResult(res);
      setActiveTab('compare');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Comparison failed.');
    } finally {
      setComparing(false);
    }
  };

  const allCareers = useMemo(() => data?.recommendations ?? [], [data]);

  const domains = useMemo(
    () => ['All', ...new Set(allCareers.map((item) => item.domain))],
    [allCareers],
  );

  const skillOptions = useMemo(() => {
    const skills = new Set<string>();
    for (const item of allCareers) {
      for (const s of [
        ...item.verified_matched_skills,
        ...item.self_reported_matched_skills,
        ...item.missing_skills,
        ...item.unassessed_skills,
      ]) {
        skills.add(s);
      }
    }
    return ['All', ...Array.from(skills).sort((a, b) => a.localeCompare(b))];
  }, [allCareers]);

  const visibleCareers = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    let base = allCareers;

    if (activeTab === 'saved') {
      base = base.filter((c) => c.is_saved);
    } else if (activeTab === 'all') {
      base = [...base].sort((a, b) => a.title.localeCompare(b.title));
    }

    return base.filter((item) => {
      const matchesDomain = selectedDomain === 'All' || item.domain === selectedDomain;
      const itemSkills = [
        ...item.verified_matched_skills,
        ...item.self_reported_matched_skills,
        ...item.missing_skills,
        ...item.unassessed_skills,
      ];
      const matchesSkill = selectedSkill === 'All' || itemSkills.includes(selectedSkill);
      const matchesQuery =
        !query ||
        item.title.toLowerCase().includes(query) ||
        item.description.toLowerCase().includes(query) ||
        itemSkills.some((s) => s.toLowerCase().includes(query));
      return matchesDomain && matchesSkill && matchesQuery;
    });
  }, [allCareers, activeTab, searchQuery, selectedDomain, selectedSkill]);

  const activeCareer =
    visibleCareers.find((c) => c.career_id === selectedCareerId) ?? visibleCareers[0] ?? null;

  const breakdownChartData = activeCareer
    ? [
        { name: 'Assess (40%)', value: activeCareer.score_breakdown.assessment_alignment },
        { name: 'Interest (25%)', value: activeCareer.score_breakdown.interest_alignment },
        { name: 'Pref (15%)', value: activeCareer.score_breakdown.preference_alignment },
        { name: 'Exp (10%)', value: activeCareer.score_breakdown.experience_alignment },
        { name: 'Prereq (10%)', value: activeCareer.score_breakdown.prerequisite_alignment },
      ]
    : [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Career Explorer & Recommendations"
        description="Explainable hybrid alignment across 15 curated career paths combining assessments, interests, and profile goals."
        badgeText={data?.ai_provider_active ? 'Hybrid AI Enhanced' : 'Rule-Based Hybrid Engine'}
        badgeVariant="ai"
        actions={
          <div className="flex flex-wrap gap-2">
            {compareIds.length >= 2 && (
              <Button
                variant="secondary"
                size="sm"
                isLoading={comparing}
                onClick={() => {
                  void handleRunComparison();
                }}
              >
                <GitCompare className="h-4 w-4" aria-hidden="true" />
                Compare ({compareIds.length})
              </Button>
            )}
            <Button
              variant="outline"
              size="sm"
              isLoading={refreshing}
              onClick={() => {
                void handleRefresh();
              }}
            >
              <RefreshCw className="h-4 w-4" aria-hidden="true" />
              Refresh Recommendations
            </Button>
          </div>
        }
      />

      {loading && <PageSkeleton label="Computing personalized career alignment..." />}
      {error && (
        <ErrorState
          title="Career Explorer Notice"
          message={error}
          onRetry={() => {
            void loadRecommendations();
          }}
        />
      )}

      {!loading && data && (
        <>
          {!data.profile_configured && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-royal-200 bg-royal-50/70 px-4 py-3 text-xs text-navy-900">
              <span>
                Your student career profile is not configured yet. Complete onboarding to add
                interests, preferred roles, and self-reported skills.
              </span>
              <Link to="/onboarding">
                <Button variant="primary" size="sm">
                  Complete Onboarding
                </Button>
              </Link>
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-2">
            <PhaseNotice message={`${data.ai_provider_label}. ${data.disclaimer}`} />
            <AIModeBadge
              mode={data.ai_mode}
              label={data.ai_mode_label}
              fallbackUsed={data.ai_fallback_used}
            />
          </div>

          {/* Mode Tabs & Filters */}
          <Card>
            <CardContent className="space-y-4 p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap gap-1.5" role="tablist" aria-label="Explorer views">
                  {(
                    [
                      { id: 'recommended', label: `Recommended (${String(allCareers.length)})` },
                      { id: 'all', label: 'Explore All Careers' },
                      {
                        id: 'saved',
                        label: `Saved (${String(allCareers.filter((c) => c.is_saved).length)})`,
                      },
                      { id: 'compare', label: `Compare (${String(compareIds.length)}/3)` },
                    ] as const
                  ).map((tab) => (
                    <button
                      key={tab.id}
                      type="button"
                      role="tab"
                      aria-selected={activeTab === tab.id}
                      onClick={() => {
                        setActiveTab(tab.id);
                        if (tab.id === 'compare' && compareIds.length >= 2 && !compareResult) {
                          void handleRunComparison();
                        }
                      }}
                      className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                        activeTab === tab.id
                          ? 'border-navy-900 bg-navy-900 text-white'
                          : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                      }`}
                    >
                      {tab.label}
                    </button>
                  ))}
                </div>

                <span className="text-xs text-slate-500">
                  Assessments completed: {data.assessments_completed}
                </span>
              </div>

              {activeTab !== 'compare' && (
                <div className="space-y-3">
                  <div className="grid gap-3 sm:grid-cols-12">
                    <div className="relative sm:col-span-8">
                      <Search
                        className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400"
                        aria-hidden="true"
                      />
                      <input
                        type="search"
                        aria-label="Search career roles or skills"
                        value={searchQuery}
                        onChange={(e) => {
                          setSearchQuery(e.target.value);
                        }}
                        placeholder="Search 15 careers by title or skill (e.g., Python, AI, Security, Data)..."
                        className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-royal-600 focus:outline-none focus:ring-2 focus:ring-royal-100"
                      />
                    </div>

                    <select
                      aria-label="Filter by required skill"
                      value={selectedSkill}
                      onChange={(e) => {
                        setSelectedSkill(e.target.value);
                      }}
                      className="sm:col-span-4 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-navy-900 focus:border-royal-600 focus:outline-none"
                    >
                      {skillOptions.map((sk) => (
                        <option key={sk} value={sk}>
                          {sk === 'All' ? 'Skill: All' : `Skill: ${sk}`}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div
                    className="flex flex-wrap items-center gap-1.5"
                    role="group"
                    aria-label="Domain filter"
                  >
                    {domains.map((domain) => (
                      <button
                        key={domain}
                        type="button"
                        onClick={() => {
                          setSelectedDomain(domain);
                        }}
                        className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                          selectedDomain === domain
                            ? 'border-royal-600 bg-royal-600 text-white'
                            : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                        }`}
                      >
                        {domain}
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Compare View */}
          {activeTab === 'compare' && (
            <div className="space-y-4">
              {compareIds.length < 2 || !compareResult ? (
                <EmptyState
                  title="Select 2 to 3 careers to compare"
                  description="Use the 'Compare' toggle on any career card in Recommended or Explore All view, then click Compare."
                  icon={<GitCompare className="h-5 w-5" aria-hidden="true" />}
                  action={
                    <Button
                      variant="primary"
                      size="sm"
                      onClick={() => {
                        setActiveTab('recommended');
                      }}
                    >
                      Browse Recommended Careers
                    </Button>
                  }
                />
              ) : (
                <div className="space-y-4">
                  <div className="flex flex-wrap gap-2">
                    {compareResult.comparison_notes.map((note) => (
                      <Badge key={note} variant="ai">
                        {note}
                      </Badge>
                    ))}
                  </div>
                  <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                    {compareResult.compared_careers.map((item) => {
                      const align = item.personalized_alignment;
                      return (
                        <Card key={item.id}>
                          <CardHeader>
                            <Badge variant="navy" className="w-fit">
                              {item.domain}
                            </Badge>
                            <CardTitle className="mt-2">{item.title}</CardTitle>
                            <CardDescription>{item.description}</CardDescription>
                          </CardHeader>
                          <CardContent className="space-y-3 text-xs">
                            <div className="grid grid-cols-2 gap-2">
                              <div className="rounded-lg border border-royal-200 bg-royal-50/40 p-2.5">
                                <span className="text-slate-500">Alignment</span>
                                <p className="text-lg font-bold tabular-nums text-navy-900">
                                  {align?.alignment_score ?? 0}%
                                </p>
                              </div>
                              <div className="rounded-lg border border-ai-200 bg-ai-50/40 p-2.5">
                                <span className="text-slate-500">Evidence</span>
                                <p className="text-lg font-bold tabular-nums text-ai-700">
                                  {align?.evidence_coverage ?? 0}%
                                </p>
                              </div>
                            </div>
                            <div>
                              <p className="font-semibold text-navy-900">Prerequisites</p>
                              <ul className="mt-1 list-disc space-y-0.5 pl-4 text-slate-600">
                                {item.foundational_prerequisites.map((p) => (
                                  <li key={p}>{p}</li>
                                ))}
                              </ul>
                            </div>
                            <div>
                              <p className="font-semibold text-navy-900">Starter Project</p>
                              <p className="mt-1 text-slate-600">{item.beginner_projects[0]}</p>
                            </div>
                            <Link to={`/careers/${item.id}`} className="block pt-1">
                              <Button variant="outline" size="sm" className="w-full">
                                Full Career Details
                              </Button>
                            </Link>
                          </CardContent>
                        </Card>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* List + Explainability View */}
          {activeTab !== 'compare' && (
            <>
              {visibleCareers.length === 0 ? (
                <EmptyState
                  title="No matching career paths"
                  description="Try resetting your filters or bookmarking a career first."
                  icon={<Compass className="h-5 w-5" aria-hidden="true" />}
                  action={
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => {
                        setSearchQuery('');
                        setSelectedDomain('All');
                        setActiveTab('recommended');
                      }}
                    >
                      Reset Filters
                    </Button>
                  }
                />
              ) : (
                <div className="grid gap-6 lg:grid-cols-12">
                  {/* Left: Career Cards */}
                  <div className="min-w-0 space-y-3 lg:col-span-7">
                    {visibleCareers.map((item) => {
                      const isSelected = activeCareer?.career_id === item.career_id;
                      const inCompare = compareIds.includes(item.career_id);
                      const evidenceBadge =
                        item.evidence_status === 'strong'
                          ? 'success'
                          : item.evidence_status === 'partial'
                            ? 'warning'
                            : 'neutral';

                      return (
                        <div
                          key={item.career_id}
                          className={`rounded-xl border bg-white p-5 transition-all ${
                            isSelected
                              ? 'border-royal-600 shadow-elevated ring-1 ring-royal-600/20'
                              : 'border-slate-200 shadow-card hover:border-slate-300'
                          }`}
                        >
                          <div className="flex flex-wrap items-start justify-between gap-3">
                            <button
                              type="button"
                              onClick={() => {
                                setSelectedCareerId(item.career_id);
                              }}
                              className="min-w-0 flex-1 text-left"
                            >
                              <div className="flex flex-wrap items-center gap-2">
                                <Badge variant="navy">#{item.rank}</Badge>
                                <h2 className="text-base font-semibold text-navy-900">
                                  {item.title}
                                </h2>
                                <Badge variant={evidenceBadge}>
                                  Evidence: {item.evidence_coverage}% ({item.evidence_status})
                                </Badge>
                              </div>
                              <p className="mt-1 text-xs text-slate-500">{item.domain}</p>
                            </button>

                            <div className="flex items-center gap-2">
                              <span className="rounded-lg border border-royal-200 bg-royal-50 px-2.5 py-1 text-sm font-bold tabular-nums text-royal-700">
                                {item.alignment_score}%
                              </span>
                              <button
                                type="button"
                                aria-label={
                                  item.is_saved
                                    ? `Remove ${item.title} from saved`
                                    : `Save ${item.title}`
                                }
                                onClick={() => {
                                  void handleToggleSave(item);
                                }}
                                className={`rounded-lg border p-2 transition-colors ${
                                  item.is_saved
                                    ? 'border-ai-300 bg-ai-50 text-ai-700'
                                    : 'border-slate-200 bg-white text-slate-500 hover:bg-slate-50'
                                }`}
                              >
                                {item.is_saved ? (
                                  <BookmarkCheck className="h-4 w-4" aria-hidden="true" />
                                ) : (
                                  <Bookmark className="h-4 w-4" aria-hidden="true" />
                                )}
                              </button>
                            </div>
                          </div>

                          <p className="mt-2.5 text-sm text-slate-600">{item.description}</p>

                          <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
                            <div className="flex flex-wrap gap-1.5">
                              {item.verified_matched_skills.slice(0, 2).map((s) => (
                                <Badge key={s} variant="success">
                                  Verified: {s}
                                </Badge>
                              ))}
                              {item.unassessed_skills.slice(0, 2).map((s) => (
                                <Badge key={s} variant="neutral">
                                  Unknown: {s}
                                </Badge>
                              ))}
                            </div>

                            <div className="flex items-center gap-2">
                              <button
                                type="button"
                                onClick={() => {
                                  toggleCompareSelection(item.career_id);
                                }}
                                className={`rounded-md border px-2.5 py-1 text-xs font-medium transition-colors ${
                                  inCompare
                                    ? 'border-navy-900 bg-navy-900 text-white'
                                    : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                                }`}
                              >
                                {inCompare ? 'Selected to Compare' : '+ Compare'}
                              </button>
                              <Link
                                to={`/careers/${item.career_id}`}
                                className="inline-flex items-center gap-1 text-xs font-semibold text-royal-600 hover:text-royal-700"
                              >
                                Details
                                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                              </Link>
                            </div>
                          </div>
                        </div>
                      );
                    })}
                  </div>

                  {/* Right: Explainability & Visualization Panel */}
                  <div className="min-w-0 lg:col-span-5">
                    {activeCareer && (
                      <Card className="sticky top-24">
                        <CardHeader>
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <Badge variant="ai">
                              <Sparkles className="h-3 w-3" aria-hidden="true" />
                              Explainability Breakdown
                            </Badge>
                            <span className="text-sm font-bold tabular-nums text-navy-900">
                              {activeCareer.alignment_score}% Alignment
                            </span>
                          </div>
                          <CardTitle className="mt-2">{activeCareer.title}</CardTitle>
                          <CardDescription>{activeCareer.readiness_note}</CardDescription>
                        </CardHeader>
                        <CardContent className="space-y-5">
                          <div className="h-48 w-full">
                            <ResponsiveContainer width="100%" height="100%">
                              <BarChart
                                data={breakdownChartData}
                                margin={{ top: 6, right: 8, left: -18, bottom: 0 }}
                              >
                                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                                <XAxis dataKey="name" tick={{ fontSize: 10, fill: '#475569' }} />
                                <YAxis domain={[0, 100]} tick={{ fontSize: 10, fill: '#475569' }} />
                                <Tooltip />
                                <Bar
                                  dataKey="value"
                                  name="Component Score (%)"
                                  fill="#1D4ED8"
                                  radius={[4, 4, 0, 0]}
                                />
                              </BarChart>
                            </ResponsiveContainer>
                          </div>

                          <div className="rounded-xl border border-ai-200 bg-ai-50/50 p-3.5">
                            <h3 className="text-xs font-semibold uppercase tracking-wider text-ai-700">
                              Why This Career Was Recommended
                            </h3>
                            <ul className="mt-2 space-y-1.5 text-xs leading-relaxed text-slate-700">
                              {activeCareer.explanation_reasons.map((reason) => (
                                <li key={reason} className="flex items-start gap-2">
                                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-ai-600" />
                                  <span>{reason}</span>
                                </li>
                              ))}
                            </ul>
                            {activeCareer.ai_personalized_explanation && (
                              <p className="mt-2 border-t border-ai-200 pt-2 text-xs text-navy-900">
                                {activeCareer.ai_personalized_explanation}
                              </p>
                            )}
                            {activeCareer.ai_insights && (
                              <div className="mt-2 space-y-1.5 border-t border-ai-200 pt-2 text-[11px] text-slate-700">
                                <p>
                                  <span className="font-semibold text-navy-900">Challenges: </span>
                                  {activeCareer.ai_insights.learning_challenges}
                                </p>
                                <p>
                                  <span className="font-semibold text-navy-900">Reassessment Impact: </span>
                                  {activeCareer.ai_insights.reassessment_impact_note}
                                </p>
                                {activeCareer.ai_insights.alternative_career_ids.length > 0 && (
                                  <p>
                                    <span className="font-semibold text-navy-900">Alternatives: </span>
                                    {activeCareer.ai_insights.alternative_career_ids
                                      .map((altId) => {
                                        const match = data.recommendations.find(
                                          (r) => r.career_id === altId,
                                        );
                                        if (match) return match.title;
                                        return altId
                                          .split('_')
                                          .map((part) =>
                                            part ? part.charAt(0).toUpperCase() + part.slice(1) : '',
                                          )
                                          .join(' ');
                                      })
                                      .join(', ')}
                                  </p>
                                )}
                                <p className="italic text-slate-500">
                                  {activeCareer.ai_insights.limitations}
                                </p>
                              </div>
                            )}
                          </div>

                          <div className="space-y-2 text-xs">
                            {activeCareer.self_reported_matched_skills.length > 0 && (
                              <div>
                                <span className="font-semibold text-navy-900">
                                  Self-Reported Matches:{' '}
                                </span>
                                <span className="text-slate-600">
                                  {activeCareer.self_reported_matched_skills.join(', ')}
                                </span>
                              </div>
                            )}
                            {activeCareer.missing_skills.length > 0 && (
                              <div>
                                <span className="font-semibold text-rose-700">
                                  Assessed Skill Gaps:{' '}
                                </span>
                                <span className="text-slate-600">
                                  {activeCareer.missing_skills.join(', ')}
                                </span>
                              </div>
                            )}
                            {activeCareer.unassessed_skills.length > 0 && (
                              <div>
                                <span className="font-semibold text-slate-700">
                                  Unassessed (Unknown):{' '}
                                </span>
                                <span className="text-slate-600">
                                  {activeCareer.unassessed_skills.join(', ')}
                                </span>
                              </div>
                            )}
                          </div>

                          <div className="flex flex-wrap gap-2">
                            <Link to={`/careers/${activeCareer.career_id}`} className="flex-1">
                              <Button variant="primary" className="w-full" size="sm">
                                Career Blueprint
                              </Button>
                            </Link>
                            <Link to="/assessments" className="flex-1">
                              <Button variant="outline" className="w-full" size="sm">
                                Verify Skills
                              </Button>
                            </Link>
                          </div>
                        </CardContent>
                      </Card>
                    )}
                  </div>
                </div>
              )}
            </>
          )}
        </>
      )}
    </div>
  );
}
