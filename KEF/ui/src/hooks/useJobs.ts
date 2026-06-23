import { useState, useEffect, useCallback, useRef } from 'react';
import type { Job, JobFilters, CreateJobRequest } from '../types/jobs';
import { TERMINAL_STATUSES } from '../types/jobs';
import type { ApiJobResponse } from '../api/types';
import { fetchJobs, createJob as apiCreateJob, cancelJob as apiCancelJob, retryJob as apiRetryJob } from '../api/client';
import { useSSE } from './useSSE';
import { apiPathPrefix } from '../utils/pathPrefix';
const POLL_INTERVAL = 30_000; // Fallback polling (SSE handles real-time updates)
const PAGE_SIZE = 20;

function transformJob(raw: ApiJobResponse): Job {
  return {
    ...raw,
    job_type: raw.job_type as Job['job_type'],
    status: raw.status as Job['status'],
    progress: raw.progress ?? 0,
  };
}

export function useJobs() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [total, setTotal] = useState(0);
  const [filters, setFilters] = useState<JobFilters>({});
  const [page, setPage] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const [hasNonTerminal, setHasNonTerminal] = useState(false);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const { messageCount, isConnected: sseConnected } = useSSE(`${apiPathPrefix}/api/v1/jobs/events`, {
    enabled: hasNonTerminal,
  });

  const load = useCallback(async () => {
    try {
      const data = await fetchJobs({
        status: filters.status,
        job_type: filters.job_type,
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
      });
      const transformed = data.jobs.map(transformJob);
      setJobs(transformed);
      setTotal(data.total);
      setHasNonTerminal(transformed.some((j) => !TERMINAL_STATUSES.has(j.status)));
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e : new Error(String(e)));
    } finally {
      setIsLoading(false);
    }
  }, [filters, page]);

  useEffect(() => {
    setIsLoading(true);
    load();
  }, [load]);

  // Refetch when SSE delivers a job status event
  useEffect(() => {
    if (messageCount > 0) {
      load();
    }
  }, [messageCount, load]);

  // Fallback polling in case SSE is unavailable
  useEffect(() => {
    if (hasNonTerminal) {
      intervalRef.current = setInterval(load, POLL_INTERVAL);
    }
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [hasNonTerminal, load]);

  const createJob = useCallback(async (req: CreateJobRequest) => {
    const data = await apiCreateJob(req);
    const newJob = transformJob(data);
    setJobs((prev) => [newJob, ...prev]);
    setTotal((prev) => prev + 1);
    return newJob;
  }, []);

  const cancelJobAction = useCallback(async (jobId: string) => {
    const data = await apiCancelJob(jobId);
    const updated = transformJob(data);
    setJobs((prev) => prev.map((j) => (j.job_id === jobId ? updated : j)));
    return updated;
  }, []);

  const retryJobAction = useCallback(async (jobId: string) => {
    const data = await apiRetryJob(jobId);
    const newJob = transformJob(data);
    setJobs((prev) => [newJob, ...prev]);
    setTotal((prev) => prev + 1);
    return newJob;
  }, []);

  const totalPages = Math.ceil(total / PAGE_SIZE);

  return {
    jobs,
    total,
    filters,
    setFilters,
    page,
    setPage,
    totalPages,
    pageSize: PAGE_SIZE,
    isLoading,
    error,
    createJob,
    cancelJob: cancelJobAction,
    retryJob: retryJobAction,
    isReconnecting: hasNonTerminal && !sseConnected,
  };
}
