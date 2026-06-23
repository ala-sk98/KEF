export interface RunMetadata {
  llm_judge_model_name?: string | null;
  llm_judge_model_version?: string | null;
  prompt_hash?: string | null;
  config_snapshot?: Record<string, unknown> | null;
}

export interface RetrievalMetricsData {
  ap_at_1?: number;
  ap_at_3?: number;
  ap_at_4?: number;
  ap_at_8?: number;
  mrr?: number;
  precision_at_1?: number;
  precision_at_3?: number;
  precision_at_4?: number;
  precision_at_8?: number;
  retrieval_precision_k?: number;
  recall_at_1?: number;
  recall_at_3?: number;
  recall_at_4?: number;
  recall_at_8?: number;
  ndcg_at_1?: number;
  ndcg_at_3?: number;
  ndcg_at_4?: number;
  ndcg_at_8?: number;
  source_precision_at_1?: number;
  source_precision_at_3?: number;
  source_precision_at_4?: number;
  source_precision_at_8?: number;
  source_url_recall_at_1?: number;
  source_url_recall_at_3?: number;
  canonical_source_recall_at_1?: number;
  canonical_source_recall_at_3?: number;
  exact_source_url_recall_at_1?: number;
  exact_source_url_recall_at_3?: number;
  exact_source_precision_at_1?: number;
  exact_source_precision_at_3?: number;
  exact_source_ap_at_1?: number;
  exact_source_ap_at_3?: number;
  exact_source_ndcg_at_1?: number;
  exact_source_ndcg_at_3?: number;
  source_url_recall_at_4?: number;
  source_url_recall_at_8?: number;
  multi_source_coverage_at_1?: number;
  multi_source_coverage_at_3?: number;
  multi_source_coverage_at_4?: number;
  multi_source_coverage_at_8?: number;
  unique_source_count_at_1?: number;
  unique_source_count_at_3?: number;
  unique_source_count_at_4?: number;
  unique_source_count_at_8?: number;
  required_term_coverage_at_1?: number;
  required_term_coverage_at_3?: number;
  required_term_coverage_at_4?: number;
  required_term_coverage_at_8?: number;
  expected_source_count?: number;
  exact_hit_rate?: number;
  canonical_hit_rate?: number;
  canonical_alias_rate?: number;
  parent_child_near_miss_rate?: number;
  expected_source_missing_rate?: number;
  wrong_source_rate?: number;
  no_retrieval_rate?: number;
}

export interface RetrievedSourceSummary {
  rank: number;
  source_url: string;
  title?: string | null;
}

export interface SourceMissExample {
  question_id: string;
  document_id: string;
  question: string;
  expected_sources: string[];
  retrieved_sources: RetrievedSourceSummary[];
  source_document_recall: number;
}

export interface SourceMissPattern {
  source_url: string;
  miss_count: number;
  total_count: number;
  miss_rate: number;
  top_retrieved_sources: Array<{
    source_url: string;
    title?: string | null;
    count: number;
  }>;
}

export interface SourceMissSummary {
  rows_with_expected_sources: number;
  full_source_hits: number;
  partial_source_hits: number;
  no_source_hits: number;
  strict_source_misses: number;
  strict_source_miss_rate: number;
  sample_limit: number;
  expected_source_misses: SourceMissPattern[];
  examples: SourceMissExample[];
}

export interface SourceMatchDiagnosticExample {
  question_id: string;
  document_id: string;
  question: string;
  expected_sources: string[];
  retrieved_sources: RetrievedSourceSummary[];
  category: string;
  category_label: string;
  exact_hit: boolean;
  canonical_alias_hit: boolean;
  canonical_hit: boolean;
  parent_child_near_miss: boolean;
  expected_source_missing: boolean;
  missing_expected_sources: string[];
  wrong_source: boolean;
  no_retrieval: boolean;
}

export interface SourceMatchDiagnostics {
  top_k: number;
  rows_with_expected_sources: number;
  corpus_presence_available: boolean;
  exact_hits: number;
  exact_hit_rate: number;
  canonical_hits: number;
  canonical_hit_rate: number;
  canonical_alias_hits: number;
  canonical_alias_rate: number;
  parent_child_near_misses: number;
  parent_child_near_miss_rate: number;
  expected_source_missing: number;
  expected_source_missing_rate: number;
  wrong_source: number;
  wrong_source_rate: number;
  no_retrieval: number;
  no_retrieval_rate: number;
  category_counts: Record<string, number>;
  missing_expected_sources: Array<{ source_url: string; count: number }>;
  examples_by_category: Record<string, SourceMatchDiagnosticExample[]>;
}

export interface MetricsData {
  overall_performance: {
    total_questions: number;
    successful_evaluations: number;
    average_composite_score: number;
    average_composite_score_fully_scored?: number;
    fully_scored_count?: number;
    average_score_completeness_percent?: number;
    pass_rates: {
      acceptable_0_7: number;
      good_0_8: number;
    };
  };
  component_metrics: {
    groundedness_score: number;
    answer_quality_score: number;
    groundedness_normalized: number;
    answer_quality_normalized: number;
    semantic_similarity: number;
    retrieval_map_8: number;
    retrieval_map_3?: number;
    source_document_recall?: number;
  };
  score_distribution: {
    excellent: number;
    good: number;
    acceptable: number;
    poor: number;
    failing: number;
  };
  retrieval_metrics?: RetrievalMetricsData;
  source_miss_summary?: SourceMissSummary;
  source_match_diagnostics?: SourceMatchDiagnostics;
  document_performance?: DocumentPerformance[];
  run_metadata?: RunMetadata;
}

export interface ResponseData {
  question_id: string;
  document_source: string;
  category: string;
  data_source: string;
  doc_type?: string | null;
  question: string;
  ground_truth_answer: string;
  rag_answer: string;
  expected_sources?: string[];
  retrieved_context?: RetrievedContextItem[];
  ai_judge_reasoning: string;
  rag_judge_reasoning?: string | null;
  scores: {
    groundedness_score: number | null;
    answer_quality_score: number | null;
    groundedness_normalized: number | null;
    answer_quality_normalized: number | null;
    composite_score: number;
    semantic_similarity: number;
    llm_judge_accuracy: number;
    llm_judge_completeness: number;
    llm_judge_relevance: number;
    llm_judge_clarity: number;
    source_document_recall: number | null;
    retrieval_metrics?: Partial<Record<keyof RetrievalMetricsData, number>>;
    score_completeness_percent?: number | null;
  };
}

export interface RetrievedContextItem {
  rank: number | null;
  score: number | null;
  source_url: string | null;
  title: string | null;
  content: string;
}

export interface FilterState {
  scoreRange: string;
  documentSource: string;
  category: string;
}

export interface EvaluationRun {
  id: string;
  label: string;
  doc_type?: string;
  evaluation_mode?: string;
  created_at?: string;
}

export interface DocumentPerformance {
  document_source: string;
  groundedness: number | null;
  answer_quality: number | null;
  source_recall: number | null;
  composite: number | null;
  count: number;
  retrieval_metrics?: Partial<Record<keyof RetrievalMetricsData, number | null>>;
}

export interface RunTrendPoint {
  runId: string;
  label: string;
  composite: number;
  groundedness: number;
  answer_quality: number;
  source_url_recall_at_8?: number;
  multi_source_coverage_at_8?: number;
  source_url_recall_at_3?: number;
  multi_source_coverage_at_3?: number;
}
