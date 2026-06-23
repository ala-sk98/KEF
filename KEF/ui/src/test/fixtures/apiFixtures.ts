import type {
  ApiHealthResponse,
  ApiEvaluationListResponse,
  ApiMetricsResponse,
  ApiResponsesResponse,
  ApiResponseItem,
  ApiDocumentListResponse,
  ApiCorpusExportsResponse,
  ApiConfigResponse,
  ApiConcurrencyResponse,
  ApiJobResponse,
  ApiJobListResponse,
  ApiQaFilesResponse,
  ApiQaFileContentResponse,
  ApiEvaluationDatasetsResponse,
  ApiEvaluationDatasetDetail,
} from '../../api/types';

export const healthFixture: ApiHealthResponse = {
  status: 'ok',
  version: '1.0.0',
  uptime_seconds: 123.4,
};

export const evaluationListFixture: ApiEvaluationListResponse = {
  runs: [
    { run_id: 'rag_qa_evaluations', metrics_path: 'evaluations/rag_qa_evaluations/metrics.json' },
    { run_id: 'rag_qa_evaluations_test', metrics_path: 'evaluations/rag_qa_evaluations_test/metrics.json' },
  ],
};

export const metricsFixture: ApiMetricsResponse = {
  summary: {
    total_questions: 9,
    successfully_evaluated: 9,
    failed_evaluations: 0,
    partial_failures: 0,
    complete_failures: 0,
    average_composite_score: 0.6615,
    median_composite_score: 0.7367,
    std_composite_score: 0.2617,
    min_composite_score: 0.3711,
    max_composite_score: 0.9811,
    pass_rate_threshold_0_7: 0.5556,
    pass_rate_threshold_0_8: 0.3333,
    pass_rate_threshold_0_9: 0.3333,
  },
  component_scores: {
    groundedness_score: { mean: 3.2, median: 3, std: 0.8, min: 2, max: 5, count: 9 },
    answer_quality_score: { mean: 2.8, median: 3, std: 0.7, min: 1, max: 4, count: 9 },
    groundedness_normalized: { mean: 0.64, median: 0.6, std: 0.16, min: 0.4, max: 1.0, count: 9 },
    answer_quality_normalized: { mean: 0.56, median: 0.6, std: 0.14, min: 0.2, max: 0.8, count: 9 },
    semantic_similarity: { mean: 0.9038, median: 0.9062, std: 0.0147, min: 0.8845, max: 0.9246, count: 9 },
    llm_judge_accuracy: { mean: 0.4611, median: 0.5, std: 0.4372, min: 0.0, max: 1.0, count: 9 },
    llm_judge_completeness: { mean: 0.4222, median: 0.5, std: 0.4024, min: 0.0, max: 1.0, count: 9 },
    llm_judge_relevance: { mean: 0.5444, median: 0.7, std: 0.4825, min: 0.0, max: 1.0, count: 9 },
    llm_judge_clarity: { mean: 0.3, median: 0.4, std: 0.2784, min: 0.0, max: 0.7, count: 9 },
    composite_score: { mean: 0.6615, median: 0.7367, std: 0.2617, min: 0.3711, max: 0.9811, count: 9 },
    source_document_recall: { mean: 1.0, median: 1.0, std: 0.0, min: 1.0, max: 1.0, count: 9 },
  },
  retrieval_metrics: {
    ap_at_4: { mean: 0.8889, median: 1.0, std: 0.3333, min: 0.0, max: 1.0, count: 9 },
    ap_at_8: { mean: 0.8869, median: 1.0, std: 0.3326, min: 0.0, max: 1.0, count: 9 },
    mrr: { mean: 0.8889, median: 1.0, std: 0.3333, min: 0.0, max: 1.0, count: 9 },
    precision_at_4: { mean: 0.6667, median: 1.0, std: 0.4146, min: 0.0, max: 1.0, count: 9 },
    precision_at_8: { mean: 0.5972, median: 0.875, std: 0.4541, min: 0.0, max: 1.0, count: 9 },
    recall_at_8: { mean: 0.8889, median: 1.0, std: 0.3333, min: 0.0, max: 1.0, count: 9 },
    ndcg_at_4: { mean: 0.9997, median: 1.0, std: 0.0007, min: 0.9978, max: 1.0, count: 9 },
    ndcg_at_8: { mean: 0.9992, median: 0.9996, std: 0.0012, min: 0.9964, max: 1.0, count: 9 },
    source_url_recall_at_8: { mean: 0.7778, median: 1.0, std: 0.441, min: 0.0, max: 1.0, count: 9 },
    multi_source_coverage_at_8: { mean: 0.6667, median: 0.5, std: 0.3536, min: 0.0, max: 1.0, count: 9 },
  },
  score_distribution: {
    bins: ['0.0-0.1', '0.1-0.2', '0.2-0.3', '0.3-0.4', '0.4-0.5', '0.5-0.6', '0.6-0.7', '0.7-0.8', '0.8-0.9', '0.9-1.0'],
    counts: [0, 0, 0, 3, 1, 0, 0, 2, 0, 3],
    percentages: [0, 0, 0, 33.33, 11.11, 0, 0, 22.22, 0, 33.33],
  },
  error_analysis: {
    no_results_found: 0,
    low_quality_results: 4,
    processing_failures: 0,
    total_errors: 0,
    error_rate: 0.0,
  },
  document_level_metrics: {
    total_documents: 3,
  },
  timing_metrics: {
    total_pipeline_time_seconds: 13.51,
    average_batch_time_seconds: 6.75,
  },
  generated_at: '2026-03-10T18:01:42.460665',
};

export const responseItemFixture: ApiResponseItem = {
  question_id: 'AC_BAGGAGE_POLICY_q1',
  document_id: 'AC_BAGGAGE_POLICY',
  original_question: 'What is the standard checked baggage allowance?',
  ground_truth_answer: 'The allowance depends on itinerary, fare brand, and Aeroplan status.',
  rag_answer: '{"semantic_results":[{"knowledge":{"embedding_text":"Checked baggage allowance details..."}}]}',
  evaluation_scores: {
    groundedness_score: 2,
    answer_quality_score: 1,
    groundedness_normalized: 0.4,
    answer_quality_normalized: 0.2,
    composite_score: 0.3717,
    semantic_similarity: 0.887,
    llm_judge_accuracy: 0.0,
    llm_judge_completeness: 0.0,
    llm_judge_relevance: 0.0,
    llm_judge_clarity: 0.0,
    retrieval_metrics: {
      precision_at_4: 1.0,
      recall_at_4: 0.5,
      ap_at_4: 1.0,
      ap_at_8: 1.0,
      mrr: 1.0,
    },
    source_document_recall: 1.0,
  },
  step_results: {
    rag_query: { status: 'success', error_message: null, execution_time_ms: 1497 },
  },
  timestamp: '2026-03-10T18:01:36.083038',
  status: 'success',
  overall_error_message: null,
};

export const responseItemFixture2: ApiResponseItem = {
  question_id: 'AC_FLIGHT_CHANGE_q1',
  document_id: 'AC_FLIGHT_CHANGE',
  original_question: 'How can a customer change an Air Canada flight?',
  ground_truth_answer: 'Customers can change eligible bookings online, through the app, or by contacting Air Canada.',
  rag_answer: '{"semantic_results":[]}',
  evaluation_scores: {
    groundedness_score: 5,
    answer_quality_score: 4,
    groundedness_normalized: 1.0,
    answer_quality_normalized: 0.8,
    composite_score: 0.9811,
    semantic_similarity: 0.9246,
    llm_judge_accuracy: 1.0,
    llm_judge_completeness: 1.0,
    llm_judge_relevance: 1.0,
    llm_judge_clarity: 0.7,
    retrieval_metrics: {
      precision_at_4: 1.0,
      recall_at_4: 1.0,
      ap_at_4: 1.0,
      ap_at_8: 1.0,
      mrr: 1.0,
    },
    source_document_recall: 1.0,
  },
  step_results: {
    rag_query: { status: 'success', error_message: null, execution_time_ms: 1200 },
  },
  timestamp: '2026-03-10T18:01:38.000000',
  status: 'success',
  overall_error_message: null,
};

export const responsesFixture: ApiResponsesResponse = {
  responses: [responseItemFixture, responseItemFixture2],
  total: 2,
  limit: 20,
  offset: 0,
  unique_document_sources: ['AC_BAGGAGE_POLICY', 'AC_FLIGHT_CHANGE'],
  unique_categories: ['uncategorized'],
};

export const airCanadaDocumentsFixture: ApiDocumentListResponse = {
  files: ['documents/air_canada/baggage_policy.pdf', 'documents/air_canada/change_booking.html'],
};

export const corpusExportsFixture: ApiCorpusExportsResponse = {
  exports: [
    {
      doc_type: 'air_canada',
      export_id: 'postgres-qa-job',
      path: 'corpus_exports/air_canada/postgres-qa-job',
      file_count: 2,
    },
  ],
};

export const corpusExportFilesFixture: ApiDocumentListResponse = {
  files: [
    'corpus_exports/air_canada/postgres-qa-job/0001_refunds_25e08b7f.txt',
    'corpus_exports/air_canada/postgres-qa-job/0002_credits_3b290e10.txt',
  ],
};

export const configFixture: ApiConfigResponse = {
  models: {
    DEFAULT_MODEL: 'gpt-5.5',
    FALLBACK_MODEL: 'gpt-5.5',
    DEFAULT_EMBEDDING_MODEL: 'local-tfidf',
    DEFAULT_TEMPERATURE: 0.7,
    LLM_JUDGE_TEMPERATURE: 0.0,
    LLM_JUDGE_MODEL: 'gpt-5.5',
    OPENAI_MODEL: 'gpt-5.5',
    OPENAI_REASONING_EFFORT: 'xhigh',
    OPENAI_MAX_OUTPUT_TOKENS: 4096,
    LLM_JUDGE_MAX_OUTPUT_TOKENS: 16384,
  },
  batch: {
    DEFAULT_BATCH_SIZE: 5,
    EVALUATION_BATCH_SIZE: 3,
    SEMANTIC_EVAL_BATCH_SIZE: 10,
    LLM_JUDGE_BATCH_SIZE: 5,
    DEFAULT_BATCH_DELAY: 1.0,
  },
  concurrency: {
    MAX_CONCURRENT_QA_GENERATION: 1,
    MAX_CONCURRENT_EVALUATION: 1,
    DEFAULT_MAX_CONCURRENCY: 3,
  },
  corpus: {
    RAG_CORPUS_DATABASE_URL_CONFIGURED: true,
    RAG_CORPUS_TABLE: 'embeddings',
  },
};

export const concurrencyFixture: ApiConcurrencyResponse = {
  qa_generation: 1,
  evaluation: 1,
};

export const jobFixturePending: ApiJobResponse = {
  job_id: 'job-001',
  job_type: 'evaluation',
  status: 'pending',
  params: { doc_type: 'air_canada' },
  created_at: '2026-03-10T12:00:00Z',
  started_at: null,
  completed_at: null,
  progress: 0,
  progress_message: null,
  result: null,
  error: null,
  pipeline_run_id: null,
  pipeline_step: null,
};

export const jobFixtureRunning: ApiJobResponse = {
  job_id: 'job-002',
  job_type: 'qa_generation',
  status: 'running',
  params: { documents_path: '/docs', doc_type: 'air_canada', questions_per_doc: 10 },
  created_at: '2026-03-10T12:01:00Z',
  started_at: '2026-03-10T12:01:05Z',
  completed_at: null,
  progress: 0.45,
  progress_message: 'Processing documents...',
  result: null,
  error: null,
  pipeline_run_id: null,
  pipeline_step: null,
};

export const jobFixture: ApiJobResponse = {
  job_id: 'job-abc-123',
  job_type: 'qa_generation',
  status: 'running',
  params: { documents_path: '/data/docs', doc_type: 'air_canada', questions_per_doc: 10 },
  created_at: '2026-03-10T10:00:00Z',
  started_at: '2026-03-10T10:00:05Z',
  completed_at: null,
  progress: 0.45,
  progress_message: 'Processing document 5 of 11',
  result: null,
  error: null,
  pipeline_run_id: null,
  pipeline_step: null,
};

export const jobFixtureCompleted: ApiJobResponse = {
  job_id: 'job-003',
  job_type: 'evaluation',
  status: 'completed',
  params: { qa_data_path: '/data/qa', rag_endpoint: 'http://localhost:9000' },
  created_at: '2026-03-10T11:00:00Z',
  started_at: '2026-03-10T11:00:02Z',
  completed_at: '2026-03-10T11:05:00Z',
  progress: 1.0,
  progress_message: 'Done',
  result: { total_evaluated: 50 },
  error: null,
  pipeline_run_id: null,
  pipeline_step: null,
};

export const jobFixtureFailed: ApiJobResponse = {
  job_id: 'job-004',
  job_type: 'evaluation',
  status: 'failed',
  params: { qa_data_path: '/data/qa', rag_endpoint: 'http://localhost:9000' },
  created_at: '2026-03-10T10:00:00Z',
  started_at: '2026-03-10T10:00:01Z',
  completed_at: '2026-03-10T10:02:00Z',
  progress: 0.30,
  progress_message: 'Error occurred',
  result: null,
  error: 'Connection refused',
  pipeline_run_id: null,
  pipeline_step: null,
};

export const jobListFixture: ApiJobListResponse = {
  jobs: [jobFixturePending, jobFixtureRunning, jobFixtureCompleted, jobFixtureFailed],
  total: 4,
  limit: 20,
  offset: 0,
};

export const completedJobFixture: ApiJobResponse = {
  job_id: 'job-def-456',
  job_type: 'evaluation',
  status: 'completed',
  params: { qa_data_dir: '/data/qa', rag_endpoint: 'http://localhost:9000' },
  created_at: '2026-03-10T09:00:00Z',
  started_at: '2026-03-10T09:00:02Z',
  completed_at: '2026-03-10T09:15:30Z',
  progress: 1.0,
  progress_message: 'Evaluation complete',
  result: { total_evaluated: 50, average_score: 0.82 },
  error: null,
  pipeline_run_id: 'pipe-001',
  pipeline_step: 'evaluate',
};

export const failedJobFixture: ApiJobResponse = {
  job_id: 'job-ghi-789',
  job_type: 'evaluation',
  status: 'failed',
  params: { qa_data_path: '/data/qa', rag_endpoint: 'http://localhost:9000' },
  created_at: '2026-03-10T08:00:00Z',
  started_at: '2026-03-10T08:00:01Z',
  completed_at: '2026-03-10T08:00:10Z',
  progress: 0.12,
  progress_message: 'Evaluating questions...',
  result: null,
  error: 'Connection timeout after 3 retries',
  pipeline_run_id: null,
  pipeline_step: null,
};
export const qaFilesFixture: ApiQaFilesResponse = {
  files: [
    { name: 'air-canada-baggage', qa_count: 3, average_quality: 0.70, doc_source_category: 'air_canada' },
    { name: 'air-canada-booking', qa_count: 5, average_quality: 0.85, doc_source_category: 'air_canada' },
  ],
};

export const evaluationDatasetsFixture: ApiEvaluationDatasetsResponse = {
  datasets: [
    {
      dataset_source: 'manual_curated',
      dataset_id: 'faq_silver_set',
      display_name: 'FAQ Silver Set',
      doc_type: 'air_canada',
      question_count: 2,
      created_at: '2026-05-27T12:00:00Z',
      path: 'evaluation_sets/manual_curated/faq_silver_set.json',
      schema_version: 'evaluation_dataset/v1',
    },
    {
      dataset_source: 'agent_generated',
      dataset_id: 'multi_doc_probe',
      display_name: 'Multi Doc Probe',
      doc_type: 'air_canada',
      question_count: 1,
      created_at: '2026-05-27T12:05:00Z',
      path: 'evaluation_sets/agent_generated/multi_doc_probe.json',
      schema_version: 'evaluation_dataset/v1',
    },
    {
      dataset_source: 'mixed',
      dataset_id: 'combined_baseline',
      display_name: 'Combined Baseline',
      doc_type: 'air_canada',
      question_count: 2,
      created_at: '2026-05-27T12:10:00Z',
      path: 'evaluation_sets/mixed/combined_baseline.json',
      schema_version: 'evaluation_dataset/v1',
    },
  ],
};

export const evaluationDatasetDetailFixture: ApiEvaluationDatasetDetail = {
  ...evaluationDatasetsFixture.datasets[0],
  source_file: 'data/faq-silver-set.csv',
  skipped_count: 0,
  skipped_rows: [],
  rows: [
    {
      index: 0,
      question_id: 'faq_silver_set_r000002_abcdef1234',
      document_id: 'cancellation_refund',
      question: 'If I cancel my Air Canada flight within 24 hours of buying it, where does the refund go?',
      answer: 'Air Canada refunds the ticket to the original payment method.',
      expected_sources: ['https://www.aircanada.com/ca/en/aco/home/fly/customer-support/cancellation-refund.html'],
      question_number: 1,
      document_type: 'air_canada',
      provenance: {
        dataset_source: 'manual_curated',
        dataset_id: 'faq_silver_set',
        source_row_number: 2,
        source_file: 'data/faq-silver-set.csv',
      },
      metadata: {
        scenario_name: 'AC-RAG-0004_booking_factual_https://www.aircanada.com/ca/en/aco/home/fly/customer-support/cancellation-refund.html',
        source_row_number: 2,
      },
    },
    {
      index: 1,
      question_id: 'faq_silver_set_r000003_abcdef5678',
      document_id: 'checked',
      question: 'Where can I find checked baggage allowance details?',
      answer: 'Checked baggage allowance details are available in Air Canada baggage information.',
      expected_sources: ['https://www.aircanada.com/ca/en/aco/home/plan/baggage/checked.html'],
      question_number: 2,
      document_type: 'air_canada',
      provenance: {
        dataset_source: 'manual_curated',
        dataset_id: 'faq_silver_set',
        source_row_number: 3,
        source_file: 'data/faq-silver-set.csv',
      },
      metadata: {
        scenario_name: 'AC-RAG-0005_baggage_factual_https://www.aircanada.com/ca/en/aco/home/plan/baggage/checked.html',
        source_row_number: 3,
      },
    },
  ],
};

export const agentGeneratedEvaluationDatasetDetailFixture: ApiEvaluationDatasetDetail = {
  ...evaluationDatasetsFixture.datasets[1],
  source_file: 'data/evaluation_sets/agent_generated/multi_doc_probe.json',
  skipped_count: 0,
  skipped_rows: [],
  rows: [
    {
      index: 0,
      question_id: 'multi_doc_probe_r000001',
      document_id: 'multi_doc_refund_credit',
      question: 'When do refund destination and travel-credit eligibility both matter?',
      answer: 'Refund destination comes from the refund policy, while credit eligibility depends on fare rules.',
      expected_sources: [
        'https://www.aircanada.com/ca/en/aco/home/fly/customer-support/cancellation-refund.html',
        'https://www.aircanada.com/ca/en/aco/home/book/payment-methods/credit-options.html',
      ],
      question_number: 1,
      document_type: 'air_canada',
      provenance: {
        dataset_source: 'agent_generated',
        dataset_id: 'multi_doc_probe',
        source_file: 'data/evaluation_sets/agent_generated/multi_doc_probe.json',
      },
      metadata: { question_type: 'multi_document', difficulty: 'multi_doc' },
    },
  ],
};

export const mixedEvaluationDatasetDetailFixture: ApiEvaluationDatasetDetail = {
  ...evaluationDatasetsFixture.datasets[2],
  source_file: 'data/evaluation_sets/mixed/combined_baseline.json',
  skipped_count: 0,
  skipped_rows: [],
  rows: [
    {
      index: 0,
      question_id: 'combined_baseline_r000001',
      document_id: 'cancellation_refund',
      question: 'Which payment method receives the refund after cancellation?',
      answer: 'Refunds go to the original payment method.',
      expected_sources: ['https://www.aircanada.com/ca/en/aco/home/fly/customer-support/cancellation-refund.html'],
      question_number: 1,
      document_type: 'air_canada',
      provenance: {
        dataset_source: 'manual_curated',
        dataset_id: 'faq_silver_set',
        source_row_number: 2,
        source_file: 'data/faq-silver-set.csv',
      },
      metadata: { source_row_number: 2 },
    },
    {
      index: 1,
      question_id: 'combined_baseline_r000002',
      document_id: 'multi_doc_refund_credit',
      question: 'When can a disrupted-trip refund involve both original payment and travel-credit policy?',
      answer: 'The answer depends on the fare, disruption reason, and Air Canada policy conditions.',
      expected_sources: [
        'https://www.aircanada.com/ca/en/aco/home/fly/customer-support/cancellation-refund.html',
        'https://www.aircanada.com/ca/en/aco/home/book/payment-methods/credit-options.html',
      ],
      question_number: 2,
      document_type: 'air_canada',
      provenance: {
        dataset_source: 'agent_generated',
        dataset_id: 'multi_doc_probe',
        source_file: 'data/evaluation_sets/agent_generated/multi_doc_probe.json',
      },
      metadata: { difficulty: 'multi_doc' },
    },
  ],
};

export const qaFileContentFixture: ApiQaFileContentResponse = {
  pairs: [
    {
      index: 0,
      question: 'What is the standard checked baggage allowance?',
      answer: 'The allowance depends on itinerary, fare brand, and Aeroplan status.',
      quality_score: 0.92,
      clarity: 0.85,
      accuracy: 0.95,
      relevance: 0.9,
      category: 'good',
    },
    {
      index: 1,
      question: 'How can a customer change an Air Canada flight?',
      answer: 'Eligible bookings can be changed online, in the app, or by contacting Air Canada.',
      quality_score: 0.45,
      clarity: 0.4,
      accuracy: 0.5,
      relevance: 0.42,
      category: 'needs_refinement',
      issues_detected: ['structural_reference'],
    },
    {
      index: 2,
      question: 'Where can a customer find refund eligibility details?',
      answer: 'Refund eligibility is described in the fare rules and Air Canada refund policy.',
      quality_score: 0.72,
      clarity: 0.7,
      accuracy: 0.75,
      relevance: 0.68,
      category: 'good',
    },
  ],
  metadata: {
    qa_count: 3,
    average_quality: 0.70,
    source_document_name: 'air-canada-baggage.pdf',
    source_doc_type: 'air_canada',
  },
};
