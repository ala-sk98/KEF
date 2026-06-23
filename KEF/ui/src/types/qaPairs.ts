export interface QaPair {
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
  provenance?: {
    dataset_source?: string;
    dataset_id?: string;
    source_row_number?: number;
    source_file?: string;
  };
  metadata?: Record<string, unknown>;
  cluster_id?: number;
  cluster_topic?: string;
}
