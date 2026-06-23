export type JobType = 'qa_generation' | 'evaluation';

export type JobStatus = 'pending' | 'running' | 'completed' | 'failed' | 'cancelled';

export const TERMINAL_STATUSES: ReadonlySet<string> = new Set<string>(['completed', 'failed', 'cancelled']);

export interface Job {
  job_id: string;
  job_type: JobType;
  status: JobStatus;
  params: Record<string, unknown>;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  progress: number;
  progress_message: string | null;
  result: Record<string, unknown> | null;
  error: string | null;
  pipeline_run_id: string | null;
  pipeline_step: string | null;
}

export interface JobFilters {
  status?: JobStatus;
  job_type?: JobType;
}

export interface CreateJobRequest {
  job_type: JobType;
  params: Record<string, unknown>;
}
