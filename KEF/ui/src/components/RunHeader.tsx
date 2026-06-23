import { useMemo, useRef, useState, useEffect } from 'react';
import { Download, History, ChevronDown, FileText, CreditCard } from 'lucide-react';
import type { EvaluationRun, MetricsData } from '../types/evaluation';

interface RunHeaderProps {
  runs: EvaluationRun[];
  selectedRun: string;
  onRunChange: (runId: string) => void;
  onExportCSV: () => void;
  metrics?: MetricsData | null;
}

interface ModeBadge {
  label: string;
  className: string;
  isCard: boolean;
}

function getRunModeBadge(run: EvaluationRun | undefined): ModeBadge | null {
  if (!run) return null;
  const docType = run.doc_type?.trim();
  if (docType) {
    return {
      label: docType.toUpperCase(),
      className: 'bg-indigo-100 text-indigo-800 border border-indigo-200',
      isCard: false,
    };
  }
  const mode = run.evaluation_mode?.trim();
  if (mode) {
    return {
      label: mode,
      className: 'bg-purple-100 text-purple-800 border border-purple-200',
      isCard: true,
    };
  }
  return null;
}

function titleFor(run: EvaluationRun | undefined): string {
  if (!run) return 'Evaluation Run';
  const docType = run.doc_type?.trim();
  if (docType) {
    return `${docType.replace(/_/g, ' ')} Evaluation`;
  }
  if (run.evaluation_mode?.trim()) return run.evaluation_mode;
  return run.label || 'Evaluation Run';
}

export function RunHeader({
  runs,
  selectedRun,
  onRunChange,
  onExportCSV,
  metrics,
}: Readonly<RunHeaderProps>) {
  const [pickerOpen, setPickerOpen] = useState(false);
  const [search, setSearch] = useState('');
  const pickerRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const optionRefs = useRef<Array<HTMLButtonElement | null>>([]);

  const currentRun = runs.find((r) => r.id === selectedRun);
  const badge = getRunModeBadge(currentRun);
  const title = titleFor(currentRun);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return runs;
    return runs.filter(
      (r) =>
        r.id.toLowerCase().includes(q) ||
        r.label.toLowerCase().includes(q) ||
        (r.doc_type ?? '').toLowerCase().includes(q),
    );
  }, [runs, search]);

  useEffect(() => {
    if (!pickerOpen) return;
    const onDocClick = (e: MouseEvent) => {
      if (pickerRef.current && !pickerRef.current.contains(e.target as Node)) {
        setPickerOpen(false);
      }
    };
    document.addEventListener('mousedown', onDocClick);
    return () => document.removeEventListener('mousedown', onDocClick);
  }, [pickerOpen]);

  // Keep the option ref array aligned with the filtered length so stale
  // entries from removed/filtered runs never receive imperative focus.
  optionRefs.current.length = filtered.length;

  const closePicker = () => {
    setPickerOpen(false);
    triggerRef.current?.focus();
  };

  const focusOptionAt = (idx: number) => {
    const target = optionRefs.current[idx];
    target?.focus();
  };

  const handleSearchKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Escape') {
      e.preventDefault();
      closePicker();
    } else if (e.key === 'ArrowDown') {
      if (filtered.length === 0) return;
      e.preventDefault();
      focusOptionAt(0);
    }
  };

  const handleOptionKeyDown = (e: React.KeyboardEvent<HTMLButtonElement>, idx: number) => {
    if (e.key === 'Escape') {
      e.preventDefault();
      closePicker();
    } else if (e.key === 'ArrowDown') {
      e.preventDefault();
      focusOptionAt(Math.min(idx + 1, filtered.length - 1));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      if (idx === 0) {
        // Wrap focus back to the search input on Up from the first option.
        const searchInput = pickerRef.current?.querySelector('input');
        searchInput?.focus();
      } else {
        focusOptionAt(idx - 1);
      }
    } else if (e.key === 'Home') {
      e.preventDefault();
      focusOptionAt(0);
    } else if (e.key === 'End') {
      e.preventDefault();
      focusOptionAt(filtered.length - 1);
    }
  };

  const totalQuestions = metrics?.overall_performance?.total_questions;
  const judgeName = metrics?.run_metadata?.llm_judge_model_name;
  const judgeVersion = metrics?.run_metadata?.llm_judge_model_version;
  const judgeDisplay = judgeName
    ? judgeVersion
      ? `${judgeName} · ${judgeVersion}`
      : judgeName
    : null;

  const completenessAvg = metrics?.overall_performance?.average_score_completeness_percent;
  const fullyScored = metrics?.overall_performance?.fully_scored_count;
  // Surface only when there's a non-trivial gap. A run where every row is fully
  // scored (== 1.0) doesn't need a header cell shouting about it.
  const showCompleteness = completenessAvg != null && completenessAvg < 1;

  const hasMeta = totalQuestions != null || judgeDisplay || showCompleteness;

  return (
    <header className="bg-surface border-b border-line px-8 pt-6 pb-5 flex flex-wrap items-start justify-between gap-6">
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-x-3 gap-y-2 flex-wrap min-w-0">
          {badge && (
            <span
              data-testid="run-mode-badge"
              aria-label={`Run mode: ${badge.label}`}
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[12px] font-medium tracking-wide whitespace-nowrap ${badge.className}`}
            >
              {badge.isCard ? (
                <CreditCard className="h-3 w-3" strokeWidth={2.5} />
              ) : (
                <FileText className="h-3 w-3" strokeWidth={2.5} />
              )}
              {badge.label}
            </span>
          )}
          <h1 className="text-[26px] font-semibold tracking-tight text-text capitalize leading-tight m-0">
            {title}
          </h1>
        </div>

        {hasMeta && (
          <div className="mt-3 grid gap-x-6 gap-y-1.5 text-[13px] text-text-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, max-content))' }}>
            {totalQuestions != null && (
              <span className="truncate">
                <strong className="font-medium text-text-2 mr-1.5">Questions</strong>
                <span className="tabular-nums">{totalQuestions}</span>
              </span>
            )}
            {judgeDisplay && (
              <span className="truncate">
                <strong className="font-medium text-text-2 mr-1.5">Judge</strong>
                <code className="font-mono text-[12px]">{judgeDisplay}</code>
              </span>
            )}
            {showCompleteness && (
              <span className="truncate">
                <strong className="font-medium text-text-2 mr-1.5">Completeness</strong>
                <span
                  data-testid="run-header-completeness-chip"
                  title={`${fullyScored != null ? `${fullyScored} rows fully scored; ` : ''}avg ${(completenessAvg! * 100).toFixed(0)}% of components produced a value`}
                  className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11.5px] font-medium tabular-nums bg-warn-bg text-warn"
                >
                  {(completenessAvg! * 100).toFixed(0)}%
                </span>
              </span>
            )}
          </div>
        )}
      </div>

      <div className="flex items-center gap-2 flex-shrink-0">
        <div ref={pickerRef} className="relative">
          <button
            ref={triggerRef}
            type="button"
            onClick={() => setPickerOpen((o) => !o)}
            aria-haspopup="listbox"
            aria-expanded={pickerOpen}
            aria-label="Select Evaluation Run"
            className="inline-flex items-center gap-2 pl-3 pr-2.5 py-2 rounded-md text-[13px] text-text-2 bg-surface border border-line-2 hover:bg-surface-2 transition-colors max-w-[300px]"
          >
            <History className="h-4 w-4 flex-shrink-0" />
            <span className="font-mono text-[13px] text-text truncate">
              {currentRun?.id ?? selectedRun}
            </span>
            <ChevronDown className="h-3.5 w-3.5 flex-shrink-0" strokeWidth={2.5} />
          </button>
          {pickerOpen && (
            <div className="absolute top-[calc(100%+6px)] right-0 z-50 w-[400px] bg-surface border border-line-2 rounded-md shadow-pop overflow-hidden">
              <div className="p-3 border-b border-line">
                <input
                  autoFocus
                  type="text"
                  placeholder="Search runs by id, doc type…"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  onKeyDown={handleSearchKeyDown}
                  className="w-full px-3 py-2 text-[14px] bg-surface-2 border border-line-2 rounded-sm focus:outline-none focus:bg-white focus:ring-2 focus:ring-accent-line"
                />
              </div>
              <ul role="listbox" className="max-h-[360px] overflow-y-auto">
                {filtered.map((r, idx) => {
                  const isActive = r.id === selectedRun;
                  const docPill = r.doc_type?.trim();
                  return (
                    <li key={r.id}>
                      <button
                        ref={(el) => {
                          optionRefs.current[idx] = el;
                        }}
                        type="button"
                        role="option"
                        aria-selected={isActive}
                        onClick={() => {
                          onRunChange(r.id);
                          setPickerOpen(false);
                        }}
                        onKeyDown={(e) => handleOptionKeyDown(e, idx)}
                        className={`w-full text-left px-4 py-3 border-b border-line last:border-0 hover:bg-surface-2 transition-colors ${
                          isActive ? 'bg-accent-soft' : ''
                        }`}
                      >
                        <div className="font-mono text-[13px] text-text truncate">{r.id}</div>
                        <div className="flex items-center gap-2 mt-1.5 text-[12px] text-text-3">
                          {docPill && (
                            <span className="inline-flex items-center px-2 py-0.5 rounded-full bg-accent-soft text-accent border border-accent-line text-[11px] font-medium tracking-wide">
                              {docPill.toUpperCase()}
                            </span>
                          )}
                          <span className="truncate">{r.label}</span>
                        </div>
                      </button>
                    </li>
                  );
                })}
                {filtered.length === 0 && (
                  <li className="px-4 py-6 text-center text-[13px] text-text-3">No runs match.</li>
                )}
              </ul>
            </div>
          )}
        </div>

        <button
          type="button"
          onClick={onExportCSV}
          className="inline-flex items-center gap-1.5 px-3 py-2 rounded-md text-[13px] font-medium text-white bg-text border border-text hover:bg-zinc-800 transition-colors"
        >
          <Download className="h-4 w-4" />
          <span>Export CSV</span>
        </button>
      </div>
    </header>
  );
}
