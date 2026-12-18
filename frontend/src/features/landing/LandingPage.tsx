import {
  ArrowRight,
  BrainCircuit,
  CheckCircle2,
  ClipboardCheck,
  Compass,
  FileSearch,
  Map,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent } from '@/components/ui/Card';

const CORE_CAPABILITIES = [
  {
    title: 'Personalized Learning Paths',
    description:
      'Structured weekly and daily milestones calibrated to your academic field, target career, and daily study bandwidth.',
    icon: Map,
  },
  {
    title: 'Explainable Career Matching',
    description:
      'Transparent role recommendations showing exactly which skills and assessment signals support each career option.',
    icon: Compass,
  },
  {
    title: 'Diagnostic Skill Assessments',
    description:
      'Topic-level skill evaluations designed to identify foundational gaps before you invest weeks in the wrong topics.',
    icon: ClipboardCheck,
  },
  {
    title: 'Job & Interview Readiness',
    description:
      'Technical and HR mock interview practice paired with structured resume-to-role alignment diagnostics.',
    icon: FileSearch,
  },
];

const CYCLE_STEPS = [
  {
    step: '01',
    title: 'Assess',
    detail: 'Capture academic background, baseline skills, and diagnostic topic mastery.',
  },
  {
    step: '02',
    title: 'Recommend',
    detail: 'Surface aligned career pathways with transparent skill-evidence reasoning.',
  },
  {
    step: '03',
    title: 'Learn',
    detail: 'Follow focused weekly milestones sized to your real daily availability.',
  },
  {
    step: '04',
    title: 'Improve',
    detail: 'Practice technical interviews and refine resumes against target job criteria.',
  },
  {
    step: '05',
    title: 'Adapt',
    detail: 'Continuously recalibrate recommendations as new skills and goals evolve.',
  },
];

export function LandingPage() {
  return (
    <div>
      {/* Hero Section */}
      <section className="border-b border-slate-200 bg-white">
        <div className="mx-auto grid max-w-7xl gap-10 px-4 py-16 sm:px-6 lg:grid-cols-12 lg:items-center lg:px-8 lg:py-24">
          <div className="lg:col-span-7">
            <Badge variant="ai" className="mb-4">
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              Adaptive Career Intelligence Engine
            </Badge>
            <h1 className="text-3xl font-bold tracking-tight text-navy-900 sm:text-5xl sm:leading-[1.12]">
              Career guidance that adapts as your skills grow.
            </h1>
            <p className="mt-5 max-w-2xl text-base leading-relaxed text-slate-600 sm:text-lg">
              CareerTwin AI helps students bridge the gap between university coursework and
              industry readiness through structured assessments, personalized learning roadmaps,
              and job preparation workflows.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Link to="/onboarding">
                <Button variant="primary" size="lg">
                  Get Started
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Button>
              </Link>
              <Link to="/auth/sign-in">
                <Button variant="outline" size="lg">
                  Sign In
                </Button>
              </Link>
              <Link to="/dashboard">
                <Button variant="ghost" size="lg">
                  Explore Workspace
                </Button>
              </Link>
            </div>
            <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-2 text-xs text-slate-500">
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4 text-royal-600" aria-hidden="true" />
                Phase 1 Architecture &amp; UI Foundation
              </span>
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck className="h-4 w-4 text-royal-600" aria-hidden="true" />
                Privacy-first &amp; Provider-agnostic Design
              </span>
            </div>
          </div>

          <div className="lg:col-span-5">
            <Card className="border-slate-200 bg-slate-50/70">
              <CardContent className="p-6">
                <div className="flex items-center justify-between border-b border-slate-200 pb-4">
                  <div className="flex items-center gap-2.5">
                    <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-navy-900 text-white">
                      <BrainCircuit className="h-5 w-5 text-ai-200" aria-hidden="true" />
                    </div>
                    <div>
                      <p className="text-sm font-semibold text-navy-900">
                        Continuous Intelligence Loop
                      </p>
                      <p className="text-xs text-slate-500">Core Platform Architecture</p>
                    </div>
                  </div>
                  <Badge variant="navy">5 Stages</Badge>
                </div>

                <ol className="mt-4 space-y-3">
                  {CYCLE_STEPS.map((item) => (
                    <li
                      key={item.step}
                      className="flex items-start gap-3 rounded-lg border border-slate-200/80 bg-white px-3.5 py-2.5"
                    >
                      <span className="mt-0.5 font-mono text-xs font-semibold text-ai-600">
                        {item.step}
                      </span>
                      <div>
                        <p className="text-sm font-semibold text-navy-900">{item.title}</p>
                        <p className="text-xs text-slate-600">{item.detail}</p>
                      </div>
                    </li>
                  ))}
                </ol>
              </CardContent>
            </Card>
          </div>
        </div>
      </section>

      {/* Capabilities Section */}
      <section id="capabilities" className="bg-slate-50/60 py-16 lg:py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="max-w-2xl">
            <Badge variant="royal">Core Capabilities</Badge>
            <h2 className="mt-3 text-2xl font-bold tracking-tight text-navy-900 sm:text-3xl">
              Built for structured, measurable student progression
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-slate-600 sm:text-base">
              Every module connects directly to a unified student profile so career goals,
              assessments, and daily preparation stay aligned.
            </p>
          </div>

          <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {CORE_CAPABILITIES.map((capability) => {
              const Icon = capability.icon;
              return (
                <Card key={capability.title} className="hover:shadow-elevated">
                  <CardContent className="p-5">
                    <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-royal-50 text-royal-600">
                      <Icon className="h-5 w-5" aria-hidden="true" />
                    </div>
                    <h3 className="mt-4 text-base font-semibold text-navy-900">
                      {capability.title}
                    </h3>
                    <p className="mt-2 text-sm leading-relaxed text-slate-600">
                      {capability.description}
                    </p>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        </div>
      </section>

      {/* How It Works Section */}
      <section id="how-it-works" className="border-t border-slate-200 bg-white py-16 lg:py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
            <div className="max-w-2xl">
              <Badge variant="navy">How It Works</Badge>
              <h2 className="mt-3 text-2xl font-bold tracking-tight text-navy-900 sm:text-3xl">
                From academic profile to placement readiness
              </h2>
            </div>
            <Link to="/onboarding">
              <Button variant="secondary" size="md">
                Start Student Onboarding
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </Link>
          </div>

          <div className="mt-10 grid gap-5 md:grid-cols-3">
            <Card>
              <CardContent className="p-6">
                <span className="font-mono text-xs font-semibold text-royal-600">PHASE A</span>
                <h3 className="mt-2 text-base font-semibold text-navy-900">
                  1. Calibrate Your Profile
                </h3>
                <p className="mt-2 text-sm text-slate-600">
                  Share your education level, field of study, current skills, and daily study time
                  to establish your baseline.
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-6">
                <span className="font-mono text-xs font-semibold text-ai-600">PHASE B</span>
                <h3 className="mt-2 text-base font-semibold text-navy-900">
                  2. Diagnose &amp; Prioritize
                </h3>
                <p className="mt-2 text-sm text-slate-600">
                  Take focused assessments and compare role requirements with explainable
                  skill-gap visibility.
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-6">
                <span className="font-mono text-xs font-semibold text-royal-600">PHASE C</span>
                <h3 className="mt-2 text-base font-semibold text-navy-900">
                  3. Execute &amp; Prepare
                </h3>
                <p className="mt-2 text-sm text-slate-600">
                  Work through weekly roadmap milestones, rehearse interviews, and validate resume
                  alignment before applying.
                </p>
              </CardContent>
            </Card>
          </div>
        </div>
      </section>
    </div>
  );
}
