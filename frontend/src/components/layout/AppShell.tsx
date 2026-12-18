import { useState } from 'react';
import {
  BarChart3,
  Bot,
  ChevronLeft,
  ChevronRight,
  ClipboardCheck,
  Compass,
  FileSearch,
  GraduationCap,
  LayoutDashboard,
  LogOut,
  Map,
  Menu,
  MessageSquareCode,
  Settings,
  UserCircle2,
  X,
} from 'lucide-react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { useAuth } from '@/app/useAuth';
import { BackendStatusPill } from '@/components/ui/BackendStatusPill';
import { BrandLogo } from '@/components/ui/BrandLogo';

interface NavItem {
  label: string;
  to: string;
  icon: typeof LayoutDashboard;
}

const APP_NAV_ITEMS: NavItem[] = [
  { label: 'Dashboard', to: '/dashboard', icon: LayoutDashboard },
  { label: 'Analytics', to: '/analytics', icon: BarChart3 },
  { label: 'Onboarding', to: '/onboarding', icon: GraduationCap },
  { label: 'Career Explorer', to: '/careers', icon: Compass },
  { label: 'Skill Assessment', to: '/assessments', icon: ClipboardCheck },
  { label: 'Learning Roadmap', to: '/roadmap', icon: Map },
  { label: 'Mock Interview', to: '/interview', icon: MessageSquareCode },
  { label: 'Resume Analyzer', to: '/resume', icon: FileSearch },
  { label: 'AI Mentor', to: '/mentor', icon: Bot },
  { label: 'Settings', to: '/settings', icon: Settings },
];

export function AppShell() {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const { session, authMode, signOut } = useAuth();
  const navigate = useNavigate();

  const handleSignOut = async () => {
    setSigningOut(true);
    try {
      await signOut();
      void navigate('/auth/sign-in', { replace: true });
    } finally {
      setSigningOut(false);
    }
  };

  const renderNavLinks = (collapsed: boolean, onNavigate?: () => void) => (
    <nav aria-label="Workspace navigation" className="flex flex-col gap-1 px-2.5 py-3">
      {APP_NAV_ITEMS.map((item) => {
        const Icon = item.icon;
        return (
          <NavLink
            key={item.to}
            to={item.to}
            onClick={onNavigate}
            title={collapsed ? item.label : undefined}
            className={({ isActive }) =>
              `group flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors duration-150 ${
                isActive
                  ? 'bg-navy-900 text-white shadow-sm'
                  : 'text-slate-600 hover:bg-slate-100 hover:text-navy-900'
              } ${collapsed ? 'justify-center px-2' : ''}`
            }
          >
            {({ isActive }) => (
              <>
                <Icon
                  className={`h-4 w-4 shrink-0 ${
                    isActive ? 'text-ai-200' : 'text-slate-500 group-hover:text-navy-900'
                  }`}
                  aria-hidden="true"
                />
                {!collapsed && <span className="truncate">{item.label}</span>}
              </>
            )}
          </NavLink>
        );
      })}
    </nav>
  );

  return (
    <div className="min-h-screen bg-slate-50/70 text-slate-900 lg:flex">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-navy-900 focus:px-3 focus:py-2 focus:text-xs focus:font-semibold focus:text-white"
      >
        Skip to main content
      </a>
      {/* Desktop Collapsible Sidebar */}
      <aside
        className={`hidden shrink-0 flex-col border-r border-slate-200 bg-white transition-all duration-200 lg:sticky lg:top-0 lg:flex lg:h-screen ${
          sidebarCollapsed ? 'w-[72px]' : 'w-64'
        }`}
      >
        <div
          className={`flex h-16 items-center border-b border-slate-200 px-4 ${
            sidebarCollapsed ? 'justify-center' : 'justify-between'
          }`}
        >
          <BrandLogo to="/dashboard" collapsed={sidebarCollapsed} />
          {!sidebarCollapsed && (
            <button
              type="button"
              onClick={() => {
                setSidebarCollapsed(true);
              }}
              aria-label="Collapse sidebar"
              className="rounded-md p-1.5 text-slate-500 transition-colors hover:bg-slate-100 hover:text-navy-900"
            >
              <ChevronLeft className="h-4 w-4" aria-hidden="true" />
            </button>
          )}
        </div>

        {sidebarCollapsed && (
          <div className="flex justify-center border-b border-slate-100 py-2">
            <button
              type="button"
              onClick={() => {
                setSidebarCollapsed(false);
              }}
              aria-label="Expand sidebar"
              className="rounded-md p-1.5 text-slate-500 transition-colors hover:bg-slate-100 hover:text-navy-900"
            >
              <ChevronRight className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        )}

        <div className="flex-1 overflow-y-auto">{renderNavLinks(sidebarCollapsed)}</div>

        <div className="border-t border-slate-200 p-3">
          {!sidebarCollapsed ? (
            <div className="rounded-lg border border-ai-200 bg-ai-50/60 p-3">
              <p className="text-xs font-semibold text-navy-900">Account Workspace</p>
              <p className="mt-0.5 text-[11px] leading-relaxed text-slate-600">
                {authMode === 'supabase'
                  ? 'Supabase Auth & Row-Level Security active.'
                  : 'RSA-JWKS Auth Sandbox active.'}
              </p>
            </div>
          ) : (
            <div
              className="mx-auto flex h-8 w-8 items-center justify-center rounded-lg bg-ai-50 text-xs font-bold text-ai-700"
              title="Authenticated CareerTwin Workspace"
            >
              CT
            </div>
          )}
        </div>
      </aside>

      {/* Mobile Navigation Overlay */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden" role="dialog" aria-modal="true">
          <div
            className="fixed inset-0 bg-navy-950/40 backdrop-blur-[1px]"
            onClick={() => {
              setMobileMenuOpen(false);
            }}
          />
          <div className="relative z-10 flex w-72 max-w-[85vw] flex-col bg-white shadow-elevated">
            <div className="flex h-16 items-center justify-between border-b border-slate-200 px-4">
              <BrandLogo to="/dashboard" />
              <button
                type="button"
                onClick={() => {
                  setMobileMenuOpen(false);
                }}
                aria-label="Close navigation menu"
                className="rounded-md p-1.5 text-slate-500 hover:bg-slate-100 hover:text-navy-900"
              >
                <X className="h-5 w-5" aria-hidden="true" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto">
              {renderNavLinks(false, () => {
                setMobileMenuOpen(false);
              })}
            </div>
            <div className="border-t border-slate-200 p-3 space-y-2">
              <p className="truncate text-xs font-semibold text-navy-900">
                {session?.user.fullName || session?.user.email}
              </p>
              <button
                type="button"
                disabled={signingOut}
                onClick={() => {
                  setMobileMenuOpen(false);
                  void handleSignOut();
                }}
                className="flex w-full items-center justify-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                Sign Out
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Main Content Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-2 border-b border-slate-200 bg-white/95 px-3 backdrop-blur-sm sm:px-6">
          <div className="flex min-w-0 items-center gap-2 sm:gap-3">
            <button
              type="button"
              onClick={() => {
                setMobileMenuOpen(true);
              }}
              aria-label="Open navigation menu"
              className="rounded-md p-2 text-slate-600 hover:bg-slate-100 hover:text-navy-900 lg:hidden"
            >
              <Menu className="h-5 w-5" aria-hidden="true" />
            </button>
            <div className="shrink-0 lg:hidden">
              <BrandLogo to="/dashboard" collapsed />
            </div>
            <span className="hidden text-xs font-medium text-slate-500 lg:inline">
              Adaptive Career Intelligence Workspace
            </span>
          </div>

          <div className="flex shrink-0 items-center gap-1.5 sm:gap-3">
            <BackendStatusPill />
            {session && (
              <NavLink
                to="/settings"
                className="hidden items-center gap-1.5 rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-navy-900 hover:bg-slate-100 sm:inline-flex"
                title={session.user.email}
              >
                <UserCircle2 className="h-3.5 w-3.5 text-royal-600" aria-hidden="true" />
                <span className="max-w-[140px] truncate">
                  {session.user.fullName || session.user.email}
                </span>
              </NavLink>
            )}
            <button
              type="button"
              disabled={signingOut}
              onClick={() => {
                void handleSignOut();
              }}
              aria-label="Sign out"
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-50"
            >
              <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="hidden sm:inline">{signingOut ? 'Signing out...' : 'Sign Out'}</span>
            </button>
          </div>
        </header>

        <main
          id="main-content"
          tabIndex={-1}
          className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 outline-none sm:px-6 lg:px-8"
        >
          <Outlet />
        </main>
      </div>
    </div>
  );
}
