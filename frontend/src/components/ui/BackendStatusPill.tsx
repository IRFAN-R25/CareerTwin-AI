import { RefreshCw } from 'lucide-react';
import { useBackendStatus } from '@/app/useBackendStatus';

export function BackendStatusPill({ compact = false }: { compact?: boolean }) {
  const { snapshot, refresh } = useBackendStatus();

  const statusConfig = {
    checking: {
      dot: 'bg-amber-500 animate-pulse',
      pill: 'border-amber-200 bg-amber-50 text-amber-900',
      label: 'Checking API...',
    },
    connected: {
      dot: 'bg-emerald-500',
      pill: 'border-emerald-200 bg-emerald-50 text-emerald-900',
      label: snapshot.version ? `API v${snapshot.version.version} Connected` : 'API Connected',
    },
    disconnected: {
      dot: 'bg-rose-500',
      pill: 'border-rose-200 bg-rose-50 text-rose-900',
      label: 'API Disconnected',
    },
  }[snapshot.state];

  return (
    <div className="inline-flex items-center gap-1.5">
      <span
        className={`inline-flex items-center gap-2 rounded-full border px-2.5 py-1 text-xs font-medium ${statusConfig.pill}`}
        title={
          snapshot.errorMessage ??
          (snapshot.health
            ? `${snapshot.health.service} (${snapshot.health.environment})`
            : 'Backend API connection status')
        }
      >
        <span className={`h-2 w-2 rounded-full ${statusConfig.dot}`} aria-hidden="true" />
        <span>{compact ? snapshot.state : statusConfig.label}</span>
      </span>
      <button
        type="button"
        onClick={() => {
          void refresh();
        }}
        aria-label="Refresh backend connection status"
        className="inline-flex h-7 w-7 items-center justify-center rounded-full border border-slate-200 bg-white text-slate-500 transition-colors hover:bg-slate-50 hover:text-navy-900"
      >
        <RefreshCw
          className={`h-3.5 w-3.5 ${snapshot.state === 'checking' ? 'animate-spin' : ''}`}
          aria-hidden="true"
        />
      </button>
    </div>
  );
}
