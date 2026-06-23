import { shouldShowRetrievalMetrics } from '../retrievalMetricsVisibility';
import type { RetrievalMetricsData } from '../../types/evaluation';

const zeroMetrics: RetrievalMetricsData = {
  ap_at_1: 0,
  ap_at_3: 0,
  mrr: 0,
  precision_at_1: 0,
  precision_at_3: 0,
  recall_at_3: 0,
  ndcg_at_1: 0,
  ndcg_at_3: 0,
};

const populatedMetrics: RetrievalMetricsData = {
  ...zeroMetrics,
  precision_at_3: 0.75,
};

describe('shouldShowRetrievalMetrics', () => {
  test('returns false when data is null or undefined', () => {
    expect(shouldShowRetrievalMetrics(null)).toBe(false);
    expect(shouldShowRetrievalMetrics(undefined)).toBe(false);
    expect(shouldShowRetrievalMetrics(null, 'rag')).toBe(false);
    expect(shouldShowRetrievalMetrics(undefined, '')).toBe(false);
  });

  test('returns false when all metric values are zero', () => {
    expect(shouldShowRetrievalMetrics(zeroMetrics)).toBe(false);
    expect(shouldShowRetrievalMetrics(zeroMetrics, 'rag')).toBe(false);
    expect(shouldShowRetrievalMetrics(zeroMetrics, '')).toBe(false);
  });

  test('returns true when at least one metric is positive', () => {
    expect(shouldShowRetrievalMetrics(populatedMetrics, 'rag')).toBe(true);
  });

  test('returns true when evaluation_mode is unspecified but data is populated', () => {
    expect(shouldShowRetrievalMetrics(populatedMetrics)).toBe(true);
    expect(shouldShowRetrievalMetrics(populatedMetrics, '')).toBe(true);
    expect(shouldShowRetrievalMetrics(populatedMetrics, undefined)).toBe(true);
    expect(shouldShowRetrievalMetrics(populatedMetrics, null)).toBe(true);
  });

  test('returns false when given an empty object', () => {
    expect(shouldShowRetrievalMetrics({} as RetrievalMetricsData)).toBe(false);
  });
});
