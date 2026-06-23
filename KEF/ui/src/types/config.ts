export interface AppConfig {
  models: {
    DEFAULT_MODEL: string | number;
    FALLBACK_MODEL: string | number;
    DEFAULT_EMBEDDING_MODEL: string | number;
    DEFAULT_TEMPERATURE: string | number;
    LLM_JUDGE_TEMPERATURE: string | number;
    LLM_JUDGE_MODEL: string | number;
  };
  batch: {
    DEFAULT_BATCH_SIZE: string | number;
    EVALUATION_BATCH_SIZE: string | number;
    SEMANTIC_EVAL_BATCH_SIZE: string | number;
    LLM_JUDGE_BATCH_SIZE: string | number;
    DEFAULT_BATCH_DELAY: string | number;
  };
  concurrency: {
    MAX_CONCURRENT_QA_GENERATION: string | number;
    MAX_CONCURRENT_EVALUATION: string | number;
    DEFAULT_MAX_CONCURRENCY: string | number;
  };
}

export type ConcurrencyLimits = Record<string, number>;
