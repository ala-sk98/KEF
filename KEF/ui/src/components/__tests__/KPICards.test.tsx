import { render, screen } from '@testing-library/react';
import { KPICards } from '../KPICards';
import type { MetricsData } from '../../types/evaluation';

const metrics: MetricsData = {
  overall_performance: {
    total_questions: 10,
    successful_evaluations: 9,
    average_composite_score: 0.82,
    pass_rates: { acceptable_0_7: 0.8, good_0_8: 0.6 },
  },
  component_metrics: {
    semantic_similarity: 0.91,
    groundedness_score: 4.5,
    answer_quality_score: 4.0,
    groundedness_normalized: 0.9,
    answer_quality_normalized: 0.8,
    retrieval_map_8: 0.66,
    retrieval_map_3: 0.66,
  },
  retrieval_metrics: {
    ap_at_1: 0.7,
    ap_at_3: 0.66,
    mrr: 0.7,
    precision_at_1: 0.5,
    precision_at_3: 0.4,
    recall_at_3: 0.8,
    ndcg_at_1: 0.7,
    ndcg_at_3: 0.7,
    source_url_recall_at_3: 0.78,
  },
  score_distribution: {
    excellent: 1,
    good: 5,
    acceptable: 2,
    poor: 1,
    failing: 1,
  },
};

describe('KPICards', () => {
  test('renders RAG quality tiles', () => {
    render(<KPICards metrics={metrics} />);

    expect(screen.getByText('Avg Composite Score')).toBeInTheDocument();
    expect(screen.getByText('Groundedness')).toBeInTheDocument();
    expect(screen.getByText('4.5/5')).toBeInTheDocument();
    expect(screen.getByText('Answer Quality')).toBeInTheDocument();
    expect(screen.getByText('4.0/5')).toBeInTheDocument();
    expect(screen.getByText('Source Recall@3')).toBeInTheDocument();
    expect(screen.getByText('78%')).toBeInTheDocument();
    expect(screen.getByText('Pass Rate (>0.7)')).toBeInTheDocument();
  });
});
