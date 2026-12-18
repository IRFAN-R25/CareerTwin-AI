import { Sparkles, Cpu, ShieldAlert } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import type { AIModeKind } from '@/types/domain';

interface AIModeBadgeProps {
  mode?: AIModeKind;
  label?: string;
  fallbackUsed?: boolean;
  className?: string;
}

const DEFAULT_LABELS: Record<AIModeKind, string> = {
  live_ai: 'Live AI-assisted',
  simulated_mock: 'Simulated AI — development mode',
  rule_based: 'Rule-based analysis',
};

export function AIModeBadge({
  mode = 'rule_based',
  label,
  fallbackUsed = false,
  className = '',
}: AIModeBadgeProps) {
  const displayLabel = label ?? DEFAULT_LABELS[mode];
  const variant =
    mode === 'live_ai' ? 'ai' : mode === 'simulated_mock' ? 'warning' : 'neutral';

  return (
    <span className={`inline-flex flex-wrap items-center gap-1.5 ${className}`}>
      <Badge variant={variant}>
        {mode === 'rule_based' ? (
          <Cpu className="h-3 w-3" aria-hidden="true" />
        ) : (
          <Sparkles className="h-3 w-3" aria-hidden="true" />
        )}
        <span>{displayLabel}</span>
      </Badge>
      {fallbackUsed && (
        <Badge variant="warning">
          <ShieldAlert className="h-3 w-3" aria-hidden="true" />
          <span>Deterministic Fallback</span>
        </Badge>
      )}
    </span>
  );
}
