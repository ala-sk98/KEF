import { render, screen } from '@testing-library/react';
import { DocumentPerformanceTable } from '../DocumentPerformanceTable';
import type { ResponseData } from '../../types/evaluation';

const makeRow = (
  questionId: string,
  composite: number,
  documentSource = 'fare_rules.pdf',
  sourceRecall: number | null = 1,
): ResponseData => ({
  question_id: questionId,
  document_source: documentSource,
  category: 'policy',
  data_source: 'CHAIAgent RAG',
  question: 'Can I change my ticket?',
  ground_truth_answer: 'Yes.',
  rag_answer: 'Yes.',
  ai_judge_reasoning: '',
  scores: {
    groundedness_score: 4,
    answer_quality_score: 3.5,
    groundedness_normalized: 0.8,
    answer_quality_normalized: 0.7,
    composite_score: composite,
    semantic_similarity: 0.9,
    llm_judge_accuracy: 0.8,
    llm_judge_completeness: 0.7,
    llm_judge_relevance: 0.85,
    llm_judge_clarity: 0.9,
    source_document_recall: sourceRecall,
  },
});

describe('DocumentPerformanceTable', () => {
  test('renders document-level RAG aggregates', () => {
    render(<DocumentPerformanceTable responses={[makeRow('q1', 0.8), makeRow('q2', 0.6)]} />);

    expect(screen.getByText('Document Retrieval Performance')).toBeInTheDocument();
    expect(screen.getByText('fare_rules.pdf')).toBeInTheDocument();
    expect(screen.getByText('Groundedness')).toBeInTheDocument();
    expect(screen.getByText('Answer Quality')).toBeInTheDocument();
    expect(screen.getByText('Source URL Recall@3')).toBeInTheDocument();
    expect(screen.getByText('Exact Source Recall@3')).toBeInTheDocument();
    expect(screen.getByText('Canonical Alias Hit Rate')).toBeInTheDocument();
    expect(screen.getByText('Missing From DB')).toBeInTheDocument();
    expect(screen.getByText('Precision@3')).toBeInTheDocument();
    expect(screen.getByText('NDCG@3')).toBeInTheDocument();
    expect(screen.getAllByText('0.700')).toHaveLength(2);
  });

  test('sorts low-recall documents first by default', () => {
    render(
      <DocumentPerformanceTable
        responses={[
          makeRow('q1', 0.8, 'high-recall', 1),
          makeRow('q2', 0.6, 'low-recall', 0),
        ]}
      />,
    );

    const rows = screen.getAllByRole('row');
    expect(rows[1]).toHaveTextContent('low-recall');
    expect(rows[1]).toHaveTextContent('0.000');
    expect(rows[2]).toHaveTextContent('high-recall');
  });

  test('uses full-run document metrics when provided', () => {
    render(
      <DocumentPerformanceTable
        responses={[makeRow('q1', 1, 'current-page-only', 1)]}
        documents={[
          {
            document_source: 'full-run-low',
            groundedness: null,
            answer_quality: null,
            source_recall: 0,
            composite: 0,
            count: 12,
            retrieval_metrics: {
              precision_at_3: 0.25,
              ndcg_at_3: 0.5,
              canonical_alias_rate: 0.5,
              wrong_source_rate: 0.25,
            },
          },
          {
            document_source: 'full-run-high',
            groundedness: null,
            answer_quality: null,
            source_recall: 1,
            composite: 1,
            count: 9,
            retrieval_metrics: {
              precision_at_3: 0.75,
              ndcg_at_3: 1,
              canonical_alias_rate: 0,
              wrong_source_rate: 0,
            },
          },
        ]}
      />,
    );

    expect(screen.getByText('full-run-low')).toBeInTheDocument();
    expect(screen.getByText('full-run-high')).toBeInTheDocument();
    expect(screen.getAllByText('0.250').length).toBeGreaterThan(0);
    expect(screen.getAllByText('0.500').length).toBeGreaterThan(0);
    expect(screen.getAllByText('0.000').length).toBeGreaterThan(0);
    expect(screen.queryByText('current-page-only')).not.toBeInTheDocument();
    expect(screen.getAllByText('\u2014').length).toBeGreaterThan(0);
  });
});
