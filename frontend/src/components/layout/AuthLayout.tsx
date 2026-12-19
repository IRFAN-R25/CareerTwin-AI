import { Link, Outlet } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { BrandLogo } from '@/components/ui/BrandLogo';

export function AuthLayout() {
  return (
    <div className="flex min-h-screen flex-col bg-slate-50 bg-subtle-grid">
      <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/95 backdrop-blur-sm">
        <div className="mx-auto flex h-16 max-w-5xl items-center justify-between px-4 sm:px-6">
          <BrandLogo to="/" />
          <div className="flex items-center gap-3">
            <Link
              to="/"
              className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium text-slate-600 transition-colors hover:bg-slate-100 hover:text-navy-900"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Back to Home
            </Link>
            <Link
              to="/onboarding"
              className="hidden rounded-lg bg-navy-900 px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-navy-800 sm:inline-flex"
            >
              Explore Platform
            </Link>
          </div>
        </div>
      </header>

      <main className="ct-page-enter flex flex-1 items-center justify-center px-4 py-10">
        <div className="w-full max-w-md">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
