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
    <div className="flex flex-col gap-3.5 border-b border-slate-200/80 pb-5 sm:flex-row sm:items-center sm:justify-between">
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-2xl font-bold tracking-tight text-navy-900 sm:text-[26px]">
            {title}
          </h1>
          {badgeText && <Badge variant={badgeVariant}>{badgeText}</Badge>}
        </div>
        <p className="mt-1.5 max-w-3xl text-sm leading-relaxed text-slate-600">{description}</p>
      </div>
      {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}
