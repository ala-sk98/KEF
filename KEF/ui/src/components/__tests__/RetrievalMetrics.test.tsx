import { render, screen } from '@testing-library/react';
import { RetrievalMetrics } from '../RetrievalMetrics';
import type { RetrievalMetricsData } from '../../types/evaluation';

const mockRetrieval: RetrievalMetricsData = {
  ap_at_1: 0.889,
  ap_at_3: 0.887,
  mrr: 0.765,
  precision_at_1: 0.667,
  precision_at_3: 0.597,
  recall_at_3: 0.812,
  ndcg_at_1: 1.0,
  ndcg_at_3: 0.999,
};

describe('RetrievalMetrics', () => {
  test('renders heading when data is provided', () => {
    render(<RetrievalMetrics data={mockRetrieval} />);
    expect(screen.getByText(/retrieval metrics/i)).toBeInTheDocument();
  });

  test('displays all metric labels', () => {
    render(<RetrievalMetrics data={mockRetrieval} />);
    expect(screen.getByText('MAP@1')).toBeInTheDocument();
    expect(screen.getByText('MAP@3')).toBeInTheDocument();
    expect(screen.getByText('MRR')).toBeInTheDocument();
    expect(screen.getByText('Precision@1')).toBeInTheDocument();
    expect(screen.getByText('Precision@3')).toBeInTheDocument();
    expect(screen.getByText('Recall@3')).toBeInTheDocument();
    expect(screen.getByText('NDCG@1')).toBeInTheDocument();
    expect(screen.getByText('NDCG@3')).toBeInTheDocument();
  });

  test('displays metric values formatted to 3 decimal places', () => {
    render(<RetrievalMetrics data={mockRetrieval} />);
    // Use unique values to avoid multiple-match issues
    expect(screen.getByText('0.887')).toBeInTheDocument();
    expect(screen.getByText('0.667')).toBeInTheDocument();
    expect(screen.getByText('0.597')).toBeInTheDocument();
  });

  test('renders bar visualizations for each metric', () => {
    const { container } = render(<RetrievalMetrics data={mockRetrieval} />);
    const bars = container.querySelectorAll('[data-testid="metric-bar"]');
    expect(bars.length).toBe(8);
  });

  test('displays source-grounded metrics when present', () => {
    render(
      <RetrievalMetrics
        data={{
          ...mockRetrieval,
          source_precision_at_1: 0.5,
          source_precision_at_3: 0.4,
          source_url_recall_at_1: 0.5,
          source_url_recall_at_3: 0.5,
          multi_source_coverage_at_1: 0.5,
          multi_source_coverage_at_3: 0.5,
          unique_source_count_at_1: 2,
          unique_source_count_at_3: 3,
          required_term_coverage_at_1: 0.5,
          required_term_coverage_at_3: 0.75,
        }}
      />,
    );

    expect(screen.getByText('Source Precision@1')).toBeInTheDocument();
    expect(screen.getByText('Source Precision@3')).toBeInTheDocument();
    expect(screen.getByText('Source URL Recall@1')).toBeInTheDocument();
    expect(screen.getByText('Source URL Recall@3')).toBeInTheDocument();
    expect(screen.getByText('Multi-source Coverage@1')).toBeInTheDocument();
    expect(screen.getByText('Multi-source Coverage@3')).toBeInTheDocument();
    expect(screen.getByText('Unique Sources@1')).toBeInTheDocument();
    expect(screen.getByText('Unique Sources@3')).toBeInTheDocument();
    expect(screen.getByText('Required Term Coverage@1')).toBeInTheDocument();
    expect(screen.getByText('Required Term Coverage@3')).toBeInTheDocument();
  });

  test('displays source miss summary when present', () => {
    render(
      <RetrievalMetrics
        data={mockRetrieval}
        sourceMissSummary={{
          rows_with_expected_sources: 2,
          full_source_hits: 1,
          partial_source_hits: 0,
          no_source_hits: 1,
          strict_source_misses: 1,
          strict_source_miss_rate: 0.5,
          sample_limit: 25,
          expected_source_misses: [
            {
              source_url: 'https://www.aircanada.com/ca/en/aco/home/refunds.html',
              miss_count: 1,
              total_count: 2,
              miss_rate: 0.5,
              top_retrieved_sources: [
                {
                  source_url: 'https://www.aircanada.com/ca/en/aco/home/fly/customer-support/refund-services.html',
                  title: 'Refund Services',
                  count: 1,
                },
              ],
            },
          ],
          examples: [
            {
              question_id: 'faq_1',
              document_id: 'refunds',
              question: 'Where does a refund go?',
              expected_sources: ['https://www.aircanada.com/ca/en/aco/home/refunds.html'],
              retrieved_sources: [
                {
                  rank: 1,
                  source_url: 'https://www.aircanada.com/ca/en/aco/home/fly/customer-support/refund-services.html',
                  title: 'Refund Services',
                },
              ],
              source_document_recall: 0,
            },
          ],
        }}
      />,
    );

    expect(screen.getByText('Source Miss Summary')).toBeInTheDocument();
    expect(screen.getByText('Rows with sources')).toBeInTheDocument();
    expect(screen.getByText('Miss rate')).toBeInTheDocument();
    expect(screen.getByText('50.0%')).toBeInTheDocument();
    expect(screen.getByText('1 of 2 expected rows missed (50.0%)')).toBeInTheDocument();
    expect(screen.getByText('faq_1')).toBeInTheDocument();
    expect(screen.getAllByRole('link', { name: /Refund Services/ })).toHaveLength(2);
  });

  test('displays source match diagnostics when present', () => {
    render(
      <RetrievalMetrics
        data={mockRetrieval}
        sourceMatchDiagnostics={{
          top_k: 3,
          rows_with_expected_sources: 4,
          corpus_presence_available: true,
          exact_hits: 1,
          exact_hit_rate: 0.25,
          canonical_hits: 2,
          canonical_hit_rate: 0.5,
          canonical_alias_hits: 1,
          canonical_alias_rate: 0.25,
          parent_child_near_misses: 1,
          parent_child_near_miss_rate: 0.25,
          expected_source_missing: 1,
          expected_source_missing_rate: 0.25,
          wrong_source: 0,
          wrong_source_rate: 0,
          no_retrieval: 0,
          no_retrieval_rate: 0,
          category_counts: { canonical_alias_hit: 1, expected_source_missing: 1 },
          missing_expected_sources: [
            { source_url: 'https://www.aircanada.com/missing-source.html', count: 1 },
          ],
          examples_by_category: {
            canonical_alias_hit: [
              {
                question_id: 'q-alias',
                document_id: 'refunds',
                question: 'How do refunds work?',
                expected_sources: ['https://www.aircanada.com/cancellation-refund.html'],
                retrieved_sources: [
                  {
                    rank: 1,
                    source_url: 'https://www.aircanada.com/refund-services.html',
                    title: 'Refund Services',
                  },
                ],
                category: 'canonical_alias_hit',
                category_label: 'Canonical alias hit',
                exact_hit: false,
                canonical_alias_hit: true,
                canonical_hit: true,
                parent_child_near_miss: false,
                expected_source_missing: false,
                missing_expected_sources: [],
                wrong_source: false,
                no_retrieval: false,
              },
            ],
            expected_source_missing: [
              {
                question_id: 'q-missing',
                document_id: 'missing',
                question: 'Where is this page?',
                expected_sources: ['https://www.aircanada.com/missing-source.html'],
                retrieved_sources: [],
                category: 'expected_source_missing',
                category_label: 'Expected source missing from DB',
                exact_hit: false,
                canonical_alias_hit: false,
                canonical_hit: false,
                parent_child_near_miss: false,
                expected_source_missing: true,
                missing_expected_sources: ['https://www.aircanada.com/missing-source.html'],
                wrong_source: false,
                no_retrieval: false,
              },
            ],
          },
        }}
      />,
    );

    expect(screen.getByText('Source Match Diagnostics')).toBeInTheDocument();
    expect(screen.getByText('Top 3')).toBeInTheDocument();
    expect(screen.getByText('Corpus checked')).toBeInTheDocument();
    expect(screen.getByText('Alias hits')).toBeInTheDocument();
    expect(screen.getByText('Parent/child near misses')).toBeInTheDocument();
    expect(screen.getByText('Expected Sources Missing From DB')).toBeInTheDocument();
    expect(screen.getByText('q-alias')).toBeInTheDocument();
    expect(screen.getByText('Canonical alias hit')).toBeInTheDocument();
    expect(screen.getByText('q-missing')).toBeInTheDocument();
    expect(screen.getByText('Missing: 1')).toBeInTheDocument();
  });

  test('renders nothing when data is undefined', () => {
    const { container } = render(<RetrievalMetrics data={undefined} />);
    expect(container.innerHTML).toBe('');
  });

  test('renders nothing when data is null', () => {
    const { container } = render(<RetrievalMetrics data={null as unknown as undefined} />);
    expect(container.innerHTML).toBe('');
  });
});
