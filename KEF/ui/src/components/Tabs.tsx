import type { KeyboardEvent, ReactNode } from 'react';

export interface TabDef {
  id: string;
  label: string;
  count?: number | null;
  icon?: ReactNode;
}

interface TabsProps {
  tabs: TabDef[];
  active: string;
  onChange: (id: string) => void;
  /** Sticky-position the strip at the top of its scroll container. */
  sticky?: boolean;
  /** Horizontal padding (Tailwind class), e.g. "px-8". Defaults to none. */
  paddingX?: string;
}

export function Tabs({ tabs, active, onChange, sticky = false, paddingX = '' }: Readonly<TabsProps>) {
  // WAI-ARIA Tabs pattern: Left/Right wrap, Home/End jump to ends.
  const handleKeyDown = (event: KeyboardEvent<HTMLButtonElement>, currentIdx: number) => {
    let nextIdx: number | null = null;
    switch (event.key) {
      case 'ArrowRight':
        nextIdx = (currentIdx + 1) % tabs.length;
        break;
      case 'ArrowLeft':
        nextIdx = (currentIdx - 1 + tabs.length) % tabs.length;
        break;
      case 'Home':
        nextIdx = 0;
        break;
      case 'End':
        nextIdx = tabs.length - 1;
        break;
      default:
        return;
    }
    event.preventDefault();
    onChange(tabs[nextIdx].id);
  };

  return (
    <nav
      role="tablist"
      className={`kef-tabs ${paddingX} ${sticky ? 'sticky top-0 z-10' : ''}`}
    >
      {tabs.map((tab, idx) => {
        const isActive = active === tab.id;
        return (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={isActive}
            aria-controls={`tabpanel-${tab.id}`}
            id={`tab-${tab.id}`}
            tabIndex={isActive ? 0 : -1}
            onClick={() => onChange(tab.id)}
            onKeyDown={(e) => handleKeyDown(e, idx)}
            className={`kef-tab ${isActive ? 'active' : ''}`}
          >
            {tab.icon && <span className="mr-1.5 inline-flex align-middle">{tab.icon}</span>}
            {tab.label}
            {tab.count != null && <span className="kef-tab-count">{tab.count}</span>}
          </button>
        );
      })}
    </nav>
  );
}
