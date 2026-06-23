import React, { useEffect, useState } from 'react';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  ResponsiveContainer,
  CartesianGrid,
} from 'recharts';
import { fetchEvaluationRuns, fetchRunMetrics } from '../api/client';
import { transformEvaluationRuns } from '../api/transformers';
import type { RunTrendPoint } from '../types/evaluation';

const LINE_COLORS: Record<string, string> = {
  composite: '#3b82f6',
  groundedness: '#10b981',
  answer_quality: '#f59e0b',
  source_url_recall_at_3: '#dc2626',
  multi_source_coverage_at_3: '#7c3aed',
};

interface Props {
  currentRunId?: string;
}

export const CrossRunTrends: React.FC<Props> = ({ currentRunId }) => {
  const [trendData, setTrendData] = useState<RunTrendPoint[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const [categoryLabel, setCategoryLabel] = useState('');

  useEffect(() => {
    let cancelled = false;

    async function loadTrends() {
      try {
        const listResp = await fetchEvaluationRuns();
        const allRuns = transformEvaluationRuns(listResp.runs);

        if (cancelled) return;

        const currentRun = allRuns.find((r) => r.id === currentRunId);
        const currentDocType = currentRun?.doc_type ?? '';
        const runs = currentDocType
          ? allRuns.filter((r) => r.doc_type === currentDocType)
          : allRuns.filter((r) => !r.doc_type);

        setCategoryLabel(currentDocType ? currentDocType.toUpperCase() : '');

        if (runs.length === 0) {
          setTrendData([]);
          setIsLoading(false);
          return;
        }

        const results = await Promise.allSettled(
          runs.map((run) => fetchRunMetrics(run.id).then((metrics) => ({ run, metrics }))),
        );

        if (cancelled) return;

        const fulfilled = results.filter(
          (r): r is PromiseFulfilledResult<{ run: typeof runs[0]; metrics: Awaited<ReturnType<typeof fetchRunMetrics>> }> =>
            r.status === 'fulfilled',
        );

        const points: RunTrendPoint[] = fulfilled.map(({ value: { run, metrics } }) => ({
          runId: run.id,
          label: run.label,
          composite: metrics.summary.average_composite_score,
          groundedness:
            metrics.component_scores?.groundedness_normalized?.mean ??
            ((metrics.component_scores?.groundedness_score?.mean ?? 0) / 5),
          answer_quality:
            metrics.component_scores?.answer_quality_normalized?.mean ??
            ((metrics.component_scores?.answer_quality_score?.mean ?? 0) / 5),
          source_url_recall_at_3:
            metrics.retrieval_metrics?.source_url_recall_at_3?.mean ??
            metrics.retrieval_metrics?.source_url_recall_at_8?.mean,
          multi_source_coverage_at_3:
            metrics.retrieval_metrics?.multi_source_coverage_at_3?.mean ??
            metrics.retrieval_metrics?.multi_source_coverage_at_8?.mean,
        }));

        setTrendData(points);
      } catch (e) {
        if (!cancelled) {
          setError(e instanceof Error ? e : new Error(String(e)));
        }
      } finally {
        if (!cancelled) {
          setIsLoading(false);
        }
      }
    }

    loadTrends();
    return () => {
      cancelled = true;
    };
  }, [currentRunId]);

  if (error) {
    return (
      <div className="bg-white p-6 rounded-lg shadow border border-gray-100">
        <h3 className="text-lg font-medium text-gray-900 mb-4">Cross-Run Trends</h3>
        <p className="text-red-600 text-sm">Failed to load trend data</p>
      </div>
    );
  }

  if (isLoading) {
    return (
      <div className="bg-white p-6 rounded-lg shadow border border-gray-100">
        <h3 className="text-lg font-medium text-gray-900 mb-4">Cross-Run Trends</h3>
        <div className="flex items-center gap-2 text-gray-500 text-sm">
          <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-blue-600" />
          Loading trend data...
        </div>
      </div>
    );
  }

  if (trendData.length === 0) {
    return (
      <div className="bg-white p-6 rounded-lg shadow border border-gray-100">
        <h3 className="text-lg font-medium text-gray-900 mb-4">Cross-Run Trends</h3>
        <p className="text-gray-500 text-sm">No evaluation runs available for this category</p>
      </div>
    );
  }

  const hasSourceRecall = trendData.some((point) => typeof point.source_url_recall_at_3 === 'number');
  const hasMultiSourceCoverage = trendData.some((point) => typeof point.multi_source_coverage_at_3 === 'number');

  return (
    <div className="bg-white p-6 rounded-lg shadow border border-gray-100">
      <div className="flex items-center gap-2 mb-4">
        <h3 className="text-lg font-medium text-gray-900">Cross-Run Trends</h3>
        {categoryLabel && (
          <span className="text-xs font-medium px-2 py-0.5 rounded bg-indigo-100 text-indigo-700">
            {categoryLabel}
          </span>
        )}
      </div>
      <div className="h-72">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={trendData} margin={{ top: 10, right: 30, left: 0, bottom: 10 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e5e7eb" />
            <XAxis
              dataKey="label"
              axisLine={false}
              tickLine={false}
              tick={{ fill: '#6b7280', fontSize: 11 }}
              dy={5}
            />
            <YAxis
              domain={[0, 1]}
              axisLine={false}
              tickLine={false}
              tick={{ fill: '#6b7280', fontSize: 12 }}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: 'white',
                border: '1px solid #e5e7eb',
                borderRadius: '0.375rem',
                fontSize: '0.875rem',
              }}
              formatter={(value: number) => (value ?? 0).toFixed(3)}
            />
            <Legend />
            <Line type="monotone" dataKey="composite" name="Composite" stroke={LINE_COLORS.composite} strokeWidth={2} dot={{ r: 4 }} />
            <Line type="monotone" dataKey="groundedness" name="Groundedness" stroke={LINE_COLORS.groundedness} strokeWidth={2} dot={{ r: 4 }} />
            <Line type="monotone" dataKey="answer_quality" name="Answer Quality" stroke={LINE_COLORS.answer_quality} strokeWidth={2} dot={{ r: 4 }} />
            {hasSourceRecall && (
              <Line
                type="monotone"
                dataKey="source_url_recall_at_3"
                name="Source URL Recall@3"
                stroke={LINE_COLORS.source_url_recall_at_3}
                strokeWidth={2}
                dot={{ r: 4 }}
              />
            )}
            {hasMultiSourceCoverage && (
              <Line
                type="monotone"
                dataKey="multi_source_coverage_at_3"
                name="Multi-source Coverage@3"
                stroke={LINE_COLORS.multi_source_coverage_at_3}
                strokeWidth={2}
                dot={{ r: 4 }}
              />
            )}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};
