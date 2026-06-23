import { render, screen } from '@testing-library/react';
import { Charts } from '../Charts';
import type { MetricsData } from '../../types/evaluation';

const metrics: MetricsData = {
  overall_performance: {
    total_questions: 10,
    successful_evaluations: 10,
    average_composite_score: 0.75,
    pass_rates: { acceptable_0_7: 0.7, good_0_8: 0.5 },
  },
  component_metrics: {
    semantic_similarity: 0.91,
    groundedness_score: 4.0,
    answer_quality_score: 3.5,
    groundedness_normalized: 0.8,
    answer_quality_normalized: 0.7,
    retrieval_map_8: 0.62,
    retrieval_map_3: 0.62,
  },
  retrieval_metrics: {
    ap_at_1: 0.7,
    ap_at_3: 0.62,
    mrr: 0.7,
    precision_at_1: 0.5,
    precision_at_3: 0.4,
    recall_at_3: 0.8,
    ndcg_at_1: 0.7,
    ndcg_at_3: 0.7,
    source_url_recall_at_3: 0.43,
  },
  score_distribution: {
    excellent: 1,
    good: 3,
    acceptable: 3,
    poor: 2,
    failing: 1,
  },
};

describe('Charts', () => {
  test('labels the retrieval component as source recall when available', () => {
    render(<Charts metrics={metrics} />);

    expect(screen.getAllByText('Source Recall@3').length).toBeGreaterThan(0);
  });
});
