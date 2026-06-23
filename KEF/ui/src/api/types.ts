export interface ApiHealthResponse {
  status: string;
  version: string;
  uptime_seconds: number;
}

export interface ApiEvaluationRun {
  run_id: string;
  metrics_path: string;
  doc_type?: string;
  evaluation_mode?: string;
  created_at?: string;
}

export interface ApiEvaluationListResponse {
  runs: ApiEvaluationRun[];
}

export interface ApiStatsSummary {
  mean: number;
  median: number;
  std: number;
  min: number;
  max: number;
  count: number;
}

export interface ApiMetricsResponse {
  summary: {
    total_questions: number;
    successfully_evaluated: number;
    failed_evaluations: number;
    partial_failures: number;
    complete_failures: number;
    average_composite_score: number;
    average_composite_score_fully_scored?: number;
    fully_scored_count?: number;
    average_score_completeness_percent?: number;
    median_composite_score: number;
    std_composite_score: number;
    min_composite_score: number;
    max_composite_score: number;
    pass_rate_threshold_0_7: number;
    pass_rate_threshold_0_8: number;
    pass_rate_threshold_0_9: number;
  };
  component_scores: {
    groundedness_score?: ApiStatsSummary;
    answer_quality_score?: ApiStatsSummary;
    groundedness_normalized?: ApiStatsSummary;
    answer_quality_normalized?: ApiStatsSummary;
    semantic_similarity: ApiStatsSummary;
    llm_judge_accuracy: ApiStatsSummary;
    llm_judge_completeness: ApiStatsSummary;
    llm_judge_relevance: ApiStatsSummary;
    llm_judge_clarity: ApiStatsSummary;
    composite_score: ApiStatsSummary;
    source_document_recall: ApiStatsSummary;
  };
  retrieval_metrics: {
    ap_at_1?: ApiStatsSummary;
    ap_at_3?: ApiStatsSummary;
    ap_at_4?: ApiStatsSummary;
    ap_at_8?: ApiStatsSummary;
    mrr?: ApiStatsSummary;
    precision_at_1?: ApiStatsSummary;
    precision_at_3?: ApiStatsSummary;
    precision_at_4?: ApiStatsSummary;
    precision_at_8?: ApiStatsSummary;
    retrieval_precision_k?: ApiStatsSummary;
    recall_at_1?: ApiStatsSummary;
    recall_at_3?: ApiStatsSummary;
    recall_at_4?: ApiStatsSummary;
    recall_at_8?: ApiStatsSummary;
    ndcg_at_1?: ApiStatsSummary;
    ndcg_at_3?: ApiStatsSummary;
    ndcg_at_4?: ApiStatsSummary;
    ndcg_at_8?: ApiStatsSummary;
    source_precision_at_1?: ApiStatsSummary;
    source_precision_at_3?: ApiStatsSummary;
    source_precision_at_4?: ApiStatsSummary;
    source_precision_at_8?: ApiStatsSummary;
    source_url_recall_at_1?: ApiStatsSummary;
    source_url_recall_at_3?: ApiStatsSummary;
    canonical_source_recall_at_1?: ApiStatsSummary;
    canonical_source_recall_at_3?: ApiStatsSummary;
    exact_source_url_recall_at_1?: ApiStatsSummary;
    exact_source_url_recall_at_3?: ApiStatsSummary;
    exact_source_precision_at_1?: ApiStatsSummary;
    exact_source_precision_at_3?: ApiStatsSummary;
    exact_source_ap_at_1?: ApiStatsSummary;
    exact_source_ap_at_3?: ApiStatsSummary;
    exact_source_ndcg_at_1?: ApiStatsSummary;
    exact_source_ndcg_at_3?: ApiStatsSummary;
    source_url_recall_at_4?: ApiStatsSummary;
    source_url_recall_at_8?: ApiStatsSummary;
    multi_source_coverage_at_1?: ApiStatsSummary;
    multi_source_coverage_at_3?: ApiStatsSummary;
    multi_source_coverage_at_4?: ApiStatsSummary;
    multi_source_coverage_at_8?: ApiStatsSummary;
    unique_source_count_at_1?: ApiStatsSummary;
    unique_source_count_at_3?: ApiStatsSummary;
    unique_source_count_at_4?: ApiStatsSummary;
    unique_source_count_at_8?: ApiStatsSummary;
    required_term_coverage_at_1?: ApiStatsSummary;
    required_term_coverage_at_3?: ApiStatsSummary;
    required_term_coverage_at_4?: ApiStatsSummary;
    required_term_coverage_at_8?: ApiStatsSummary;
    expected_source_count?: ApiStatsSummary;
  };
  source_miss_summary?: ApiSourceMissSummary;
  source_match_diagnostics?: ApiSourceMatchDiagnostics;
  score_distribution: {
    bins: string[];
    counts: number[];
    percentages: number[];
  };
  error_analysis: Record<string, unknown>;
  document_level_metrics: ApiDocumentLevelMetrics;
  timing_metrics: Record<string, unknown>;
  generated_at: string;
  // Reproducibility metadata captured by the orchestrator at run-start.
  // Available on runs produced after the tier-1 reproducibility change;
  // older runs omit it entirely.
  llm_judge_model_name?: string | null;
  llm_judge_model_version?: string | null;
  prompt_hash?: string | null;
  config_snapshot?: Record<string, unknown> | null;
}

export interface ApiRetrievedSourceSummary {
  rank: number;
  source_url: string;
  title?: string | null;
}

export interface ApiSourceMissExample {
  question_id: string;
  document_id: string;
  question: string;
  expected_sources: string[];
  retrieved_sources: ApiRetrievedSourceSummary[];
  source_document_recall: number;
}

export interface ApiSourceMissPattern {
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

export interface ApiSourceMissSummary {
  rows_with_expected_sources: number;
  full_source_hits: number;
  partial_source_hits: number;
  no_source_hits: number;
  strict_source_misses: number;
  strict_source_miss_rate: number;
  sample_limit: number;
  expected_source_misses?: ApiSourceMissPattern[];
  examples: ApiSourceMissExample[];
}

export interface ApiSourceMatchDiagnosticExample {
  question_id: string;
  document_id: string;
  question: string;
  expected_sources: string[];
  retrieved_sources: ApiRetrievedSourceSummary[];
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

export interface ApiSourceMatchDiagnostics {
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
  examples_by_category: Record<string, ApiSourceMatchDiagnosticExample[]>;
}

export interface ApiDocumentLevelMetric {
  question_count: number;
  scored_count?: number;
  source_recall_count?: number;
  avg_groundedness_score?: number | null;
  avg_answer_quality_score?: number | null;
  avg_source_document_recall?: number | null;
  avg_composite_score?: number | null;
  std_composite_score?: number | null;
  retrieval_metrics?: Record<string, number | null>;
}

export interface ApiDocumentLevelMetrics {
  total_documents?: number;
  documents?: Record<string, ApiDocumentLevelMetric>;
  top_performing_documents?: Record<string, ApiDocumentLevelMetric>;
  bottom_performing_documents?: Record<string, ApiDocumentLevelMetric>;
}

export interface ApiResponseItem {
  question_id: string;
  document_id: string;
  original_question: string;
  ground_truth_answer: string;
  rag_answer: string;
  expected_sources?: string[];
  search_results?: ApiEvaluationSearchResult[];
  category?: string;
  doc_type?: string;
  document_type?: string;
  data_source?: string;
  ai_judge_reasoning?: string;
  rag_judge_reasoning?: string | null;
  evaluation_scores: {
    groundedness_score?: number | null;
    answer_quality_score?: number | null;
    groundedness_normalized?: number | null;
    answer_quality_normalized?: number | null;
    composite_score: number;
    semantic_similarity: number;
    llm_judge_accuracy: number;
    llm_judge_completeness: number;
    llm_judge_relevance: number;
    llm_judge_clarity: number;
    retrieval_metrics: Record<string, number>;
    source_document_recall: number;
    score_completeness_percent?: number | null;
  };
  step_results: Record<string, unknown>;
  timestamp: string;
  status: string;
  overall_error_message: string | null;
}

export interface ApiEvaluationSearchResult {
  content?: string;
  score?: number | null;
  rank?: number | null;
  source_url?: string | null;
  url?: string | null;
  title?: string | null;
  metadata?: Record<string, unknown>;
}

export interface ApiResponsesResponse {
  responses: ApiResponseItem[];
  total: number;
  limit: number;
  offset: number;
  unique_document_sources: string[];
  unique_categories: string[];
}

export interface ApiDocumentTypesResponse {
  types: string[];
}

export interface ApiDocumentListResponse {
  files: string[];
}

export interface ApiCorpusExportInfo {
  doc_type: string;
  export_id: string;
  path: string;
  file_count: number;
}

export interface ApiCorpusExportsResponse {
  exports: ApiCorpusExportInfo[];
}

export interface ApiConfigResponse {
  models: Record<string, string | number>;
  batch: Record<string, string | number>;
  concurrency: Record<string, string | number>;
  corpus?: {
    RAG_CORPUS_DATABASE_URL_CONFIGURED: boolean;
    RAG_CORPUS_TABLE: string;
  };
}

export type ApiConcurrencyResponse = Record<string, number>;

export interface ApiDocTypesConfigResponse {
  doc_types: string[];
  groups: {
    documents: { label: string; types: string[] };
  };
}

export interface ApiJobResponse {
  job_id: string;
  job_type: string;
  status: string;
  params: Record<string, unknown>;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  progress: number | null;
  progress_message: string | null;
  result: Record<string, unknown> | null;
  error: string | null;
  pipeline_run_id: string | null;
  pipeline_step: string | null;
}

export interface ApiJobListResponse {
  jobs: ApiJobResponse[];
  total: number;
  limit: number;
  offset: number;
}

export interface ApiRagQueryRequest {
  query: string;
  top_k: number;
  retrieval_mode: 'chunk' | 'full_document' | 'summary';
  include_answer: boolean;
}

export interface ApiRagRetrievedChunk {
  rank: number;
  title: string | null;
  source_url: string | null;
  embedding_id: string | null;
  text: string;
  total_score: number | null;
  embedding_score: number | null;
  keyword_score: number | null;
  matched_expected_source?: boolean | null;
}

export interface ApiRagQueryResponse {
  query: string;
  answer: string | null;
  context: string | null;
  retrieved_chunks: ApiRagRetrievedChunk[];
  raw_response?: unknown;
}

export interface ApiQaPair {
  index: number;
  question: string;
  answer: string;
  quality_score?: number;
  clarity?: number;
  accuracy?: number;
  relevance?: number;
  category?: string;
  issues_detected?: string[];
  specific_feedback?: string;
  source_document_id?: string;
  expected_sources?: string[];
  metadata?: Record<string, unknown>;
  cluster_id?: number;
  cluster_topic?: string;
}

export type DatasetSource = 'manual_curated' | 'agent_generated' | 'mixed';

export interface ApiQaFileInfo {
  name: string;
  qa_count: number;
  average_quality: number | null;
  doc_source_category: string;
  artifact_type?: 'qa_file' | 'evaluation_dataset';
  dataset_source?: DatasetSource;
  dataset_id?: string;
  display_name?: string;
  doc_type?: string;
  created_at?: string;
  read_only?: boolean;
  is_deduplicated?: boolean;
  num_clusters?: number;
  deduplication_ratio?: number;
  total_original_questions?: number;
}

export interface ApiClusterStat {
  cluster_id: number;
  cluster_topic: string;
  original_count: number;
  selected_count: number;
}

export interface ApiQaMetadata {
  qa_count: number;
  average_quality: number | null;
  source_document_name: string | null;
  source_doc_type: string | null;
  dataset_source?: DatasetSource;
  dataset_id?: string;
  display_name?: string;
  doc_type?: string;
  created_at?: string;
  read_only?: boolean;
  is_deduplicated?: boolean;
  num_clusters?: number;
  clusters?: ApiClusterStat[];
}

export interface ApiQaFilesResponse {
  files: ApiQaFileInfo[];
}

export interface ApiQaFileContentResponse {
  pairs: ApiQaPair[];
  metadata: ApiQaMetadata;
}

export interface ApiEvaluationDatasetInfo {
  dataset_source: DatasetSource;
  dataset_id: string;
  display_name: string;
  doc_type: string;
  question_count: number;
  created_at: string;
  path: string;
  schema_version: string;
}

export interface ApiEvaluationDatasetRow {
  index: number;
  question_id: string;
  document_id: string;
  question: string;
  answer: string;
  expected_sources: string[];
  question_number: number;
  document_type: string;
  provenance?: {
    dataset_source?: DatasetSource;
    dataset_id?: string;
    source_row_number?: number;
    source_file?: string;
  };
  metadata: Record<string, unknown>;
}

export interface ApiEvaluationDatasetsResponse {
  datasets: ApiEvaluationDatasetInfo[];
}

export interface ApiEvaluationDatasetDetail extends ApiEvaluationDatasetInfo {
  source_file: string;
  skipped_count: number;
  skipped_rows: Array<Record<string, unknown>>;
  rows: ApiEvaluationDatasetRow[];
}
