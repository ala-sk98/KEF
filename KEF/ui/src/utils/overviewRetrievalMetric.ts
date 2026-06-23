import type { MetricsData } from '../types/evaluation';

export interface OverviewRetrievalMetric {
  label: string;
  value: number;
  description: string;
}

function finiteNumber(value: number | null | undefined): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

export function getOverviewRetrievalMetric(metrics: MetricsData): OverviewRetrievalMetric | null {
  const hasRetrievalMetrics = metrics.retrieval_metrics !== undefined;
  const sourceRecall = finiteNumber(
    metrics.retrieval_metrics?.source_url_recall_at_3 ??
      metrics.retrieval_metrics?.source_url_recall_at_8 ??
      metrics.component_metrics.source_document_recall,
  );
  if (sourceRecall !== null) {
    return {
      label: metrics.retrieval_metrics?.source_url_recall_at_3 !== undefined ? 'Source Recall@3' : 'Source Recall@8',
      value: sourceRecall,
      description:
        metrics.retrieval_metrics?.source_url_recall_at_3 !== undefined
          ? 'Expected source URLs retrieved in top 3'
          : 'Expected source URLs retrieved in top 8',
    };
  }

  const recall = finiteNumber(metrics.retrieval_metrics?.recall_at_3 ?? metrics.retrieval_metrics?.recall_at_8);
  if (recall !== null) {
    return {
      label: metrics.retrieval_metrics?.recall_at_3 !== undefined ? 'Recall@3' : 'Recall@8',
      value: recall,
      description:
        metrics.retrieval_metrics?.recall_at_3 !== undefined
          ? 'Relevant retrieval coverage in top 3'
          : 'Relevant retrieval coverage in top 8',
    };
  }

  const map = finiteNumber(metrics.component_metrics.retrieval_map_3 ?? metrics.component_metrics.retrieval_map_8);
  if (hasRetrievalMetrics && map !== null) {
    return {
      label: metrics.component_metrics.retrieval_map_3 !== undefined ? 'MAP@3' : 'MAP@8',
      value: map,
      description:
        metrics.component_metrics.retrieval_map_3 !== undefined
          ? 'Mean average precision for top 3 retrieval'
          : 'Mean average precision for top 8 retrieval',
    };
  }

  return null;
}
