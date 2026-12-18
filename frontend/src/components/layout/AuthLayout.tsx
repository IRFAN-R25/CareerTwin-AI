import { Link, Outlet } from 'react-router-dom';
import { BackendStatusPill } from '@/components/ui/BackendStatusPill';
import { BrandLogo } from '@/components/ui/BrandLogo';

export function AuthLayout() {
  return (
    <div className="flex min-h-screen flex-col bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-16 max-w-5xl items-center justify-between px-4 sm:px-6">
          <BrandLogo to="/" />
          <div className="flex items-center gap-3">
            <BackendStatusPill compact />
            <Link
              to="/dashboard"
              className="text-xs font-medium text-royal-600 hover:text-royal-700"
            >
              Preview Workspace
            </Link>
          </div>
        </div>
      </header>

      <main className="flex flex-1 items-center justify-center px-4 py-10">
        <div className="w-full max-w-md">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
