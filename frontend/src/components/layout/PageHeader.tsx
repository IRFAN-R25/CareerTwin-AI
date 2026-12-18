import { type ReactNode } from 'react';
import { Badge } from '@/components/ui/Badge';

interface PageHeaderProps {
  title: string;
  description: string;
  badgeText?: string;
  badgeVariant?: 'neutral' | 'navy' | 'royal' | 'ai';
  actions?: ReactNode;
}

export function PageHeader({
  title,
  description,
  badgeText,
  badgeVariant = 'ai',
  actions,
}: PageHeaderProps) {
  return (
    <div className="flex flex-col gap-3 border-b border-slate-200 pb-5 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-2xl font-bold tracking-tight text-navy-900">{title}</h1>
          {badgeText && <Badge variant={badgeVariant}>{badgeText}</Badge>}
        </div>
        <p className="mt-1 text-sm text-slate-600">{description}</p>
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}
