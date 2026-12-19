import { useState } from 'react';
import { Menu, X } from 'lucide-react';
import { Link, Outlet } from 'react-router-dom';
import { BrandLogo } from '@/components/ui/BrandLogo';
import { Button } from '@/components/ui/Button';

export function PublicLayout() {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="flex min-h-screen flex-col bg-white text-slate-900">
      <header className="sticky top-0 z-40 border-b border-slate-200/80 bg-white/95 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-8">
            <BrandLogo to="/" />
            <nav aria-label="Primary navigation" className="hidden items-center gap-6 lg:flex">
              <a
                href="#product-preview"
                className="whitespace-nowrap text-sm font-medium text-slate-600 transition-colors hover:text-navy-900"
              >
                Platform Preview
              </a>
              <a
                href="#capabilities"
                className="whitespace-nowrap text-sm font-medium text-slate-600 transition-colors hover:text-navy-900"
              >
                Capabilities
              </a>
              <a
                href="#difference"
                className="whitespace-nowrap text-sm font-medium text-slate-600 transition-colors hover:text-navy-900"
              >
                Why CareerTwin
              </a>
              <a
                href="#how-it-works"
                className="whitespace-nowrap text-sm font-medium text-slate-600 transition-colors hover:text-navy-900"
              >
                How It Works
              </a>
            </nav>
          </div>

          <div className="hidden items-center gap-2.5 lg:flex">
            <Link to="/auth/sign-in">
              <Button variant="ghost" size="sm">
                Sign In
              </Button>
            </Link>
            <Link to="/onboarding">
              <Button variant="primary" size="sm">
                Get Started
              </Button>
            </Link>
          </div>

          <button
            type="button"
            onClick={() => {
              setMobileOpen((prev) => !prev);
            }}
            aria-label={mobileOpen ? 'Close menu' : 'Open menu'}
            aria-expanded={mobileOpen}
            className="rounded-md p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>

        {mobileOpen && (
          <div className="border-t border-slate-200 bg-white px-4 py-4 lg:hidden">
            <div className="flex flex-col gap-2">
              <a
                href="#product-preview"
                onClick={() => {
                  setMobileOpen(false);
                }}
                className="rounded-lg px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Platform Preview
              </a>
              <a
                href="#capabilities"
                onClick={() => {
                  setMobileOpen(false);
                }}
                className="rounded-lg px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Capabilities
              </a>
              <a
                href="#difference"
                onClick={() => {
                  setMobileOpen(false);
                }}
                className="rounded-lg px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Why CareerTwin
              </a>
              <a
                href="#how-it-works"
                onClick={() => {
                  setMobileOpen(false);
                }}
                className="rounded-lg px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                How It Works
              </a>
              <div className="flex gap-2 pt-2">
                <Link to="/auth/sign-in" className="flex-1">
                  <Button variant="outline" className="w-full" size="sm">
                    Sign In
                  </Button>
                </Link>
                <Link to="/onboarding" className="flex-1">
                  <Button variant="primary" className="w-full" size="sm">
                    Get Started
                  </Button>
                </Link>
              </div>
            </div>
          </div>
        )}
      </header>

      <main className="flex-1">
        <Outlet />
      </main>

      <footer className="border-t border-slate-200 bg-slate-50/80">
        <div className="mx-auto grid max-w-7xl gap-8 px-4 py-12 sm:px-6 md:grid-cols-12 lg:px-8">
          <div className="md:col-span-5">
            <BrandLogo to="/" />
            <p className="mt-3 max-w-sm text-xs leading-relaxed text-slate-600">
              Evidence-driven student career intelligence combining adaptive diagnostics, curated
              skill roadmaps, and guided job preparation. Built by Team BUG SLAYERS for SNAPDRAGON
              2026 – Global Hackathon.
            </p>
            <p className="mt-3 text-[11px] text-slate-500">
              Transparent matching &amp; preparation only — no fabricated placement guarantees or
              unverified market claims.
            </p>
          </div>

          <div className="grid grid-cols-2 gap-6 sm:grid-cols-3 md:col-span-7">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-navy-900">
                Platform
              </p>
              <ul className="mt-3 space-y-2 text-xs text-slate-600">
                <li>
                  <Link to="/assessments" className="transition-colors hover:text-navy-900">
                    Skill Assessments
                  </Link>
                </li>
                <li>
                  <Link to="/careers" className="transition-colors hover:text-navy-900">
                    Career Explorer
                  </Link>
                </li>
                <li>
                  <Link to="/roadmap" className="transition-colors hover:text-navy-900">
                    Learning Roadmap
                  </Link>
                </li>
                <li>
                  <Link to="/analytics" className="transition-colors hover:text-navy-900">
                    Student Analytics
                  </Link>
                </li>
              </ul>
            </div>

            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-navy-900">
                Job Prep &amp; AI
              </p>
              <ul className="mt-3 space-y-2 text-xs text-slate-600">
                <li>
                  <Link to="/mentor" className="transition-colors hover:text-navy-900">
                    AI Career Mentor
                  </Link>
                </li>
                <li>
                  <Link to="/interview" className="transition-colors hover:text-navy-900">
                    Mock Interview
                  </Link>
                </li>
                <li>
                  <Link to="/resume" className="transition-colors hover:text-navy-900">
                    Resume Analyzer
                  </Link>
                </li>
              </ul>
            </div>

            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-navy-900">
                Student Access
              </p>
              <ul className="mt-3 space-y-2 text-xs text-slate-600">
                <li>
                  <Link to="/onboarding" className="transition-colors hover:text-navy-900">
                    Student Onboarding
                  </Link>
                </li>
                <li>
                  <Link to="/auth/sign-in" className="transition-colors hover:text-navy-900">
                    Sign In
                  </Link>
                </li>
                <li>
                  <Link to="/auth/sign-up" className="transition-colors hover:text-navy-900">
                    Create Account
                  </Link>
                </li>
              </ul>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
