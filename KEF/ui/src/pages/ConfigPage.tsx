import { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import {
  Settings,
  Save,
  CheckCircle,
  AlertCircle,
  RotateCcw,
  Cpu,
  Layers,
  Gauge,
  Minus,
  Plus,
  Database,
} from 'lucide-react';
import { useConfig } from '../hooks/useConfig';
import type { ApiConcurrencyResponse } from '../api/types';

type FieldKind = 'text' | 'number' | 'temperature';

interface FieldMeta {
  label: string;
  description: string;
  kind: FieldKind;
}

const MODEL_META: Record<string, FieldMeta> = {
  DEFAULT_MODEL: {
    label: 'Default model',
    description: 'Primary OpenAI model used for QA generation when no override is supplied.',
    kind: 'text',
  },
  FALLBACK_MODEL: {
    label: 'Fallback model',
    description: 'Reserved fallback model for future provider handling.',
    kind: 'text',
  },
  DEFAULT_EMBEDDING_MODEL: {
    label: 'Semantic model',
    description: 'Local semantic similarity strategy used when semantic scoring is enabled.',
    kind: 'text',
  },
  DEFAULT_TEMPERATURE: {
    label: 'Default temperature',
    description: 'Sampling temperature for generator and refiner agents. 0 = deterministic, 2 = highly random.',
    kind: 'temperature',
  },
  LLM_JUDGE_MODEL: {
    label: 'Judge model',
    description: 'OpenAI model that scores groundedness and answer quality.',
    kind: 'text',
  },
  OPENAI_MODEL: {
    label: 'OpenAI model',
    description: 'Default OpenAI Responses model used by generation and judging when no stage override is set.',
    kind: 'text',
  },
  OPENAI_REASONING_EFFORT: {
    label: 'OpenAI reasoning effort',
    description: 'Reasoning effort sent to OpenAI Responses for generation and judge calls.',
    kind: 'text',
  },
  OPENAI_MAX_OUTPUT_TOKENS: {
    label: 'Generation output budget',
    description: 'Maximum output tokens for OpenAI Q&A generation responses.',
    kind: 'number',
  },
  LLM_JUDGE_MAX_OUTPUT_TOKENS: {
    label: 'Judge output budget',
    description: 'Maximum output tokens reserved for GPT judge reasoning and JSON scores.',
    kind: 'number',
  },
  LLM_JUDGE_TEMPERATURE: {
    label: 'Judge temperature',
    description: 'Sampling temperature for the LLM judge. Lower values give more reproducible scores.',
    kind: 'temperature',
  },
};

const BATCH_META: Record<string, FieldMeta> = {
  DEFAULT_BATCH_SIZE: {
    label: 'Default batch size',
    description: 'Number of items processed per batch when no per-stage override is set.',
    kind: 'number',
  },
  EVALUATION_BATCH_SIZE: {
    label: 'Evaluation batch size',
    description: 'Number of questions per batch sent through the RAG evaluation path.',
    kind: 'number',
  },
  SEMANTIC_EVAL_BATCH_SIZE: {
    label: 'Semantic eval batch size',
    description: 'Number of answer/ground-truth pairs embedded per batch for semantic scoring.',
    kind: 'number',
  },
  LLM_JUDGE_BATCH_SIZE: {
    label: 'Judge batch size',
    description: 'Number of responses graded per batch by the LLM judge.',
    kind: 'number',
  },
  DEFAULT_BATCH_DELAY: {
    label: 'Batch delay (s)',
    description: 'Seconds to wait between batches. Use this to back off when an upstream model is rate-limited.',
    kind: 'number',
  },
};

const CONCURRENCY_META: Record<string, { label: string; description: string }> = {
  qa_generation: {
    label: 'QA generation',
    description: 'Document QA generation jobs that can run in parallel.',
  },
  evaluation: {
    label: 'Evaluation',
    description: 'Concurrent runs of the evaluation orchestrator against CHAIAgent RAG.',
  },
};

function humanizeKey(key: string): string {
  return key
    .replace(/_/g, ' ')
    .toLowerCase()
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

function humanizeConcurrencyKey(key: string): string {
  return CONCURRENCY_META[key]?.label ?? humanizeKey(key);
}

function describeConcurrencyKey(key: string): string {
  return CONCURRENCY_META[key]?.description ?? 'Maximum parallel workers for this lane.';
}

function metaOrFallback(key: string, table: Record<string, FieldMeta>): FieldMeta {
  if (table[key]) return table[key];
  return { label: humanizeKey(key), description: '', kind: 'text' };
}

function orderedKeys(fields: Record<string, unknown>, known: Record<string, unknown>): string[] {
  const inKnown = Object.keys(known).filter((k) => k in fields);
  const extras = Object.keys(fields).filter((k) => !(k in known));
  return [...inKnown, ...extras];
}

function isRedacted(value: string | number): boolean {
  return String(value).includes('**********');
}

const SECTIONS = [
  { id: 'models', label: 'Models', icon: Cpu },
  { id: 'corpus', label: 'Corpus', icon: Database },
  { id: 'batch', label: 'Batch', icon: Layers },
  { id: 'concurrency', label: 'Concurrency', icon: Gauge },
] as const;

type SectionId = (typeof SECTIONS)[number]['id'];

function SectionCard({
  id,
  title,
  description,
  children,
}: Readonly<{ id: SectionId; title: string; description: string; children: React.ReactNode }>) {
  return (
    <section
      id={id}
      className="bg-surface border border-line rounded-lg shadow-1 scroll-mt-6"
    >
      <header className="px-6 pt-5 pb-4 border-b border-line">
        <h2 className="text-[16px] font-semibold tracking-tight text-text leading-tight m-0">{title}</h2>
        <p className="mt-1 text-[13px] text-text-3">{description}</p>
      </header>
      <div className="divide-y divide-line">{children}</div>
    </section>
  );
}

interface FieldRowProps {
  fieldKey: string;
  meta: FieldMeta;
  value: string | number;
  dirty: boolean;
  disabled: boolean;
  onChange: (next: string | number) => void;
}

function FieldRow({ fieldKey, meta, value, dirty, disabled, onChange }: Readonly<FieldRowProps>) {
  const inputId = `cfg-${fieldKey}`;
  const isNumeric = meta.kind === 'number' || meta.kind === 'temperature';
  const step = meta.kind === 'temperature' ? 0.1 : meta.kind === 'number' && fieldKey.includes('DELAY') ? 0.1 : 1;
  const min = meta.kind === 'temperature' ? 0 : 0;
  const max = meta.kind === 'temperature' ? 2 : undefined;

  return (
    <div className="grid grid-cols-1 md:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] gap-x-8 gap-y-2 px-6 py-5">
      <div className="min-w-0">
        <label htmlFor={inputId} className="flex items-center gap-2 text-[14px] font-medium text-text">
          {meta.label}
          {dirty && (
            <span
              data-testid={`dirty-${fieldKey}`}
              className="inline-block w-1.5 h-1.5 rounded-full bg-accent"
              aria-label="Unsaved change"
            />
          )}
        </label>
        <code className="block mt-1 font-mono text-[11px] text-text-3 tracking-tight break-all">{fieldKey}</code>
        <p className="mt-1.5 text-[12.5px] text-text-3 leading-snug">{meta.description}</p>
      </div>
      <div className="min-w-0">
        {isNumeric ? (
          <input
            id={inputId}
            type="number"
            step={step}
            min={min}
            max={max}
            disabled={disabled}
            value={value}
            onChange={(e) => onChange(e.target.value === '' ? 0 : Number(e.target.value))}
            className="w-full max-w-md rounded-md border border-line-2 bg-surface px-3 py-2 text-[14px] text-text font-mono focus:outline-none focus:ring-2 focus:ring-accent-line focus:border-accent-line disabled:bg-mute disabled:text-text-3"
          />
        ) : (
          <input
            id={inputId}
            type="text"
            value={String(value)}
            disabled={disabled}
            onChange={(e) => onChange(e.target.value)}
            className="w-full max-w-md rounded-md border border-line-2 bg-surface px-3 py-2 text-[14px] text-text font-mono focus:outline-none focus:ring-2 focus:ring-accent-line focus:border-accent-line disabled:bg-mute disabled:text-text-3"
          />
        )}
      </div>
    </div>
  );
}

interface ConcurrencyRowProps {
  fieldKey: string;
  value: number;
  dirty: boolean;
  onChange: (next: number) => void;
}

function ConcurrencyRow({ fieldKey, value, dirty, onChange }: Readonly<ConcurrencyRowProps>) {
  return (
    <div className="px-6 py-4">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-2 min-w-0">
          <span className="text-[14px] font-medium text-text">{humanizeConcurrencyKey(fieldKey)}</span>
          {dirty && (
            <span
              className="inline-block w-1.5 h-1.5 rounded-full bg-accent"
              aria-label="Unsaved change"
            />
          )}
        </div>
        <div
          className="inline-flex items-stretch rounded-md border border-line-2 bg-surface overflow-hidden"
          role="group"
          aria-label={`${humanizeConcurrencyKey(fieldKey)} stepper`}
        >
          <button
            type="button"
            className="px-2.5 py-1.5 text-text-2 hover:bg-surface-2 disabled:opacity-40 flex items-center justify-center"
            onClick={() => onChange(Math.max(0, value - 1))}
            disabled={value <= 0}
          >
            <Minus className="h-3.5 w-3.5" aria-hidden="true" />
            <span className="sr-only">-</span>
          </button>
          <span
            className="w-12 text-center text-[14px] font-mono px-2 py-1.5 border-x border-line-2 bg-surface tabular-nums"
            aria-live="polite"
          >
            {value}
          </span>
          <button
            type="button"
            className="px-2.5 py-1.5 text-text-2 hover:bg-surface-2 flex items-center justify-center"
            onClick={() => onChange(value + 1)}
          >
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            <span className="sr-only">+</span>
          </button>
        </div>
      </div>
      <code className="block mt-1.5 font-mono text-[11px] text-text-3">{fieldKey}</code>
      <p className="mt-1 text-[12.5px] text-text-3 leading-snug">{describeConcurrencyKey(fieldKey)}</p>
    </div>
  );
}

function CorpusSection({
  configured,
  table,
}: Readonly<{ configured: boolean; table: string }>) {
  return (
    <SectionCard
      id="corpus"
      title="Corpus Connection"
      description="Postgres corpus readiness for source export and multi-document Q&A generation."
    >
      <div className="grid grid-cols-1 md:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] gap-x-8 gap-y-2 px-6 py-5">
        <div className="min-w-0">
          <span className="text-[14px] font-medium text-text">Postgres corpus</span>
          <code className="block mt-1 font-mono text-[11px] text-text-3 tracking-tight break-all">
            RAG_CORPUS_DATABASE_URL_CONFIGURED
          </code>
        </div>
        <div className="flex items-center">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium ${
              configured
                ? 'border-good/30 bg-good-bg text-good'
                : 'border-bad/30 bg-bad-bg text-bad'
            }`}
          >
            {configured ? (
              <CheckCircle className="h-3.5 w-3.5" aria-hidden="true" />
            ) : (
              <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            {configured ? 'Configured' : 'Not configured'}
          </span>
        </div>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] gap-x-8 gap-y-2 px-6 py-5">
        <div className="min-w-0">
          <span className="text-[14px] font-medium text-text">Corpus table</span>
          <code className="block mt-1 font-mono text-[11px] text-text-3 tracking-tight break-all">
            RAG_CORPUS_TABLE
          </code>
        </div>
        <div className="min-w-0">
          <code className="inline-block rounded-md border border-line-2 bg-surface-2 px-2.5 py-1.5 text-[13px] text-text">
            {table || 'embeddings'}
          </code>
        </div>
      </div>
    </SectionCard>
  );
}

function SectionNav({ active }: Readonly<{ active: SectionId }>) {
  return (
    <nav aria-label="Configuration sections" className="sticky top-6 space-y-0.5">
      {SECTIONS.map((s) => {
        const Icon = s.icon;
        const isActive = s.id === active;
        return (
          <a
            key={s.id}
            href={`#${s.id}`}
            className={`flex items-center gap-2.5 px-3 py-2 rounded-md text-[13px] transition-colors ${
              isActive ? 'bg-accent-soft text-accent border border-accent-line' : 'border border-transparent text-text-2 hover:bg-surface-2'
            }`}
          >
            <Icon className="h-4 w-4" />
            <span>{s.label}</span>
          </a>
        );
      })}
    </nav>
  );
}

export function ConfigPage() {
  const {
    config,
    concurrency,
    isLoading,
    error,
    saveConfig,
    saveConcurrency,
    isSaving,
  } = useConfig();

  const [modelFields, setModelFields] = useState<Record<string, string | number>>({});
  const [batchFields, setBatchFields] = useState<Record<string, string | number>>({});
  const [concurrencyFields, setConcurrencyFields] = useState<ApiConcurrencyResponse>({});

  const originalModel = useRef<Record<string, string | number>>({});
  const originalBatch = useRef<Record<string, string | number>>({});
  const originalConcurrency = useRef<ApiConcurrencyResponse>({});

  const [activeSection, setActiveSection] = useState<SectionId>('models');
  const [saveSuccess, setSaveSuccess] = useState(false);
  const [saveError, setSaveError] = useState<Error | null>(null);

  useEffect(() => {
    if (config) {
      setModelFields({ ...config.models });
      setBatchFields({ ...config.batch });
      originalModel.current = { ...config.models };
      originalBatch.current = { ...config.batch };
    }
  }, [config]);

  useEffect(() => {
    if (concurrency) {
      setConcurrencyFields({ ...concurrency });
      originalConcurrency.current = { ...concurrency };
    }
  }, [concurrency]);

  const modelDirtyKeys = useMemo(() => {
    return Object.entries(modelFields)
      .filter(([k, v]) => !isRedacted(v) && originalModel.current[k] !== v)
      .map(([k]) => k);
  }, [modelFields]);

  const batchDirtyKeys = useMemo(() => {
    return Object.entries(batchFields)
      .filter(([k, v]) => originalBatch.current[k] !== v)
      .map(([k]) => k);
  }, [batchFields]);

  const concurrencyDirtyKeys = useMemo(() => {
    return Object.entries(concurrencyFields)
      .filter(([k, v]) => (originalConcurrency.current[k] ?? 0) !== v)
      .map(([k]) => k);
  }, [concurrencyFields]);

  const dirtyCount =
    modelDirtyKeys.length +
    batchDirtyKeys.length +
    concurrencyDirtyKeys.length;

  useEffect(() => {
    if (dirtyCount > 0) {
      setSaveSuccess(false);
    }
  }, [dirtyCount]);

  const handleDiscard = useCallback(() => {
    setModelFields({ ...originalModel.current });
    setBatchFields({ ...originalBatch.current });
    setConcurrencyFields({ ...originalConcurrency.current });
    setSaveError(null);
    setSaveSuccess(false);
  }, []);

  const handleSave = useCallback(async () => {
    setSaveSuccess(false);
    setSaveError(null);
    try {
      const dispatches: Promise<unknown>[] = [];

      const modelOrBatchDirty = modelDirtyKeys.length + batchDirtyKeys.length > 0;
      if (modelOrBatchDirty) {
        dispatches.push(
          saveConfig({ models: modelFields, batch: batchFields }),
        );
      }
      if (concurrencyDirtyKeys.length > 0) {
        dispatches.push(saveConcurrency(concurrencyFields));
      }
      await Promise.all(dispatches);
      setSaveSuccess(true);
      setTimeout(() => setSaveSuccess(false), 3000);
    } catch (e) {
      setSaveError(e as Error);
    }
  }, [
    dirtyCount,
    modelDirtyKeys,
    batchDirtyKeys,
    concurrencyDirtyKeys,
    modelFields,
    batchFields,
    concurrencyFields,
    saveConfig,
    saveConcurrency,
  ]);

  useEffect(() => {
    if (typeof IntersectionObserver === 'undefined') return;
    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((e) => e.isIntersecting)
          .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)[0];
        if (visible) setActiveSection(visible.target.id as SectionId);
      },
      { rootMargin: '-20% 0px -70% 0px', threshold: 0 },
    );
    for (const s of SECTIONS) {
      const el = document.getElementById(s.id);
      if (el) observer.observe(el);
    }
    return () => observer.disconnect();
  }, [isLoading]);

  return (
    <div className="min-h-screen bg-bg">
      <header className="bg-surface border-b border-line px-8 pt-6 pb-5">
        <div className="flex items-center gap-3">
          <Settings className="h-5 w-5 text-text-2" />
          <h1 className="text-[26px] font-semibold tracking-tight text-text leading-tight m-0">Configuration</h1>
        </div>
        <p className="mt-2 text-[13px] text-text-3 max-w-2xl">
          Tune models, batch sizes, and concurrency. Edits across sections commit as a single batch.
        </p>
      </header>

      {isLoading && (
        <div className="text-center py-16">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-accent mx-auto mb-3" />
          <p className="text-text-3 text-[13px]">Loading configuration...</p>
        </div>
      )}

      {error && !isLoading && (
        <div className="mx-8 mt-6 flex items-center gap-2 p-4 bg-bad-bg border border-bad/30 rounded-md text-bad">
          <AlertCircle className="h-5 w-5" />
          <span>Failed to load configuration</span>
        </div>
      )}

      {!isLoading && !error && config && (
        <div className="px-8 py-6 grid gap-8 lg:grid-cols-[200px_minmax(0,1fr)] pb-32">
          <aside className="hidden lg:block">
            <SectionNav active={activeSection} />
          </aside>

          <div className="space-y-6 min-w-0">
            <SectionCard
              id="models"
              title="Models"
              description="Primary, fallback, embedding and judge model identifiers, plus sampling temperatures."
            >
              {orderedKeys(modelFields, MODEL_META).map((key) => {
                const meta = metaOrFallback(key, MODEL_META);
                const value = modelFields[key] ?? '';
                return (
                  <FieldRow
                    key={key}
                    fieldKey={key}
                    meta={meta}
                    value={value}
                    dirty={modelDirtyKeys.includes(key)}
                    disabled={isRedacted(value)}
                    onChange={(next) => setModelFields((prev) => ({ ...prev, [key]: next }))}
                  />
                );
              })}
            </SectionCard>

            <CorpusSection
              configured={Boolean(config.corpus?.RAG_CORPUS_DATABASE_URL_CONFIGURED)}
              table={config.corpus?.RAG_CORPUS_TABLE ?? 'embeddings'}
            />

            <SectionCard
              id="batch"
              title="Batch Settings"
              description="Controls how many items each pipeline stage processes per round."
            >
              {orderedKeys(batchFields, BATCH_META).map((key) => {
                const meta = metaOrFallback(key, BATCH_META);
                const value = batchFields[key] ?? 0;
                return (
                  <FieldRow
                    key={key}
                    fieldKey={key}
                    meta={meta}
                    value={value}
                    dirty={batchDirtyKeys.includes(key)}
                    disabled={false}
                    onChange={(next) => setBatchFields((prev) => ({ ...prev, [key]: next }))}
                  />
                );
              })}
            </SectionCard>

            <SectionCard
              id="concurrency"
              title="Concurrency Limits"
              description="Maximum parallel workers per pipeline lane. Tune these against API quotas and downstream rate limits."
            >
              {Object.entries(concurrencyFields).map(([key, value]) => (
                <ConcurrencyRow
                  key={key}
                  fieldKey={key}
                  value={value}
                  dirty={concurrencyDirtyKeys.includes(key)}
                  onChange={(next) =>
                    setConcurrencyFields((prev) => ({ ...prev, [key]: next }))
                  }
                />
              ))}
            </SectionCard>
          </div>
        </div>
      )}

      {!isLoading && !error && config && (
        <div className="fixed bottom-0 left-0 right-0 z-30 pointer-events-none">
          <div className="ml-[var(--sidebar-width,0)] flex justify-center px-8 pb-6">
            <div
              role="region"
              aria-label="Save changes"
              className="pointer-events-auto inline-flex items-center gap-4 px-4 py-2.5 bg-surface border border-line-2 rounded-lg shadow-pop"
            >
              {saveSuccess ? (
                <span className="flex items-center gap-2 text-[13px] text-good">
                  <CheckCircle className="h-4 w-4" />
                  Saved
                </span>
              ) : saveError ? (
                <span className="flex items-center gap-2 text-[13px] text-bad">
                  <AlertCircle className="h-4 w-4" />
                  Failed to save: {saveError.message || 'unknown error'}
                </span>
              ) : (
                <span className="text-[13px] text-text-2 tabular-nums">
                  {dirtyCount === 0 ? 'All changes saved' : `${dirtyCount} unsaved change${dirtyCount === 1 ? '' : 's'}`}
                </span>
              )}
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={handleDiscard}
                  disabled={dirtyCount === 0 || isSaving}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-[13px] font-medium text-text-2 bg-surface border border-line-2 hover:bg-surface-2 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  Discard
                </button>
                <button
                  type="button"
                  onClick={handleSave}
                  disabled={isSaving || dirtyCount === 0}
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-md text-[13px] font-medium text-white bg-accent border border-accent hover:bg-accent-2 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
                >
                  <Save className="h-3.5 w-3.5" />
                  {dirtyCount > 0 ? `Save ${dirtyCount} change${dirtyCount === 1 ? '' : 's'}` : 'Save'}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
