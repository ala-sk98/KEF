import { transformMetrics, transformResponse } from '../transformers';

describe('transformMetrics', () => {
  test('maps aggregate RAG metrics into dashboard shape', () => {
    const result = transformMetrics({
      summary: {
        total_questions: 3,
        successfully_evaluated: 2,
        average_composite_score: 0.82,
        pass_rate_threshold_0_7: 0.75,
        pass_rate_threshold_0_8: 0.5,
      },
      component_scores: {
        groundedness_score: { mean: 4 },
        answer_quality_score: { mean: 3 },
        groundedness_normalized: { mean: 0.8 },
        answer_quality_normalized: { mean: 0.6 },
        semantic_similarity: { mean: 0.9 },
        llm_judge_accuracy: { mean: 0.8 },
        llm_judge_completeness: { mean: 0.7 },
        llm_judge_relevance: { mean: 0.85 },
        source_document_recall: { mean: 0.75 },
      },
      retrieval_metrics: {
        ap_at_3: { mean: 0.6 },
        source_precision_at_1: { mean: 0.5 },
        source_url_recall_at_3: { mean: 1 },
        exact_source_url_recall_at_3: { mean: 0.75 },
        canonical_source_recall_at_3: { mean: 1 },
      },
      source_miss_summary: {
        rows_with_expected_sources: 3,
        full_source_hits: 2,
        partial_source_hits: 0,
        no_source_hits: 1,
        strict_source_misses: 1,
        strict_source_miss_rate: 0.3333,
        sample_limit: 25,
        expected_source_misses: [
          {
            source_url: 'https://www.aircanada.com/refunds',
            miss_count: 1,
            total_count: 3,
            miss_rate: 0.3333,
            top_retrieved_sources: [
              { source_url: 'https://www.aircanada.com/refund-services', title: 'Refund Services', count: 1 },
            ],
          },
        ],
        examples: [
          {
            question_id: 'q1',
            document_id: 'refunds',
            question: 'Where does a refund go?',
            expected_sources: ['https://www.aircanada.com/refunds'],
            retrieved_sources: [
              { rank: 1, source_url: 'https://www.aircanada.com/refund-services', title: 'Refund Services' },
            ],
            source_document_recall: 0,
          },
        ],
      },
      source_match_diagnostics: {
        top_k: 3,
        rows_with_expected_sources: 3,
        corpus_presence_available: true,
        exact_hits: 2,
        exact_hit_rate: 0.6667,
        canonical_hits: 3,
        canonical_hit_rate: 1,
        canonical_alias_hits: 1,
        canonical_alias_rate: 0.3333,
        parent_child_near_misses: 0,
        parent_child_near_miss_rate: 0,
        expected_source_missing: 0,
        expected_source_missing_rate: 0,
        wrong_source: 0,
        wrong_source_rate: 0,
        no_retrieval: 0,
        no_retrieval_rate: 0,
        category_counts: { exact_hit: 2, canonical_alias_hit: 1 },
        missing_expected_sources: [],
        examples_by_category: {
          canonical_alias_hit: [
            {
              question_id: 'q-alias',
              document_id: 'refunds',
              question: 'Where does a refund go?',
              expected_sources: ['https://www.aircanada.com/cancellation-refund'],
              retrieved_sources: [
                { rank: 1, source_url: 'https://www.aircanada.com/refund-services', title: 'Refund Services' },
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
        },
      },
      document_level_metrics: {
        total_documents: 2,
        documents: {
          refunds: {
            question_count: 2,
            avg_groundedness_score: null,
            avg_answer_quality_score: null,
            avg_source_document_recall: 0.5,
            avg_composite_score: 0.5,
          },
          baggage: {
            question_count: 1,
            avg_groundedness_score: 0.8,
            avg_answer_quality_score: 0.7,
            avg_source_document_recall: 1,
            avg_composite_score: 0.9,
          },
        },
      },
      score_distribution: { counts: [0, 0, 0, 0, 0, 1, 0, 1, 1, 0] },
    } as any);

    expect(result.overall_performance.total_questions).toBe(3);
    expect(result.component_metrics.groundedness_score).toBe(4);
    expect(result.component_metrics.answer_quality_score).toBe(3);
    expect(result.component_metrics.semantic_similarity).toBe(0.9);
    expect(result.component_metrics.retrieval_map_8).toBe(0.6);
    expect(result.component_metrics.retrieval_map_3).toBe(0.6);
    expect(result.component_metrics.source_document_recall).toBe(0.75);
    expect(result.score_distribution.good).toBe(1);
    expect(result.retrieval_metrics?.source_precision_at_1).toBe(0.5);
    expect(result.retrieval_metrics?.source_url_recall_at_3).toBe(1);
    expect(result.retrieval_metrics?.exact_source_url_recall_at_3).toBe(0.75);
    expect(result.retrieval_metrics?.canonical_source_recall_at_3).toBe(1);
    expect(result.source_miss_summary?.strict_source_misses).toBe(1);
    expect(result.source_miss_summary?.expected_source_misses[0].miss_count).toBe(1);
    expect(result.source_miss_summary?.examples[0].retrieved_sources[0].title).toBe('Refund Services');
    expect(result.source_match_diagnostics?.canonical_alias_hits).toBe(1);
    expect(result.source_match_diagnostics?.examples_by_category.canonical_alias_hit[0].question_id).toBe('q-alias');
    expect(result.document_performance).toEqual([
      {
        document_source: 'baggage',
        groundedness: 0.8,
        answer_quality: 0.7,
        source_recall: 1,
        composite: 0.9,
        count: 1,
      },
      {
        document_source: 'refunds',
        groundedness: null,
        answer_quality: null,
        source_recall: 0.5,
        composite: 0.5,
        count: 2,
      },
    ]);
  });
});

describe('transformResponse', () => {
  test('maps API response rows into RAG response data', () => {
    const result = transformResponse({
      question_id: 'q1',
      document_id: 'fare_rules.pdf',
      original_question: 'Can I change my ticket?',
      ground_truth_answer: 'Yes, subject to fare rules.',
      rag_answer: 'Ticket changes depend on the fare rules.',
      expected_sources: ['https://www.aircanada.com/fare-rules'],
      search_results: [
        {
          rank: 1,
          score: 0.92,
          content: 'Fare rule context from the retrieved document.',
          metadata: {
            source_url: 'https://www.aircanada.com/fare-rules',
            title: 'Fare Rules',
          },
        },
      ],
      data_source: undefined,
      evaluation_scores: {
        groundedness_score: 4,
        answer_quality_score: 3,
        groundedness_normalized: 0.8,
        answer_quality_normalized: 0.6,
        composite_score: 0.81,
        semantic_similarity: 0.9,
        llm_judge_accuracy: 0.8,
        llm_judge_completeness: 0.7,
        llm_judge_relevance: 0.85,
        llm_judge_clarity: 0.95,
        retrieval_metrics: {},
        source_document_recall: 1,
      },
      step_results: {},
      timestamp: '2026-01-01T00:00:00Z',
      status: 'success',
      overall_error_message: null,
    } as any);

    expect(result.data_source).toBe('CHAIAgent RAG');
    expect(result.document_source).toBe('fare_rules.pdf');
    expect(result.scores.groundedness_score).toBe(4);
    expect(result.scores.answer_quality_score).toBe(3);
    expect(result.scores.composite_score).toBe(0.81);
    expect(result.expected_sources).toEqual(['https://www.aircanada.com/fare-rules']);
    expect(result.retrieved_context).toEqual([
      {
        rank: 1,
        score: 0.92,
        source_url: 'https://www.aircanada.com/fare-rules',
        title: 'Fare Rules',
        content: 'Fare rule context from the retrieved document.',
      },
    ]);
  });
});
