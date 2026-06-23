import { useState, useEffect, useCallback, useRef } from 'react';
import type { ApiJobResponse } from '../api/types';
import { TERMINAL_STATUSES } from '../types/jobs';
import { fetchJob } from '../api/client';
import { useSSE } from './useSSE';
import { apiPathPrefix } from '../utils/pathPrefix';
const POLL_INTERVAL_MS = 30_000; // Fallback polling (SSE handles real-time updates)

export function useJobDetail(jobId: string) {
  const [job, setJob] = useState<ApiJobResponse | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const isTerminal = job ? TERMINAL_STATUSES.has(job.status) : false;
  const { messageCount } = useSSE(`${apiPathPrefix}/api/v1/jobs/events`, { enabled: !isTerminal });
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const load = useCallback(async () => {
    try {
      const data = await fetchJob(jobId);
      setJob(data);
      setError(null);
    } catch (e) {
      setError(e as Error);
    } finally {
      setIsLoading(false);
    }
  }, [jobId]);

  // Initial load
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

  // Fallback polling for non-terminal jobs
  useEffect(() => {
    if (!isTerminal) {
      intervalRef.current = setInterval(load, POLL_INTERVAL_MS);
    }
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [isTerminal, load]);

  return { job, error, isLoading };
}
