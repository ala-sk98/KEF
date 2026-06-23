import React, { useMemo, useState } from 'react';
import type { ResponseData, DocumentPerformance, RetrievalMetricsData } from '../types/evaluation';
import { scoreColorClass } from '../utils/scoreColor';
import { isRetrievalScoreMetric, RETRIEVAL_METRICS } from '../utils/retrievalMetricLabels';

interface DocumentPerformanceTableProps {
  responses: ResponseData[];
  documents?: DocumentPerformance[];
}

type BaseSortKey = 'document_source' | 'count' | 'groundedness' | 'answer_quality' | 'source_recall' | 'composite';
type RetrievalSortKey = `retrieval:${keyof RetrievalMetricsData}`;
type SortKey = BaseSortKey | RetrievalSortKey;

interface ColumnDef {
  key: SortKey;
  label: string;
  kind: 'text' | 'count' | 'score' | 'retrieval';
}

function normalizedJudgeScore(score: number | null | undefined, fallback: number): number {
  if (score == null) return fallback;
  return score > 1 ? score / 5 : score;
}

function averageNullable(values: Array<number | null | undefined>): number | null {
  const numeric = values.filter((value): value is number => typeof value === 'number' && Number.isFinite(value));
  if (numeric.length === 0) return null;
  return numeric.reduce((sum, value) => sum + value, 0) / numeric.length;
}

function retrievalMetricValue(
  row: DocumentPerformance,
  key: keyof RetrievalMetricsData,
): number | null {
  return row.retrieval_metrics?.[key] ?? (key === 'source_url_recall_at_3' ? row.source_recall : null);
}

function computeDocumentPerformance(responses: ResponseData[]): DocumentPerformance[] {
  const groups = new Map<string, ResponseData[]>();
  for (const r of responses) {
    const list = groups.get(r.document_source) ?? [];
    list.push(r);
    groups.set(r.document_source, list);
  }

  return Array.from(groups.entries()).map(([doc, items]) => {
    const count = items.length;
    const avg = (fn: (r: ResponseData) => number) =>
      items.reduce((sum, r) => sum + fn(r), 0) / count;

    return {
      document_source: doc,
      groundedness: avg((r) => normalizedJudgeScore(r.scores.groundedness_score, r.scores.llm_judge_accuracy)),
      answer_quality: avg((r) =>
        normalizedJudgeScore(r.scores.answer_quality_score, r.scores.llm_judge_completeness),
      ),
      source_recall: averageNullable(items.map((r) => r.scores.source_document_recall)),
      composite: avg((r) => r.scores.composite_score),
      count,
      retrieval_metrics: Object.fromEntries(
        RETRIEVAL_METRICS.map((metric) => [
          metric.key,
          averageNullable(items.map((r) => r.scores.retrieval_metrics?.[metric.key])),
        ]),
      ) as DocumentPerformance['retrieval_metrics'],
    };
  });
}

const COLUMNS: ColumnDef[] = [
  { key: 'document_source', label: 'Document', kind: 'text' },
  { key: 'count', label: 'Questions', kind: 'count' },
  ...RETRIEVAL_METRICS.map((metric): ColumnDef => ({
    key: `retrieval:${metric.key}`,
    label: metric.label,
    kind: 'retrieval',
  })),
  { key: 'composite', label: 'Composite', kind: 'score' },
  { key: 'groundedness', label: 'Groundedness', kind: 'score' },
  { key: 'answer_quality', label: 'Answer Quality', kind: 'score' },
];

function getSortValue(row: DocumentPerformance, key: SortKey): string | number | null {
  if (key.startsWith('retrieval:')) {
    return retrievalMetricValue(row, key.replace('retrieval:', '') as keyof RetrievalMetricsData);
  }
  return row[key as BaseSortKey];
}

function formatMetricValue(value: number | null | undefined, key?: keyof RetrievalMetricsData): string {
  if (value == null) return '\u2014';
  if (key && !isRetrievalScoreMetric(key)) return value.toFixed(1);
  return value.toFixed(3);
}

export const DocumentPerformanceTable: React.FC<DocumentPerformanceTableProps> = ({ responses, documents }) => {
  const [sortKey, setSortKey] = useState<SortKey>('source_recall');
  const [sortDesc, setSortDesc] = useState(false);
  const responseData = useMemo(() => computeDocumentPerformance(responses), [responses]);
  const data = documents?.length ? documents : responseData;

  const sorted = useMemo(() => {
    const copy = [...data];
    copy.sort((a, b) => {
      const av = getSortValue(a, sortKey);
      const bv = getSortValue(b, sortKey);
      if (typeof av === 'string' && typeof bv === 'string') {
        return sortDesc ? bv.localeCompare(av) : av.localeCompare(bv);
      }
      if (av == null && bv == null) return 0;
      if (av == null) return 1;
      if (bv == null) return -1;
      return sortDesc ? (bv as number) - (av as number) : (av as number) - (bv as number);
    });
    return copy;
  }, [data, sortKey, sortDesc]);

  const handleSort = (key: SortKey) => {
    if (key === sortKey) {
      setSortDesc((prev) => !prev);
    } else {
      setSortKey(key);
      setSortDesc(true);
    }
  };

  const formatScore = (score: number | null | undefined) => (
    score == null ? '\u2014' : score.toFixed(3)
  );
  const documentCount = data.length;
  const questionCount = data.reduce((sum, row) => sum + row.count, 0);

  return (
    <div className="bg-white p-6 rounded-lg shadow border border-gray-100">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h3 className="text-lg font-medium text-gray-900">Document Retrieval Performance</h3>
        <div className="flex flex-wrap gap-2 text-xs font-medium text-gray-600">
          <span className="rounded-md bg-gray-100 px-2 py-1">{documentCount.toLocaleString()} documents</span>
          <span className="rounded-md bg-gray-100 px-2 py-1">{questionCount.toLocaleString()} questions</span>
        </div>
      </div>
      {data.length === 0 ? (
        <p className="text-gray-500 text-sm">No document data available</p>
      ) : (
        <div className="max-h-[68vh] overflow-auto border border-gray-100">
          <table className="min-w-[2400px] text-xs">
            <thead>
              <tr className="border-b border-gray-200 bg-gray-50">
                {COLUMNS.map((col) => (
                  <th
                    key={col.key}
                    onClick={() => handleSort(col.key)}
                    className={`whitespace-nowrap px-3 py-2 text-left font-medium text-gray-600 cursor-pointer hover:text-gray-900 select-none ${
                      col.key === 'document_source' ? 'sticky left-0 z-20 bg-gray-50 min-w-56' : ''
                    }`}
                  >
                    {col.label}
                    {sortKey === col.key && (
                      <span className="ml-1">{sortDesc ? '\u25BC' : '\u25B2'}</span>
                    )}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {sorted.map((row) => (
                <tr key={row.document_source} className="border-b border-gray-100 hover:bg-gray-50">
                  {COLUMNS.map((col) => {
                    if (col.key === 'document_source') {
                      return (
                        <td
                          key={col.key}
                          className="sticky left-0 z-10 bg-white px-3 py-2 font-medium text-gray-900"
                        >
                          {row.document_source}
                        </td>
                      );
                    }
                    if (col.key === 'count') {
                      return (
                        <td key={col.key} className="whitespace-nowrap px-3 py-2 text-gray-700">
                          {row.count.toLocaleString()}
                        </td>
                      );
                    }
                    if (col.key.startsWith('retrieval:')) {
                      const metricKey = col.key.replace('retrieval:', '') as keyof RetrievalMetricsData;
                      const value = retrievalMetricValue(row, metricKey);
                      const colorClass = isRetrievalScoreMetric(metricKey)
                        ? scoreColorClass(value)
                        : 'bg-gray-100 text-gray-800';
                      return (
                        <td key={col.key} className={`whitespace-nowrap px-3 py-2 ${colorClass}`}>
                          {formatMetricValue(value, metricKey)}
                        </td>
                      );
                    }
                    const value = row[col.key as 'groundedness' | 'answer_quality' | 'source_recall' | 'composite'];
                    return (
                      <td key={col.key} className={`whitespace-nowrap px-3 py-2 ${scoreColorClass(value)}`}>
                        {formatScore(value)}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
