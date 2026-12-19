import { useEffect, useState } from 'react';
import {
  ArrowRight,
  Bot,
  BrainCircuit,
  CheckCircle2,
  ClipboardCheck,
  Compass,
  FileSearch,
  Layers,
  Map,
  MessageSquareCode,
  ShieldCheck,
  Sparkles,
  Target,
  TrendingUp,
  XCircle,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent } from '@/components/ui/Card';

const INITIAL_STAGE = {
  step: '01',
  title: 'Assess',
  icon: ClipboardCheck,
  summary: 'Measure verified mastery across 8 foundational domains with adaptive difficulty.',
  outputLabel: 'Signal Emitted',
  outputValue: 'Verified skill scores + unassessed topic markers',
  nextHint: 'Feeds objective evidence into career ranking',
};

const INTELLIGENCE_STAGES = [
  INITIAL_STAGE,
  {
    step: '02',
    title: 'Recommend',
    icon: Compass,
    summary: 'Rank 15 curated technology careers using transparent weighted scoring.',
    outputLabel: 'Signal Emitted',
    outputValue: 'Explainable role alignment + evidence coverage %',
    nextHint: 'Maps role requirements to your verified strengths',
  },
  {
    step: '03',
    title: 'Learn',
    icon: Map,
    summary: 'Build weekly milestones paced to your actual daily study budget and prerequisites.',
    outputLabel: 'Signal Emitted',
    outputValue: 'Prioritized daily tasks & portfolio project checkpoints',
    nextHint: 'Tracks completion without resetting prior work',
  },
  {
    step: '04',
    title: 'Improve',
    icon: MessageSquareCode,
    summary: 'Practice technical & HR mock interviews and analyze resumes without storing PII.',
    outputLabel: 'Signal Emitted',
    outputValue: 'Rubric coverage feedback + missing role keywords',
    nextHint: 'Surfaces interview weak spots back into study targets',
  },
  {
    step: '05',
    title: 'Adapt',
    icon: TrendingUp,
    summary: 'Reassess weak areas to automatically recalibrate career rankings and roadmap versions.',
    outputLabel: 'Signal Emitted',
    outputValue: 'Versioned roadmap diff + updated AI Mentor context',
    nextHint: 'Closes the continuous loop back to Assessment',
  },
];

const CONVENTIONAL_VS_CAREERTWIN = [
  {
    aspect: 'Skill Evaluation',
    conventional: 'Static self-reported checklists or one-off quizzes.',
    careertwin: 'Adaptive difficulty engine separating verified scores from unassessed topics.',
  },
  {
    aspect: 'Career Matching',
    conventional: 'Opaque single scores or fabricated salary/placement claims.',
    careertwin: 'Transparent 5-factor formula with exact evidence coverage percentages.',
  },
  {
    aspect: 'Study Planning',
    conventional: 'Generic PDF syllabi that break when you progress unevenly.',
    careertwin: 'Time-budgeted roadmaps that adapt on reassessment while keeping done tasks.',
  },
  {
    aspect: 'AI Guidance & Privacy',
    conventional: 'Unbounded chatbots that store uploaded resumes and guess history.',
    careertwin: 'Grounded AI Mentor citing verified evidence IDs; zero stored resume contact PII.',
  },
];

export function LandingPage() {
  const [activeStageIdx, setActiveStageIdx] = useState(0);
  const [loopPaused, setLoopPaused] = useState(false);

  useEffect(() => {
    if (loopPaused) return;
    if (
      typeof window !== 'undefined' &&
      typeof window.matchMedia === 'function' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches
    ) {
      return;
    }
    const timer = window.setInterval(() => {
      setActiveStageIdx((prev) => (prev + 1) % INTELLIGENCE_STAGES.length);
    }, 3400);
    return () => {
      window.clearInterval(timer);
    };
  }, [loopPaused]);

  const activeStage = INTELLIGENCE_STAGES[activeStageIdx] ?? INITIAL_STAGE;
  const ActiveStageIcon = activeStage.icon;

  return (
    <div className="ct-page-enter">
      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-slate-200 bg-white bg-subtle-grid">
        <div className="mx-auto grid max-w-7xl gap-8 px-4 py-12 sm:px-6 lg:grid-cols-12 lg:items-center lg:gap-10 lg:px-8 lg:py-16">
          <div className="lg:col-span-6">
            <Badge variant="ai" className="mb-4">
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              Adaptive Career Intelligence Platform
            </Badge>
            <h1 className="text-3xl font-bold tracking-tight text-navy-900 sm:text-[42px] sm:leading-[1.12] lg:text-[46px]">
              Career guidance that adapts as your skills grow.
            </h1>
            <p className="mt-4 max-w-xl text-base leading-relaxed text-slate-600 sm:text-[17px]">
              CareerTwin AI unifies adaptive skill assessments, explainable career recommendations,
              personalized learning roadmaps, mock interviews, and grounded AI mentoring into one
              evidence-driven student workspace.
            </p>

            <div className="mt-7 flex flex-wrap items-center gap-3">
              <Link to="/onboarding">
                <Button variant="primary" size="lg">
                  Get Started
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Button>
              </Link>
              <a href="#product-preview">
                <Button variant="secondary" size="lg">
                  Explore Platform
                </Button>
              </a>
              <Link to="/auth/sign-in">
                <Button variant="outline" size="lg">
                  Sign In
                </Button>
              </Link>
            </div>

            <div className="mt-7 grid gap-2.5 text-xs text-slate-600 sm:grid-cols-3">
              <div className="flex items-center gap-2 rounded-lg border border-slate-200/80 bg-white/90 px-3 py-2 shadow-subtle">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-royal-600" aria-hidden="true" />
                <span className="font-medium text-navy-900">15 Curated Career Paths</span>
              </div>
              <div className="flex items-center gap-2 rounded-lg border border-slate-200/80 bg-white/90 px-3 py-2 shadow-subtle">
                <ShieldCheck className="h-4 w-4 shrink-0 text-ai-600" aria-hidden="true" />
                <span className="font-medium text-navy-900">Zero Fabricated Scores</span>
              </div>
              <div className="flex items-center gap-2 rounded-lg border border-slate-200/80 bg-white/90 px-3 py-2 shadow-subtle">
                <Layers className="h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />
                <span className="font-medium text-navy-900">8 Adaptive Domains</span>
              </div>
            </div>
          </div>

          {/* Interactive 5-Stage Intelligence Loop */}
          <div
            className="lg:col-span-6"
            onMouseEnter={() => {
              setLoopPaused(true);
            }}
            onMouseLeave={() => {
              setLoopPaused(false);
            }}
          >
            <Card className="border-slate-200/90 bg-white shadow-elevated">
              <CardContent className="p-5 sm:p-6">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-4">
                  <div className="flex items-center gap-2.5">
                    <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-navy-900 text-white">
                      <BrainCircuit className="h-5 w-5 text-ai-200" aria-hidden="true" />
                    </div>
                    <div>
                      <p className="text-sm font-semibold text-navy-900">
                        Continuous Intelligence Loop
                      </p>
                      <p className="text-xs text-slate-500">
                        Interactive 5-Stage Career Architecture — click any stage
                      </p>
                    </div>
                  </div>
                  <Badge variant="ai">
                    Stage {activeStage.step} / 05
                  </Badge>
                </div>

                {/* Connected 5-stage horizontal interactive rail */}
                <div
                  role="tablist"
                  aria-label="Continuous Intelligence Loop Stages"
                  className="mt-4 grid grid-cols-5 gap-1.5"
                >
                  {INTELLIGENCE_STAGES.map((stage, idx) => {
                    const StageIcon = stage.icon;
                    const isActive = idx === activeStageIdx;
                    return (
                      <button
                        key={stage.step}
                        type="button"
                        role="tab"
                        aria-selected={isActive}
                        onClick={() => {
                          setActiveStageIdx(idx);
                          setLoopPaused(true);
                        }}
                        className={`group flex flex-col items-center rounded-xl border px-1.5 py-2.5 text-center transition-all duration-200 ${
                          isActive
                            ? 'border-royal-600 bg-navy-900 text-white shadow-sm'
                            : 'border-slate-200 bg-slate-50/70 text-slate-600 hover:border-royal-200 hover:bg-royal-50/50 hover:text-navy-900'
                        }`}
                      >
                        <StageIcon
                          className={`h-4 w-4 transition-transform duration-200 ${
                            isActive ? 'scale-110 text-ai-200' : 'text-slate-500 group-hover:text-royal-600'
                          }`}
                          aria-hidden="true"
                        />
                        <span className="mt-1.5 text-[11px] font-semibold leading-tight">
                          {stage.title}
                        </span>
                      </button>
                    );
                  })}
                </div>

                {/* Progress connector bar */}
                <div className="mt-3 h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-navy-900 via-royal-600 to-ai-600 transition-[width] duration-300 ease-out"
                    style={{ width: `${String(((activeStageIdx + 1) / INTELLIGENCE_STAGES.length) * 100)}%` }}
                  />
                </div>

                {/* Active Stage Detail Card */}
                <div
                  role="tabpanel"
                  className="mt-4 rounded-xl border border-slate-200 bg-slate-50/70 p-4 transition-all duration-200"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-start gap-3">
                      <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-royal-50 text-royal-600">
                        <ActiveStageIcon className="h-4 w-4" aria-hidden="true" />
                      </div>
                      <div>
                        <p className="text-sm font-bold text-navy-900">
                          {activeStage.step}. {activeStage.title}
                        </p>
                        <p className="mt-1 text-xs leading-relaxed text-slate-600 sm:text-sm">
                          {activeStage.summary}
                        </p>
                      </div>
                    </div>
                  </div>

                  <div className="mt-3 grid gap-2 border-t border-slate-200/80 pt-3 sm:grid-cols-2">
                    <div className="rounded-lg bg-white px-3 py-2">
                      <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                        {activeStage.outputLabel}
                      </p>
                      <p className="mt-0.5 text-xs font-medium text-navy-900">
                        {activeStage.outputValue}
                      </p>
                    </div>
                    <div className="rounded-lg bg-white px-3 py-2">
                      <p className="text-[10px] font-semibold uppercase tracking-wider text-ai-600">
                        Loop Feedback
                      </p>
                      <p className="mt-0.5 text-xs font-medium text-slate-700">
                        {activeStage.nextHint}
                      </p>
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      </section>

      {/* Realistic Product Workspace Preview */}
      <section id="product-preview" className="border-b border-slate-200 bg-slate-50/70 py-14 lg:py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
            <div>
              <Badge variant="warning">Interactive Product Preview • Sample Demonstration Data</Badge>
              <h2 className="mt-2.5 text-2xl font-bold tracking-tight text-navy-900 sm:text-3xl">
                Inside the CareerTwin Student Workspace
              </h2>
              <p className="mt-1.5 max-w-2xl text-sm text-slate-600">
                Sample illustrative student view demonstrating how verified skill evidence, target
                gaps, study milestones, and AI Mentor reasoning appear once you begin.
              </p>
            </div>
            <Link to="/auth/sign-up">
              <Button variant="primary" size="md">
                Create Free Student Account
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </Link>
          </div>

          <Card className="mt-7 overflow-hidden border-slate-200 bg-white shadow-elevated">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-navy-900 px-4 py-2.5 text-xs text-white">
              <div className="flex items-center gap-2">
                <span className="h-2.5 w-2.5 rounded-full bg-rose-400" aria-hidden="true" />
                <span className="h-2.5 w-2.5 rounded-full bg-amber-300" aria-hidden="true" />
                <span className="h-2.5 w-2.5 rounded-full bg-emerald-400" aria-hidden="true" />
                <span className="ml-2 font-medium text-slate-200">
                  Student Workspace Preview — Sample CS Undergraduate Profile
                </span>
              </div>
              <Badge variant="ai" className="border-ai-400/40 bg-ai-600 text-white">
                Illustration Only (Not Live Account Data)
              </Badge>
            </div>

            <CardContent className="grid gap-5 p-5 sm:p-6 lg:grid-cols-12">
              <div className="space-y-4 lg:col-span-8">
                <div className="grid gap-3.5 sm:grid-cols-3">
                  <div className="rounded-xl border border-royal-200 bg-royal-50/40 p-3.5">
                    <p className="text-[11px] font-medium text-slate-500">Top Career Match (Sample)</p>
                    <p className="mt-1 text-base font-bold text-navy-900">AI Engineer</p>
                    <p className="mt-0.5 text-xs text-royal-700">Evidence-backed ranking</p>
                  </div>
                  <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5">
                    <p className="text-[11px] font-medium text-slate-500">Adaptive Python Check</p>
                    <p className="mt-1 text-base font-bold tabular-nums text-navy-900">Sample: 88%</p>
                    <p className="mt-0.5 text-xs text-emerald-700">Progressed to Advanced</p>
                  </div>
                  <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5">
                    <p className="text-[11px] font-medium text-slate-500">Unassessed Skills</p>
                    <p className="mt-1 text-base font-bold text-navy-900">Explicitly Unknown</p>
                    <p className="mt-0.5 text-xs text-slate-600">Never marked as failed</p>
                  </div>
                </div>

                <div className="rounded-xl border border-slate-200 p-4">
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-xs font-semibold text-navy-900">
                      Sample Week 1 Study Plan (60 min/day budget)
                    </p>
                    <Badge variant="royal">Adaptive</Badge>
                  </div>
                  <div className="mt-3 space-y-2">
                    <div className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 text-xs">
                      <span className="font-medium text-navy-900">
                        Build FastAPI structured evaluation endpoint
                      </span>
                      <span className="rounded bg-royal-50 px-2 py-0.5 font-medium text-royal-700">
                        45 min
                      </span>
                    </div>
                    <div className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 text-xs">
                      <span className="font-medium text-navy-900">
                        Take Database Management baseline check
                      </span>
                      <span className="rounded bg-ai-50 px-2 py-0.5 font-medium text-ai-700">
                        Verification
                      </span>
                    </div>
                  </div>
                </div>
              </div>

              <div className="flex flex-col justify-between rounded-xl border border-ai-200 bg-ai-50/40 p-4 lg:col-span-4">
                <div>
                  <div className="flex items-center gap-2">
                    <Bot className="h-4 w-4 text-ai-600" aria-hidden="true" />
                    <p className="text-xs font-semibold text-navy-900">AI Career Mentor Snippet</p>
                  </div>
                  <div className="mt-3 rounded-lg border border-white bg-white p-3 text-xs leading-relaxed text-slate-700 shadow-subtle">
                    &ldquo;Focus on structured schema validation before RAG orchestration—your
                    Python score is strong, while API integration remains unassessed.&rdquo;
                  </div>
                  <p className="mt-2 text-[11px] font-medium text-ai-700">
                    Grounded with cited internal evidence references
                  </p>
                </div>
                <Link to="/onboarding" className="mt-4 block">
                  <Button variant="ai" size="sm" className="w-full">
                    Build Your Real Profile
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Button>
                </Link>
              </div>
            </CardContent>
          </Card>
        </div>
      </section>

      {/* Bento Grid Capabilities Section */}
      <section id="capabilities" className="bg-white py-14 lg:py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="max-w-2xl">
            <Badge variant="royal">Core Capabilities</Badge>
            <h2 className="mt-3 text-2xl font-bold tracking-tight text-navy-900 sm:text-3xl">
              One connected system instead of disconnected study tools
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-slate-600 sm:text-base">
              Every diagnostic, roadmap task, mock interview, and mentor answer reads from your
              verified student evidence ledger.
            </p>
          </div>

          <div className="mt-8 grid gap-5 lg:grid-cols-12">
            {/* Large Bento Card 1 */}
            <Card className="border-slate-200/90 hover:border-royal-200 hover:shadow-elevated lg:col-span-7">
              <CardContent className="p-6">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-royal-50 text-royal-600">
                  <ClipboardCheck className="h-5 w-5" aria-hidden="true" />
                </div>
                <h3 className="mt-4 text-lg font-semibold text-navy-900">
                  Adaptive Skill Diagnostics Across 8 Core Domains
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">
                  Questions dynamically adjust across Beginner, Intermediate, and Advanced pools
                  based on your answers—never exposing solutions early and explicitly flagging
                  untested areas as unknown rather than weak.
                </p>
                <div className="mt-4 flex flex-wrap gap-2 text-xs">
                  <Badge variant="neutral">Python</Badge>
                  <Badge variant="neutral">Web Dev</Badge>
                  <Badge variant="neutral">DSA</Badge>
                  <Badge variant="neutral">Databases</Badge>
                  <Badge variant="neutral">AI / ML</Badge>
                  <Badge variant="neutral">Aptitude &amp; Communication</Badge>
                </div>
              </CardContent>
            </Card>

            {/* Large Bento Card 2 */}
            <Card className="border-slate-200/90 hover:border-ai-200 hover:shadow-elevated lg:col-span-5">
              <CardContent className="p-6">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-navy-50 text-navy-900">
                  <Compass className="h-5 w-5" aria-hidden="true" />
                </div>
                <h3 className="mt-4 text-lg font-semibold text-navy-900">
                  Explainable Career Matching (15 Tech Roles)
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">
                  Inspect exact score breakdowns across diagnostic mastery, interests, goals, and
                  prerequisites—compare roles side by side before committing months to a track.
                </p>
              </CardContent>
            </Card>

            {/* Lower Row 3 Bento Cards */}
            <Card className="border-slate-200/90 hover:border-royal-200 hover:shadow-elevated lg:col-span-4">
              <CardContent className="p-6">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-royal-50 text-royal-600">
                  <Map className="h-5 w-5" aria-hidden="true" />
                </div>
                <h3 className="mt-4 text-base font-semibold text-navy-900">
                  Adaptive Study Roadmaps
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">
                  Weekly and daily schedules scaled to your study hours. Reassessments generate clean
                  roadmap revisions while preserving completed tasks.
                </p>
              </CardContent>
            </Card>

            <Card className="border-slate-200/90 hover:border-ai-200 hover:shadow-elevated lg:col-span-4">
              <CardContent className="p-6">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-ai-50 text-ai-600">
                  <Bot className="h-5 w-5" aria-hidden="true" />
                </div>
                <h3 className="mt-4 text-base font-semibold text-navy-900">
                  Grounded AI Career Mentor
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">
                  Ask what to study today or why rankings changed. Responses cite verified internal
                  student records with strict prompt-injection safeguards.
                </p>
              </CardContent>
            </Card>

            <Card className="border-slate-200/90 hover:border-royal-200 hover:shadow-elevated lg:col-span-4">
              <CardContent className="p-6">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700">
                  <FileSearch className="h-5 w-5" aria-hidden="true" />
                </div>
                <h3 className="mt-4 text-base font-semibold text-navy-900">
                  Privacy-First Job Prep Suite
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">
                  Practice technical &amp; HR interviews with structured rubrics and analyze PDF/TXT
                  resumes in memory without persisting contact PII.
                </p>
              </CardContent>
            </Card>
          </div>
        </div>
      </section>

      {/* What Makes CareerTwin Different */}
      <section id="difference" className="border-t border-slate-200 bg-slate-50/60 py-14 lg:py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="max-w-2xl">
            <Badge variant="ai">Why CareerTwin Is Different</Badge>
            <h2 className="mt-3 text-2xl font-bold tracking-tight text-navy-900 sm:text-3xl">
              Built for honesty, adaptability, and real student evidence
            </h2>
          </div>

          <div className="mt-8 grid gap-4 md:grid-cols-2">
            {CONVENTIONAL_VS_CAREERTWIN.map((row) => (
              <Card key={row.aspect} className="border-slate-200/90">
                <CardContent className="p-5">
                  <p className="text-xs font-semibold uppercase tracking-wider text-royal-600">
                    {row.aspect}
                  </p>
                  <div className="mt-3 space-y-2.5 text-sm">
                    <div className="flex items-start gap-2.5 rounded-lg bg-slate-50 p-2.5 text-slate-600">
                      <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" aria-hidden="true" />
                      <div>
                        <span className="text-xs font-semibold text-slate-500">Conventional: </span>
                        <span className="text-xs leading-relaxed">{row.conventional}</span>
                      </div>
                    </div>
                    <div className="flex items-start gap-2.5 rounded-lg border border-emerald-100 bg-emerald-50/50 p-2.5 text-navy-900">
                      <Target className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />
                      <div>
                        <span className="text-xs font-semibold text-emerald-800">CareerTwin AI: </span>
                        <span className="text-xs leading-relaxed text-slate-800">
                          {row.careertwin}
                        </span>
                      </div>
                    </div>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* How It Works Section */}
      <section id="how-it-works" className="border-t border-slate-200 bg-white py-14 lg:py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
            <div className="max-w-2xl">
              <Badge variant="navy">How It Works</Badge>
              <h2 className="mt-3 text-2xl font-bold tracking-tight text-navy-900 sm:text-3xl">
                Three clear steps from baseline profile to interview readiness
              </h2>
            </div>
            <Link to="/onboarding">
              <Button variant="secondary" size="md">
                Start Student Onboarding
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </Link>
          </div>

          <div className="mt-8 grid gap-5 md:grid-cols-3">
            <Card>
              <CardContent className="p-6">
                <span className="font-mono text-xs font-semibold text-royal-600">STEP 01</span>
                <h3 className="mt-2 text-base font-semibold text-navy-900">
                  Calibrate Your Student Profile
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">
                  Enter your academic year, field of study, current skills, career interests, and
                  daily learning budget.
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-6">
                <span className="font-mono text-xs font-semibold text-ai-600">STEP 02</span>
                <h3 className="mt-2 text-base font-semibold text-navy-900">
                  Verify Mastery &amp; Inspect Gaps
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">
                  Complete adaptive diagnostics to separate confirmed strengths from genuine gaps and
                  unassessed competencies.
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-6">
                <span className="font-mono text-xs font-semibold text-emerald-700">STEP 03</span>
                <h3 className="mt-2 text-base font-semibold text-navy-900">
                  Follow Adaptive Prep &amp; Reassess
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">
                  Complete weekly tasks, practice interviews, refine resumes, and chat with your AI
                  Career Mentor as progress grows.
                </p>
              </CardContent>
            </Card>
          </div>
        </div>
      </section>
    </div>
  );
}
