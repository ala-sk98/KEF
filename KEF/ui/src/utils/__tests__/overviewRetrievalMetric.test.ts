import { describe, expect, test } from 'vitest';
import { getOverviewRetrievalMetric } from '../overviewRetrievalMetric';
import type { MetricsData } from '../../types/evaluation';

function makeMetrics(partial: Partial<MetricsData> = {}): MetricsData {
  return {
    overall_performance: {
      total_questions: 1,
      successful_evaluations: 1,
      average_composite_score: 0.7,
      pass_rates: { acceptable_0_7: 1, good_0_8: 0 },
    },
    component_metrics: {
      groundedness_score: 4,
      answer_quality_score: 4,
      groundedness_normalized: 0.8,
      answer_quality_normalized: 0.8,
      semantic_similarity: 0.9,
      retrieval_map_8: 0.6,
    },
    score_distribution: {
      excellent: 0,
      good: 0,
      acceptable: 1,
      poor: 0,
      failing: 0,
    },
    ...partial,
  };
}

describe('getOverviewRetrievalMetric', () => {
  test('prefers source recall when expected source metrics exist', () => {
    const metric = getOverviewRetrievalMetric(
      makeMetrics({
        retrieval_metrics: {
          ap_at_1: 0.6,
          ap_at_3: 0.6,
          mrr: 0.6,
          precision_at_1: 0.5,
          precision_at_3: 0.4,
          recall_at_3: 0.9,
          ndcg_at_1: 0.7,
          ndcg_at_3: 0.7,
          source_url_recall_at_3: 0.5,
        },
      }),
    );

    expect(metric).toEqual({
      label: 'Source Recall@3',
      value: 0.5,
      description: 'Expected source URLs retrieved in top 3',
    });
  });

  test('falls back to generic recall before MAP', () => {
    const metric = getOverviewRetrievalMetric(
      makeMetrics({
        retrieval_metrics: {
          ap_at_1: 0.6,
          ap_at_3: 0.6,
          mrr: 0.6,
          precision_at_1: 0.5,
          precision_at_3: 0.4,
          recall_at_3: 0.9,
          ndcg_at_1: 0.7,
          ndcg_at_3: 0.7,
        },
      }),
    );

    expect(metric?.label).toBe('Recall@3');
    expect(metric?.value).toBe(0.9);
  });

  test('does not invent a retrieval card for runs without retrieval data', () => {
    expect(getOverviewRetrievalMetric(makeMetrics())).toBeNull();
  });
});
