import type {
  ApiMetricsResponse,
  ApiResponseItem,
  ApiEvaluationRun,
} from './types';
import type {
  MetricsData,
  ResponseData,
  EvaluationRun,
  RetrievalMetricsData,
  RetrievedContextItem,
  SourceMissSummary,
  DocumentPerformance,
  SourceMatchDiagnostics,
} from '../types/evaluation';

function sumBinsInRange(counts: number[], startIdx: number, endIdx: number): number {
  let sum = 0;
  for (let i = startIdx; i <= endIdx && i < counts.length; i++) {
    sum += counts[i];
  }
  return sum;
}

function metricMean(
  raw: ApiMetricsResponse['retrieval_metrics'] | undefined,
  key: keyof ApiMetricsResponse['retrieval_metrics'],
): number | undefined {
  return raw?.[key]?.mean;
}

function transformRetrievalMetrics(raw: ApiMetricsResponse['retrieval_metrics']): RetrievalMetricsData {
  return {
    ap_at_1: metricMean(raw, 'ap_at_1'),
    ap_at_3: metricMean(raw, 'ap_at_3'),
    ap_at_4: metricMean(raw, 'ap_at_4'),
    ap_at_8: metricMean(raw, 'ap_at_8'),
    mrr: metricMean(raw, 'mrr'),
    precision_at_1: metricMean(raw, 'precision_at_1'),
    precision_at_3: metricMean(raw, 'precision_at_3'),
    precision_at_4: metricMean(raw, 'precision_at_4'),
    precision_at_8: metricMean(raw, 'precision_at_8'),
    retrieval_precision_k: metricMean(raw, 'retrieval_precision_k'),
    recall_at_1: metricMean(raw, 'recall_at_1'),
    recall_at_3: metricMean(raw, 'recall_at_3'),
    recall_at_4: metricMean(raw, 'recall_at_4'),
    recall_at_8: metricMean(raw, 'recall_at_8'),
    ndcg_at_1: metricMean(raw, 'ndcg_at_1'),
    ndcg_at_3: metricMean(raw, 'ndcg_at_3'),
    ndcg_at_4: metricMean(raw, 'ndcg_at_4'),
    ndcg_at_8: metricMean(raw, 'ndcg_at_8'),
    source_precision_at_1: metricMean(raw, 'source_precision_at_1'),
    source_precision_at_3: metricMean(raw, 'source_precision_at_3'),
    source_precision_at_4: metricMean(raw, 'source_precision_at_4'),
    source_precision_at_8: metricMean(raw, 'source_precision_at_8'),
    source_url_recall_at_1: metricMean(raw, 'source_url_recall_at_1'),
    source_url_recall_at_3: metricMean(raw, 'source_url_recall_at_3'),
    canonical_source_recall_at_1: metricMean(raw, 'canonical_source_recall_at_1'),
    canonical_source_recall_at_3: metricMean(raw, 'canonical_source_recall_at_3'),
    exact_source_url_recall_at_1: metricMean(raw, 'exact_source_url_recall_at_1'),
    exact_source_url_recall_at_3: metricMean(raw, 'exact_source_url_recall_at_3'),
    exact_source_precision_at_1: metricMean(raw, 'exact_source_precision_at_1'),
    exact_source_precision_at_3: metricMean(raw, 'exact_source_precision_at_3'),
    exact_source_ap_at_1: metricMean(raw, 'exact_source_ap_at_1'),
    exact_source_ap_at_3: metricMean(raw, 'exact_source_ap_at_3'),
    exact_source_ndcg_at_1: metricMean(raw, 'exact_source_ndcg_at_1'),
    exact_source_ndcg_at_3: metricMean(raw, 'exact_source_ndcg_at_3'),
    source_url_recall_at_4: metricMean(raw, 'source_url_recall_at_4'),
    source_url_recall_at_8: metricMean(raw, 'source_url_recall_at_8'),
    multi_source_coverage_at_1: metricMean(raw, 'multi_source_coverage_at_1'),
    multi_source_coverage_at_3: metricMean(raw, 'multi_source_coverage_at_3'),
    multi_source_coverage_at_4: metricMean(raw, 'multi_source_coverage_at_4'),
    multi_source_coverage_at_8: metricMean(raw, 'multi_source_coverage_at_8'),
    unique_source_count_at_1: metricMean(raw, 'unique_source_count_at_1'),
    unique_source_count_at_3: metricMean(raw, 'unique_source_count_at_3'),
    unique_source_count_at_4: metricMean(raw, 'unique_source_count_at_4'),
    unique_source_count_at_8: metricMean(raw, 'unique_source_count_at_8'),
    required_term_coverage_at_1: metricMean(raw, 'required_term_coverage_at_1'),
    required_term_coverage_at_3: metricMean(raw, 'required_term_coverage_at_3'),
    required_term_coverage_at_4: metricMean(raw, 'required_term_coverage_at_4'),
    required_term_coverage_at_8: metricMean(raw, 'required_term_coverage_at_8'),
    expected_source_count: metricMean(raw, 'expected_source_count'),
  };
}

function transformSourceMissSummary(raw: ApiMetricsResponse['source_miss_summary']): SourceMissSummary | undefined {
  if (!raw) return undefined;
  return {
    rows_with_expected_sources: raw.rows_with_expected_sources ?? 0,
    full_source_hits: raw.full_source_hits ?? 0,
    partial_source_hits: raw.partial_source_hits ?? 0,
    no_source_hits: raw.no_source_hits ?? 0,
    strict_source_misses: raw.strict_source_misses ?? 0,
    strict_source_miss_rate: raw.strict_source_miss_rate ?? 0,
    sample_limit: raw.sample_limit ?? 0,
    expected_source_misses: Array.isArray(raw.expected_source_misses) ? raw.expected_source_misses : [],
    examples: Array.isArray(raw.examples) ? raw.examples : [],
  };
}

function transformSourceMatchDiagnostics(
  raw: ApiMetricsResponse['source_match_diagnostics'],
): SourceMatchDiagnostics | undefined {
  if (!raw) return undefined;
  return {
    top_k: raw.top_k ?? 3,
    rows_with_expected_sources: raw.rows_with_expected_sources ?? 0,
    corpus_presence_available: Boolean(raw.corpus_presence_available),
    exact_hits: raw.exact_hits ?? 0,
    exact_hit_rate: raw.exact_hit_rate ?? 0,
    canonical_hits: raw.canonical_hits ?? 0,
    canonical_hit_rate: raw.canonical_hit_rate ?? 0,
    canonical_alias_hits: raw.canonical_alias_hits ?? 0,
    canonical_alias_rate: raw.canonical_alias_rate ?? 0,
    parent_child_near_misses: raw.parent_child_near_misses ?? 0,
    parent_child_near_miss_rate: raw.parent_child_near_miss_rate ?? 0,
    expected_source_missing: raw.expected_source_missing ?? 0,
    expected_source_missing_rate: raw.expected_source_missing_rate ?? 0,
    wrong_source: raw.wrong_source ?? 0,
    wrong_source_rate: raw.wrong_source_rate ?? 0,
    no_retrieval: raw.no_retrieval ?? 0,
    no_retrieval_rate: raw.no_retrieval_rate ?? 0,
    category_counts: raw.category_counts ?? {},
    missing_expected_sources: Array.isArray(raw.missing_expected_sources) ? raw.missing_expected_sources : [],
    examples_by_category: raw.examples_by_category ?? {},
  };
}

function finiteNumber(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

function transformDocumentPerformance(
  raw: ApiMetricsResponse['document_level_metrics'],
): DocumentPerformance[] | undefined {
  if (!raw?.documents) return undefined;
  return Object.entries(raw.documents)
    .map(([document_source, metrics]) => {
      const retrievalMetrics = metrics.retrieval_metrics ?? {};
      return {
        document_source,
        groundedness: finiteNumber(metrics.avg_groundedness_score),
        answer_quality: finiteNumber(metrics.avg_answer_quality_score),
        source_recall: finiteNumber(metrics.avg_source_document_recall),
        composite: finiteNumber(metrics.avg_composite_score),
        count: typeof metrics.question_count === 'number' ? metrics.question_count : 0,
        ...(Object.keys(retrievalMetrics).length ? { retrieval_metrics: retrievalMetrics } : {}),
      };
    })
    .sort((a, b) => a.document_source.localeCompare(b.document_source));
}

function stringFromMetadata(metadata: Record<string, unknown> | undefined, keys: string[]): string | null {
  if (!metadata) return null;
  for (const key of keys) {
    const value = metadata[key];
    if (typeof value === 'string' && value.trim()) return value;
  }
  return null;
}

function transformRetrievedContext(raw: ApiResponseItem['search_results']): RetrievedContextItem[] {
  if (!Array.isArray(raw)) return [];
  return raw.map((item, index) => {
    const metadata = {
      ...(item.metadata ?? {}),
      source_url: item.source_url ?? item.url ?? item.metadata?.source_url,
      title: item.title ?? item.metadata?.title,
    };
    return {
      rank: typeof item.rank === 'number' ? item.rank : index + 1,
      score: typeof item.score === 'number' ? item.score : null,
      source_url: stringFromMetadata(metadata, [
        'source_url',
        'url',
        'source',
        'uri',
        'href',
        'canonical_url',
        'page_url',
        'document_url',
      ]),
      title: stringFromMetadata(metadata, ['title', 'document_title', 'name']),
      content: typeof item.content === 'string' ? item.content : '',
    };
  });
}

export function transformMetrics(raw: ApiMetricsResponse): MetricsData {
  const counts = raw.score_distribution?.counts ?? [];
  return {
    overall_performance: {
      total_questions: raw.summary.total_questions,
      successful_evaluations: raw.summary.successfully_evaluated,
      average_composite_score: raw.summary.average_composite_score ?? 0,
      average_composite_score_fully_scored: raw.summary.average_composite_score_fully_scored,
      fully_scored_count: raw.summary.fully_scored_count,
      average_score_completeness_percent: raw.summary.average_score_completeness_percent,
      pass_rates: {
        acceptable_0_7: raw.summary.pass_rate_threshold_0_7,
        good_0_8: raw.summary.pass_rate_threshold_0_8,
      },
    },
    component_metrics: {
      groundedness_score: raw.component_scores?.groundedness_score?.mean ?? 0,
      answer_quality_score: raw.component_scores?.answer_quality_score?.mean ?? 0,
      groundedness_normalized: raw.component_scores?.groundedness_normalized?.mean ?? 0,
      answer_quality_normalized: raw.component_scores?.answer_quality_normalized?.mean ?? 0,
      semantic_similarity: raw.component_scores?.semantic_similarity?.mean ?? 0,
      retrieval_map_3: raw.retrieval_metrics?.ap_at_3?.mean,
      retrieval_map_8: raw.retrieval_metrics?.ap_at_3?.mean ?? raw.retrieval_metrics?.ap_at_8?.mean ?? 0,
      source_document_recall: raw.component_scores?.source_document_recall?.mean,
    },
    score_distribution: {
      failing: sumBinsInRange(counts, 0, 4),
      poor: sumBinsInRange(counts, 5, 6),
      acceptable: sumBinsInRange(counts, 7, 7),
      good: sumBinsInRange(counts, 8, 8),
      excellent: sumBinsInRange(counts, 9, 9),
    },
    ...(raw.retrieval_metrics ? {
      retrieval_metrics: transformRetrievalMetrics(raw.retrieval_metrics),
    } : {}),
    ...(raw.source_miss_summary ? {
      source_miss_summary: transformSourceMissSummary(raw.source_miss_summary),
    } : {}),
    ...(raw.source_match_diagnostics ? {
      source_match_diagnostics: transformSourceMatchDiagnostics(raw.source_match_diagnostics),
    } : {}),
    ...(raw.document_level_metrics?.documents ? {
      document_performance: transformDocumentPerformance(raw.document_level_metrics),
    } : {}),
    run_metadata: {
      llm_judge_model_name: raw.llm_judge_model_name ?? null,
      llm_judge_model_version: raw.llm_judge_model_version ?? null,
      prompt_hash: raw.prompt_hash ?? null,
      config_snapshot: raw.config_snapshot ?? null,
    },
  };
}

export function transformResponse(raw: ApiResponseItem): ResponseData {
  const docType = (raw.document_type ?? raw.doc_type ?? null) || null;
  return {
    question_id: raw.question_id,
    document_source: raw.document_id,
    category: raw.category ?? raw.document_type ?? raw.doc_type ?? 'uncategorized',
    data_source: raw.data_source ?? 'CHAIAgent RAG',
    doc_type: docType,
    question: raw.original_question,
    ground_truth_answer: raw.ground_truth_answer,
    rag_answer: raw.rag_answer,
    expected_sources: Array.isArray(raw.expected_sources) ? raw.expected_sources : [],
    retrieved_context: transformRetrievedContext(raw.search_results),
    ai_judge_reasoning: raw.ai_judge_reasoning ?? '',
    rag_judge_reasoning: raw.rag_judge_reasoning ?? null,
    scores: {
      groundedness_score: raw.evaluation_scores?.groundedness_score ?? null,
      answer_quality_score: raw.evaluation_scores?.answer_quality_score ?? null,
      groundedness_normalized: raw.evaluation_scores?.groundedness_normalized ?? null,
      answer_quality_normalized: raw.evaluation_scores?.answer_quality_normalized ?? null,
      composite_score: raw.evaluation_scores?.composite_score ?? 0,
      semantic_similarity: raw.evaluation_scores?.semantic_similarity ?? 0,
      llm_judge_accuracy: raw.evaluation_scores?.llm_judge_accuracy ?? 0,
      llm_judge_completeness: raw.evaluation_scores?.llm_judge_completeness ?? 0,
      llm_judge_relevance: raw.evaluation_scores?.llm_judge_relevance ?? 0,
      llm_judge_clarity: raw.evaluation_scores?.llm_judge_clarity ?? 0,
      source_document_recall: raw.evaluation_scores?.source_document_recall ?? null,
      retrieval_metrics: raw.evaluation_scores?.retrieval_metrics ?? {},
      score_completeness_percent: raw.evaluation_scores?.score_completeness_percent ?? null,
    },
  };
}

export function transformResponses(items: ApiResponseItem[]): ResponseData[] {
  return items.map(transformResponse);
}

export function transformEvaluationRuns(runs: ApiEvaluationRun[]): EvaluationRun[] {
  return runs.map((run) => ({
    id: run.run_id,
    label: run.run_id.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase()),
    doc_type: run.doc_type ?? '',
    evaluation_mode: run.evaluation_mode ?? '',
    created_at: run.created_at ?? '',
  }));
}
