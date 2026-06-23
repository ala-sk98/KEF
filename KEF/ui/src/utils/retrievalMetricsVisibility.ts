import type { RetrievalMetricsData } from '../types/evaluation';

/**
 * Determines whether the RetrievalMetrics panel should render for a given run.
 *
 * The panel is meaningful only for evaluations that produce non-empty
 * retrieval scores.
 *
 * Returns true only when:
 * - The retrieval metrics payload is present, AND
 * - At least one metric key holds a meaningful (non-zero, non-null) value.
 */
export function shouldShowRetrievalMetrics(
  data: RetrievalMetricsData | null | undefined,
  evaluationMode?: string | null,
): boolean {
  void evaluationMode;
  if (!data) {
    return false;
  }
  const values = Object.values(data);
  if (values.length === 0) {
    return false;
  }
  return values.some((v) => typeof v === 'number' && v > 0);
}
