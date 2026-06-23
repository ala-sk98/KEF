import { useEffect, useMemo, useRef, useState } from 'react';
import { ChevronDown, Search } from 'lucide-react';

export interface DocTypeOption {
  value: string;
  label: string;
  count?: number;
}

interface DocTypeSelectorProps {
  options: DocTypeOption[];
  value: string | null;
  onChange: (value: string) => void;
  /** Threshold above which the selector switches from tabs to a searchable dropdown. */
  tabThreshold?: number;
  /** Optional test id applied to the root element. */
  'data-testid'?: string;
}

export function DocTypeSelector({
  options,
  value,
  onChange,
  tabThreshold = 6,
  'data-testid': testId,
}: DocTypeSelectorProps) {
  if (options.length <= tabThreshold) {
    return <TabStrip options={options} value={value} onChange={onChange} data-testid={testId} />;
  }
  return <SearchableDropdown options={options} value={value} onChange={onChange} data-testid={testId} />;
}

function TabStrip({
  options,
  value,
  onChange,
  'data-testid': testId,
}: Omit<DocTypeSelectorProps, 'tabThreshold'>) {
  return (
    <div className="border-b border-gray-200" role="tablist" data-testid={testId}>
      {options.map((opt) => (
        <button
          key={opt.value}
          role="tab"
          aria-selected={value === opt.value}
          onClick={() => onChange(opt.value)}
          className={`px-4 py-2 text-sm font-medium -mb-px ${
            value === opt.value
              ? 'border-b-2 border-blue-600 text-blue-600'
              : 'text-gray-500 hover:text-gray-700'
          }`}
        >
          {opt.label}
          {opt.count != null && (
            <span className="ml-1.5 text-xs text-gray-400">({opt.count})</span>
          )}
        </button>
      ))}
    </div>
  );
}

function SearchableDropdown({
  options,
  value,
  onChange,
  'data-testid': testId,
}: Omit<DocTypeSelectorProps, 'tabThreshold'>) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const containerRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const selected = options.find((o) => o.value === value) ?? null;

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return options;
    return options.filter((o) => o.label.toLowerCase().includes(q));
  }, [options, query]);

  useEffect(() => {
    function onClickOutside(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener('mousedown', onClickOutside);
    return () => document.removeEventListener('mousedown', onClickOutside);
  }, []);

  useEffect(() => {
    if (open) {
      setQuery('');
      // Focus the search input after the menu animates in
      requestAnimationFrame(() => inputRef.current?.focus());
    }
  }, [open]);

  return (
    <div className="relative" ref={containerRef} data-testid={testId}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-haspopup="listbox"
        aria-expanded={open}
        className={`inline-flex items-center justify-between gap-2 min-w-[240px] px-3 py-2 text-sm font-medium rounded-md border transition-colors ${
          open
            ? 'border-blue-500 ring-2 ring-blue-100 bg-white text-gray-900'
            : 'border-gray-300 bg-white text-gray-700 hover:border-gray-400'
        }`}
      >
        <span className="truncate">
          {selected ? (
            <>
              {selected.label}
              {selected.count != null && (
                <span className="ml-1.5 text-xs text-gray-400">({selected.count})</span>
              )}
            </>
          ) : (
            <span className="text-gray-400">Select a type…</span>
          )}
        </span>
        <ChevronDown className={`h-4 w-4 text-gray-500 transition-transform ${open ? 'rotate-180' : ''}`} />
      </button>

      {open && (
        <div
          className="absolute left-0 top-full mt-1 z-20 w-80 bg-white border border-gray-200 rounded-md shadow-lg overflow-hidden"
          role="listbox"
        >
          <div className="relative border-b border-gray-100 p-2">
            <Search className="absolute left-4 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-gray-400" />
            <input
              ref={inputRef}
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search types…"
              className="w-full pl-7 pr-2 py-1.5 text-sm border border-gray-200 rounded focus:outline-none focus:ring-1 focus:ring-blue-500 focus:border-blue-500"
            />
          </div>
          <div className="max-h-72 overflow-auto py-1">
            {filtered.length === 0 ? (
              <p className="px-3 py-4 text-sm text-gray-400 text-center">No matches</p>
            ) : (
              filtered.map((opt) => (
                <button
                  key={opt.value}
                  role="option"
                  aria-selected={value === opt.value}
                  onClick={() => {
                    onChange(opt.value);
                    setOpen(false);
                  }}
                  className={`w-full flex items-center justify-between px-3 py-2 text-sm text-left ${
                    value === opt.value
                      ? 'bg-blue-50 text-blue-700 font-medium'
                      : 'text-gray-700 hover:bg-gray-50'
                  }`}
                >
                  <span className="truncate">{opt.label}</span>
                  {opt.count != null && (
                    <span className="ml-2 text-xs text-gray-400 flex-shrink-0">{opt.count}</span>
                  )}
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
