import React from 'react';
import type {
  RetrievalMetricsData,
  SourceMatchDiagnostics,
  SourceMatchDiagnosticExample,
  SourceMissSummary,
} from '../types/evaluation';
import { isRetrievalScoreMetric, RETRIEVAL_METRICS } from '../utils/retrievalMetricLabels';

interface RetrievalMetricsProps {
  data: RetrievalMetricsData | undefined;
  sourceMissSummary?: SourceMissSummary;
  sourceMatchDiagnostics?: SourceMatchDiagnostics;
}

function barColor(value: number): string {
  if (value >= 0.8) return 'bg-green-500';
  if (value >= 0.5) return 'bg-yellow-500';
  return 'bg-red-500';
}

function percent(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

function formatMetric(value: number, isScore: boolean): string {
  return isScore ? value.toFixed(3) : value.toFixed(1);
}

function compactUrl(sourceUrl: string): string {
  try {
    const url = new URL(sourceUrl);
    return `${url.hostname}${url.pathname}`;
  } catch {
    return sourceUrl;
  }
}

function isHttpUrl(value: string): boolean {
  try {
    const url = new URL(value);
    return url.protocol === 'http:' || url.protocol === 'https:';
  } catch {
    return false;
  }
}

const SourceValue: React.FC<{ source: string; className: string; children?: React.ReactNode }> = ({
  source,
  className,
  children,
}) => {
  const label = children ?? (isHttpUrl(source) ? compactUrl(source) : source);
  if (!isHttpUrl(source)) {
    return (
      <span className={className} title={source}>
        {label}
      </span>
    );
  }
  return (
    <a href={source} target="_blank" rel="noreferrer" className={className} title={source}>
      {label}
    </a>
  );
};

const SourceMissSummaryPanel: React.FC<{ summary?: SourceMissSummary }> = ({ summary }) => {
  if (!summary || summary.rows_with_expected_sources === 0) return null;

  const stats = [
    { label: 'Rows with sources', value: summary.rows_with_expected_sources },
    { label: 'Full hits', value: summary.full_source_hits },
    { label: 'Partial hits', value: summary.partial_source_hits },
    { label: 'No hits', value: summary.no_source_hits },
    { label: 'Miss rate', value: percent(summary.strict_source_miss_rate) },
  ];

  return (
    <div className="mt-8 border-t border-gray-200 pt-6">
      <h4 className="text-base font-medium text-gray-900 mb-4">Source Miss Summary</h4>
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3 mb-5">
        {stats.map((stat) => (
          <div key={stat.label} className="border-l border-gray-200 pl-3 py-1">
            <div className="text-xs font-medium uppercase tracking-wide text-gray-500">{stat.label}</div>
            <div className="text-lg font-semibold text-gray-900">{stat.value}</div>
          </div>
        ))}
      </div>

      {summary.expected_source_misses.length > 0 && (
        <div className="mb-6 overflow-x-auto">
          <table className="min-w-full divide-y divide-gray-200 text-sm">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-3 py-2 text-left font-semibold text-gray-700">Expected Source</th>
                <th className="px-3 py-2 text-left font-semibold text-gray-700">Misses</th>
                <th className="px-3 py-2 text-left font-semibold text-gray-700">Common Retrieved Sources</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100 bg-white">
              {summary.expected_source_misses.map((pattern) => (
                <tr key={pattern.source_url}>
                  <td className="px-3 py-3 align-top">
                    <SourceValue
                      className="block max-w-md truncate font-medium text-blue-700 hover:text-blue-900"
                      source={pattern.source_url}
                    />
                    <div className="mt-1 text-xs text-gray-500">
                      {pattern.miss_count} of {pattern.total_count} expected rows missed ({percent(pattern.miss_rate)})
                    </div>
                  </td>
                  <td className="px-3 py-3 align-top font-semibold text-gray-900">{pattern.miss_count}</td>
                  <td className="px-3 py-3 align-top">
                    {pattern.top_retrieved_sources.length > 0 ? (
                      <div className="space-y-1">
                        {pattern.top_retrieved_sources.map((source) => (
                          <SourceValue
                            key={`${pattern.source_url}-${source.source_url}`}
                            className="block max-w-md truncate text-gray-700 hover:text-gray-900"
                            source={source.source_url}
                          >
                            {source.title || compactUrl(source.source_url)} ({source.count})
                          </SourceValue>
                        ))}
                      </div>
                    ) : (
                      <span className="text-gray-400">No retrieved sources</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {summary.examples.length > 0 && (
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-gray-200 text-sm">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-3 py-2 text-left font-semibold text-gray-700">Question</th>
                <th className="px-3 py-2 text-left font-semibold text-gray-700">Recall</th>
                <th className="px-3 py-2 text-left font-semibold text-gray-700">Expected</th>
                <th className="px-3 py-2 text-left font-semibold text-gray-700">Top Retrieved</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100 bg-white">
              {summary.examples.map((example) => (
                <tr key={example.question_id}>
                  <td className="px-3 py-3 align-top">
                    <div className="font-medium text-gray-900">{example.question_id}</div>
                    <div className="mt-1 max-w-sm text-gray-600 line-clamp-3">{example.question}</div>
                  </td>
                  <td className="px-3 py-3 align-top font-medium text-gray-900">
                    {example.source_document_recall.toFixed(2)}
                  </td>
                  <td className="px-3 py-3 align-top">
                    <div className="space-y-1">
                      {example.expected_sources.map((source) => (
                        <SourceValue
                          key={source}
                          className="block max-w-xs truncate text-blue-700 hover:text-blue-900"
                          source={source}
                        >
                          {isHttpUrl(source) ? compactUrl(source) : source}
                        </SourceValue>
                      ))}
                    </div>
                  </td>
                  <td className="px-3 py-3 align-top">
                    <div className="space-y-1">
                      {example.retrieved_sources.map((source) => (
                        <SourceValue
                          key={`${example.question_id}-${source.rank}-${source.source_url}`}
                          className="block max-w-xs truncate text-gray-700 hover:text-gray-900"
                          source={source.source_url}
                        >
                          {source.rank}. {source.title || compactUrl(source.source_url)}
                        </SourceValue>
                      ))}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};

const SourceList: React.FC<{ sources: string[]; className?: string }> = ({ sources, className }) => {
  if (sources.length === 0) {
    return <span className="text-gray-400">None</span>;
  }
  return (
    <div className="space-y-1">
      {sources.map((source) => (
        <SourceValue
          key={source}
          className={className ?? 'block max-w-xs truncate text-blue-700 hover:text-blue-900'}
          source={source}
        />
      ))}
    </div>
  );
};

const RetrievedSourceList: React.FC<{ sources: SourceMatchDiagnosticExample['retrieved_sources'] }> = ({
  sources,
}) => {
  if (sources.length === 0) {
    return <span className="text-gray-400">No retrieved sources</span>;
  }
  return (
    <div className="space-y-1">
      {sources.map((source) => (
        <SourceValue
          key={`${source.rank}-${source.source_url}`}
          className="block max-w-xs truncate text-gray-700 hover:text-gray-900"
          source={source.source_url}
        >
          {source.rank}. {source.title || compactUrl(source.source_url)}
        </SourceValue>
      ))}
    </div>
  );
};

const SourceMatchDiagnosticsPanel: React.FC<{ diagnostics?: SourceMatchDiagnostics }> = ({ diagnostics }) => {
  if (!diagnostics || diagnostics.rows_with_expected_sources === 0) return null;

  const stats = [
    { label: 'Exact hits', count: diagnostics.exact_hits, rate: diagnostics.exact_hit_rate },
    { label: 'Canonical hits', count: diagnostics.canonical_hits, rate: diagnostics.canonical_hit_rate },
    { label: 'Alias hits', count: diagnostics.canonical_alias_hits, rate: diagnostics.canonical_alias_rate },
    {
      label: 'Parent/child near misses',
      count: diagnostics.parent_child_near_misses,
      rate: diagnostics.parent_child_near_miss_rate,
    },
    { label: 'Missing from DB', count: diagnostics.expected_source_missing, rate: diagnostics.expected_source_missing_rate },
    { label: 'Wrong source', count: diagnostics.wrong_source, rate: diagnostics.wrong_source_rate },
    { label: 'No retrieval', count: diagnostics.no_retrieval, rate: diagnostics.no_retrieval_rate },
  ];
  const examples = Object.values(diagnostics.examples_by_category).flat();

  return (
    <div className="mt-8 border-t border-gray-200 pt-6">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h4 className="text-base font-medium text-gray-900">Source Match Diagnostics</h4>
        <div className="flex flex-wrap gap-2 text-xs font-medium text-gray-600">
          <span className="rounded-md bg-gray-100 px-2 py-1">
            {diagnostics.rows_with_expected_sources.toLocaleString()} rows
          </span>
          <span className="rounded-md bg-gray-100 px-2 py-1">Top {diagnostics.top_k}</span>
          <span className="rounded-md bg-gray-100 px-2 py-1">
            {diagnostics.corpus_presence_available ? 'Corpus checked' : 'Corpus unavailable'}
          </span>
        </div>
      </div>

      <div className="mb-6 grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-7">
        {stats.map((stat) => (
          <div key={stat.label} className="border-l border-gray-200 py-1 pl-3">
            <div className="text-xs font-medium uppercase tracking-wide text-gray-500">{stat.label}</div>
            <div className="text-lg font-semibold text-gray-900">{stat.count.toLocaleString()}</div>
            <div className="text-xs text-gray-500">{percent(stat.rate)}</div>
          </div>
        ))}
      </div>

      {diagnostics.missing_expected_sources.length > 0 && (
        <div className="mb-6">
          <h5 className="mb-2 text-sm font-semibold text-gray-700">Expected Sources Missing From DB</h5>
          <div className="overflow-x-auto border border-gray-100">
            <table className="min-w-full divide-y divide-gray-200 text-sm">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-3 py-2 text-left font-semibold text-gray-700">Expected Source</th>
                  <th className="px-3 py-2 text-left font-semibold text-gray-700">Rows</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100 bg-white">
                {diagnostics.missing_expected_sources.map((source) => (
                  <tr key={source.source_url}>
                    <td className="px-3 py-3">
                      <SourceValue
                        className="block max-w-3xl truncate font-medium text-blue-700 hover:text-blue-900"
                        source={source.source_url}
                      />
                    </td>
                    <td className="whitespace-nowrap px-3 py-3 font-semibold text-gray-900">{source.count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {examples.length > 0 && (
        <div>
          <h5 className="mb-2 text-sm font-semibold text-gray-700">Diagnostic Examples</h5>
          <div className="max-h-[34rem] overflow-auto border border-gray-100">
            <table className="min-w-[1100px] divide-y divide-gray-200 text-sm">
              <thead className="sticky top-0 z-10 bg-gray-50">
                <tr>
                  <th className="px-3 py-2 text-left font-semibold text-gray-700">Category</th>
                  <th className="px-3 py-2 text-left font-semibold text-gray-700">Question</th>
                  <th className="px-3 py-2 text-left font-semibold text-gray-700">Expected</th>
                  <th className="px-3 py-2 text-left font-semibold text-gray-700">Top Retrieved</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100 bg-white">
                {examples.map((example) => (
                  <tr key={`${example.category}-${example.question_id}`}>
                    <td className="whitespace-nowrap px-3 py-3 align-top">
                      <span className="font-medium text-gray-900">{example.category_label}</span>
                      <div className="mt-1 text-xs text-gray-500">{example.document_id}</div>
                    </td>
                    <td className="px-3 py-3 align-top">
                      <div className="font-medium text-gray-900">{example.question_id}</div>
                      <div className="mt-1 max-w-sm text-gray-600 line-clamp-3">{example.question}</div>
                    </td>
                    <td className="px-3 py-3 align-top">
                      <SourceList sources={example.expected_sources} />
                      {example.missing_expected_sources.length > 0 && (
                        <div className="mt-2 text-xs font-medium text-red-700">
                          Missing: {example.missing_expected_sources.length}
                        </div>
                      )}
                    </td>
                    <td className="px-3 py-3 align-top">
                      <RetrievedSourceList sources={example.retrieved_sources} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};

export const RetrievalMetrics: React.FC<RetrievalMetricsProps> = ({
  data,
  sourceMissSummary,
  sourceMatchDiagnostics,
}) => {
  if (!data) return null;
  const metricsToRender = RETRIEVAL_METRICS.filter(({ key }) => data[key] !== undefined);
  const groups = ['Source', 'Coverage', 'Ranking', 'Diversity'] as const;

  return (
    <div className="bg-white p-6 rounded-lg shadow border border-gray-100">
      <h3 className="text-lg font-medium text-gray-900 mb-4">Retrieval Metrics</h3>
      <div className="space-y-6">
        {groups.map((group) => {
          const groupMetrics = metricsToRender.filter((metric) => metric.group === group);
          if (groupMetrics.length === 0) return null;
          return (
            <section key={group}>
              <h4 className="mb-3 text-sm font-semibold uppercase tracking-wide text-gray-500">{group}</h4>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
                {groupMetrics.map(({ key, label }) => {
                  const value = data[key] ?? 0;
                  const isScore = isRetrievalScoreMetric(key);
                  return (
                    <div key={key} className="flex flex-col gap-1 rounded-md border border-gray-100 p-3">
                      <div className="flex justify-between gap-3 text-sm">
                        <span className="text-gray-600 font-medium">{label}</span>
                        <span className="text-gray-900 font-semibold">{formatMetric(value, isScore)}</span>
                      </div>
                      <div className="h-2 bg-gray-200 rounded-full overflow-hidden">
                        <div
                          data-testid="metric-bar"
                          className={`h-full rounded-full ${isScore ? barColor(value) : 'bg-gray-500'}`}
                          style={{ width: `${Math.min(value, 1) * 100}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </section>
          );
        })}
      </div>
      <SourceMatchDiagnosticsPanel diagnostics={sourceMatchDiagnostics} />
      <SourceMissSummaryPanel summary={sourceMissSummary} />
    </div>
  );
};
