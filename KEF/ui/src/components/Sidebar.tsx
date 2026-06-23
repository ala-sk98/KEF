import { NavLink } from 'react-router-dom';
import {
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';
import { useHealthStatus } from '../hooks/useHealthStatus';
import { NAV_ITEMS, NavGroup } from '../config/navigation';

const GROUP_LABELS: Record<NavGroup, string> = {
  evaluate: 'Evaluate',
  workflow: 'Workflow',
  system:   'System',
};

interface SidebarProps {
  collapsed: boolean;
  onToggle: () => void;
}

export function Sidebar({ collapsed, onToggle }: Readonly<SidebarProps>) {
  const { data: health, error: healthErr, isLoading: healthLoading } = useHealthStatus();

  const groups: NavGroup[] = ['evaluate', 'workflow', 'system'];

  const healthState: 'ok' | 'down' | 'loading' = healthLoading
    ? 'loading'
    : healthErr || !health
    ? 'down'
    : 'ok';

  return (
    <aside
      className={`fixed inset-y-0 left-0 z-20 flex flex-col bg-surface border-r border-line transition-all duration-200 ${
        collapsed ? 'w-16' : 'w-64'
      }`}
    >
      {/* Brand */}
      <div className="flex items-center justify-between px-4 py-4 border-b border-line">
        {!collapsed ? (
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="kef-brand-logo w-7 h-7 rounded-md grid place-items-center text-white font-bold text-xs flex-shrink-0">
              K
            </div>
            <div className="min-w-0">
              <div className="text-[15px] font-semibold tracking-tight leading-none text-text">
                KEF
              </div>
              <div className="text-[10px] uppercase tracking-wider text-text-3 mt-0.5 truncate">
                Knowledge Eval
              </div>
            </div>
          </div>
        ) : (
          <div className="kef-brand-logo w-7 h-7 rounded-md grid place-items-center text-white font-bold text-xs mx-auto">
            K
          </div>
        )}
        <button
          onClick={onToggle}
          aria-label="Toggle sidebar"
          className="p-1 rounded-md text-text-3 hover:bg-mute hover:text-text transition-colors flex-shrink-0"
        >
          {collapsed ? (
            <ChevronRight className="h-4 w-4" />
          ) : (
            <ChevronLeft className="h-4 w-4" />
          )}
        </button>
      </div>

      {/* Nav groups */}
      <nav className="flex-1 overflow-y-auto py-2">
        {groups.map((g, gi) => {
          const items = NAV_ITEMS.filter((it) => it.group === g);
          if (items.length === 0) return null;
          return (
            <div
              key={g}
              className={`px-2.5 ${gi > 0 ? 'border-t border-line mt-1.5 pt-2.5' : 'pt-1'}`}
            >
              {!collapsed && (
                <div className="text-[10px] font-semibold uppercase tracking-[0.08em] text-text-3 px-2.5 pt-1 pb-1">
                  {GROUP_LABELS[g]}
                </div>
              )}
              <div className="space-y-0.5">
                {items.map(({ to, label, icon: Icon }) => (
                  <NavLink
                    key={to}
                    to={to}
                    end={to === '/evaluations'}
                    className={({ isActive }) =>
                      `relative flex items-center gap-2.5 px-2.5 py-1.5 rounded-md text-[13px] transition-colors ${
                        isActive
                          ? 'bg-accent-soft text-accent font-medium'
                          : 'text-text-2 hover:bg-mute hover:text-text'
                      } ${collapsed ? 'justify-center' : ''}`
                    }
                  >
                    {({ isActive }) => (
                      <>
                        {isActive && !collapsed && (
                          <span className="absolute -left-2.5 top-1.5 bottom-1.5 w-0.5 rounded-r bg-accent" />
                        )}
                        <Icon className="h-[15px] w-[15px] flex-shrink-0 opacity-80" />
                        {!collapsed && <span>{label}</span>}
                      </>
                    )}
                  </NavLink>
                ))}
              </div>
            </div>
          );
        })}
      </nav>

      {/* Footer: backend health */}
      <div className="border-t border-line px-3 py-3 flex items-center gap-2.5">
        {!collapsed && (
          <>
            <div className="w-7 h-7 rounded-full bg-mute text-text-2 grid place-items-center text-[11px] font-semibold flex-shrink-0">
              AC
            </div>
            <div className="flex-1 min-w-0">
              <div className="text-text font-medium text-[12px] leading-tight truncate">
                Air Canada RAG
              </div>
              <div className="flex items-center gap-1.5 mt-0.5">
                <span
                  className={`w-[7px] h-[7px] rounded-full flex-shrink-0 ${
                    healthState === 'ok'
                      ? 'bg-good'
                      : healthState === 'down'
                      ? 'bg-bad'
                      : 'bg-text-4 animate-pulse'
                  }`}
                  style={
                    healthState === 'ok'
                      ? { boxShadow: '0 0 0 3px rgba(47, 125, 77, 0.15)' }
                      : undefined
                  }
                />
                <span className="text-[11px] text-text-3 truncate">
                  {healthState === 'ok'
                    ? 'API healthy'
                    : healthState === 'down'
                    ? 'API down'
                    : 'Checking…'}
                </span>
              </div>
            </div>
          </>
        )}
        {collapsed && (
          <span
            aria-label={`API status: ${healthState}`}
            className={`mx-auto h-2.5 w-2.5 rounded-full ${
              healthState === 'ok'
                ? 'bg-good'
                : healthState === 'down'
                ? 'bg-bad'
                : 'bg-text-4 animate-pulse'
            }`}
          />
        )}
      </div>
    </aside>
  );
}
