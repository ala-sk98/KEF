import type { ReactNode } from 'react';

interface PageHeaderProps {
  title: string;
  count?: number | string;
  subtitle?: string;
  /** Right-aligned action buttons (e.g. "New job", "Refresh"). */
  actions?: ReactNode;
  /** Extra content rendered to the right of actions (e.g. a Live toggle). */
  meta?: ReactNode;
}

/**
 * Standard page header used across workflow pages (Jobs, Pipelines, Documents, QA Pairs).
 * Renders a title, optional count chip, optional subtitle, and right-aligned actions.
 */
export function PageHeader({ title, count, subtitle, actions, meta }: Readonly<PageHeaderProps>) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-4 px-8 pt-6 pb-4">
      <div className="min-w-0 flex-1">
        <div className="flex items-baseline gap-2.5">
          <h1 className="text-[22px] font-semibold tracking-tight text-text leading-none">
            {title}
          </h1>
          {count != null && (
            <span className="text-sm font-medium text-text-3 tabular-nums">{count}</span>
          )}
        </div>
        {subtitle && (
          <p className="mt-1.5 text-[13px] text-text-3">{subtitle}</p>
        )}
      </div>
      {(actions || meta) && (
        <div className="flex items-center gap-2 flex-shrink-0">
          {meta}
          {actions}
        </div>
      )}
    </header>
  );
}
