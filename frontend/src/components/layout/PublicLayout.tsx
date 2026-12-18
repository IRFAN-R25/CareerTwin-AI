import { useState } from 'react';
import { Menu, X } from 'lucide-react';
import { Link, Outlet } from 'react-router-dom';
import { BackendStatusPill } from '@/components/ui/BackendStatusPill';
import { BrandLogo } from '@/components/ui/BrandLogo';
import { Button } from '@/components/ui/Button';

export function PublicLayout() {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="flex min-h-screen flex-col bg-white text-slate-900">
      <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur-sm">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-8">
            <BrandLogo to="/" />
            <nav aria-label="Primary navigation" className="hidden items-center gap-6 md:flex">
              <a
                href="#capabilities"
                className="text-sm font-medium text-slate-600 transition-colors hover:text-navy-900"
              >
                Capabilities
              </a>
              <a
                href="#how-it-works"
                className="text-sm font-medium text-slate-600 transition-colors hover:text-navy-900"
              >
                How It Works
              </a>
              <Link
                to="/dashboard"
                className="text-sm font-medium text-slate-600 transition-colors hover:text-navy-900"
              >
                Workspace Preview
              </Link>
            </nav>
          </div>

          <div className="hidden items-center gap-3 md:flex">
            <BackendStatusPill />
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
            className="rounded-md p-2 text-slate-600 hover:bg-slate-100 md:hidden"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>

        {mobileOpen && (
          <div className="border-t border-slate-200 bg-white px-4 py-4 md:hidden">
            <div className="flex flex-col gap-3">
              <BackendStatusPill />
              <a
                href="#capabilities"
                onClick={() => {
                  setMobileOpen(false);
                }}
                className="rounded-md px-2 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Capabilities
              </a>
              <a
                href="#how-it-works"
                onClick={() => {
                  setMobileOpen(false);
                }}
                className="rounded-md px-2 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                How It Works
              </a>
              <Link
                to="/dashboard"
                onClick={() => {
                  setMobileOpen(false);
                }}
                className="rounded-md px-2 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Workspace Preview
              </Link>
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

      <footer className="border-t border-slate-200 bg-slate-50">
        <div className="mx-auto flex max-w-7xl flex-col gap-6 px-4 py-10 sm:px-6 lg:flex-row lg:items-center lg:justify-between lg:px-8">
          <div>
            <BrandLogo to="/" />
            <p className="mt-2 max-w-md text-xs leading-relaxed text-slate-600">
              AI-Based Education &amp; Career Guidance platform built by Team BUG SLAYERS for
              SNAPDRAGON 2026 – Global Hackathon.
            </p>
          </div>
          <div className="flex flex-wrap gap-6 text-xs text-slate-600">
            <Link to="/careers" className="hover:text-navy-900">
              Career Explorer
            </Link>
            <Link to="/assessments" className="hover:text-navy-900">
              Skill Assessments
            </Link>
            <Link to="/roadmap" className="hover:text-navy-900">
              Learning Roadmap
            </Link>
            <Link to="/auth/sign-in" className="hover:text-navy-900">
              Sign In
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
