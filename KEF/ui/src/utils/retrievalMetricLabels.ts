import type { RetrievalMetricsData } from '../types/evaluation';

export interface RetrievalMetricDefinition {
  key: keyof RetrievalMetricsData;
  label: string;
  group: 'Ranking' | 'Coverage' | 'Source' | 'Diversity';
  valueType?: 'score' | 'count';
}

export const RETRIEVAL_METRICS: RetrievalMetricDefinition[] = [
  { key: 'source_url_recall_at_3', label: 'Source URL Recall@3', group: 'Source' },
  { key: 'source_url_recall_at_1', label: 'Source URL Recall@1', group: 'Source' },
  { key: 'exact_source_url_recall_at_3', label: 'Exact Source Recall@3', group: 'Source' },
  { key: 'exact_source_url_recall_at_1', label: 'Exact Source Recall@1', group: 'Source' },
  { key: 'canonical_source_recall_at_3', label: 'Canonical Recall@3', group: 'Source' },
  { key: 'canonical_source_recall_at_1', label: 'Canonical Recall@1', group: 'Source' },
  { key: 'source_precision_at_3', label: 'Source Precision@3', group: 'Source' },
  { key: 'source_precision_at_1', label: 'Source Precision@1', group: 'Source' },
  { key: 'exact_source_precision_at_3', label: 'Exact Precision@3', group: 'Source' },
  { key: 'exact_source_precision_at_1', label: 'Exact Precision@1', group: 'Source' },
  { key: 'canonical_alias_rate', label: 'Canonical Alias Hit Rate', group: 'Source' },
  { key: 'parent_child_near_miss_rate', label: 'Parent/Child Near Miss', group: 'Source' },
  { key: 'expected_source_missing_rate', label: 'Missing From DB', group: 'Source' },
  { key: 'wrong_source_rate', label: 'Wrong Source', group: 'Source' },
  { key: 'no_retrieval_rate', label: 'No Retrieval', group: 'Source' },
  { key: 'precision_at_3', label: 'Precision@3', group: 'Coverage' },
  { key: 'precision_at_1', label: 'Precision@1', group: 'Coverage' },
  { key: 'retrieval_precision_k', label: 'Retrieval Precision@K', group: 'Coverage' },
  { key: 'recall_at_3', label: 'Recall@3', group: 'Coverage' },
  { key: 'recall_at_1', label: 'Recall@1', group: 'Coverage' },
  { key: 'ap_at_3', label: 'MAP@3', group: 'Ranking' },
  { key: 'ap_at_1', label: 'MAP@1', group: 'Ranking' },
  { key: 'mrr', label: 'MRR', group: 'Ranking' },
  { key: 'ndcg_at_3', label: 'NDCG@3', group: 'Ranking' },
  { key: 'ndcg_at_1', label: 'NDCG@1', group: 'Ranking' },
  { key: 'multi_source_coverage_at_3', label: 'Multi-source Coverage@3', group: 'Source' },
  { key: 'multi_source_coverage_at_1', label: 'Multi-source Coverage@1', group: 'Source' },
  { key: 'required_term_coverage_at_3', label: 'Required Term Coverage@3', group: 'Coverage' },
  { key: 'required_term_coverage_at_1', label: 'Required Term Coverage@1', group: 'Coverage' },
  { key: 'unique_source_count_at_3', label: 'Unique Sources@3', group: 'Diversity', valueType: 'count' },
  { key: 'unique_source_count_at_1', label: 'Unique Sources@1', group: 'Diversity', valueType: 'count' },
  { key: 'expected_source_count', label: 'Expected Sources', group: 'Diversity', valueType: 'count' },
];

export function isRetrievalScoreMetric(key: keyof RetrievalMetricsData): boolean {
  return RETRIEVAL_METRICS.find((metric) => metric.key === key)?.valueType !== 'count';
}
