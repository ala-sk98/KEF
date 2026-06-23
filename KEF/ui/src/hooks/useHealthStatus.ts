import { useState, useEffect } from 'react';
import type { ApiHealthResponse } from '../api/types';
import { checkHealth } from '../api/client';

export function useHealthStatus(pollIntervalMs = 30000) {
  const [data, setData] = useState<ApiHealthResponse | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    const poll = async () => {
      try {
        const health = await checkHealth();
        if (!cancelled) {
          setData(health);
          setError(null);
        }
      } catch (e) {
        if (!cancelled) setError(e as Error);
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    };
    poll();
    const id = setInterval(poll, pollIntervalMs);
    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, [pollIntervalMs]);

  return { data, error, isLoading };
}
