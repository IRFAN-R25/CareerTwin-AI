import { Link } from 'react-router-dom';

export function BrandLogo({
  to = '/',
  collapsed = false,
  darkText = true,
}: {
  to?: string;
  collapsed?: boolean;
  darkText?: boolean;
}) {
  return (
    <Link
      to={to}
      className="inline-flex items-center gap-2.5 rounded-md focus-visible:outline-2"
      aria-label="CareerTwin AI Home"
    >
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-navy-900 text-white shadow-sm">
        <svg
          width="18"
          height="18"
          viewBox="0 0 24 24"
          fill="none"
          aria-hidden="true"
          className="text-white"
        >
          <path
            d="M5 17L10.5 7L14.5 13L19 6"
            stroke="currentColor"
            strokeWidth="2.2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <circle cx="19" cy="6" r="2.2" fill="#A78BFA" />
        </svg>
      </div>
      {!collapsed && (
        <div className="flex flex-col leading-none">
          <span
            className={`text-sm font-bold tracking-tight ${darkText ? 'text-navy-900' : 'text-white'}`}
          >
            CareerTwin <span className="text-ai-600">AI</span>
          </span>
          <span className="mt-0.5 text-[10px] font-medium uppercase tracking-wider text-slate-500">
            Adaptive Guidance
          </span>
        </div>
      )}
    </Link>
  );
}
