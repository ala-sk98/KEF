import { useState, useEffect } from 'react';
import type { EvaluationRun } from '../types/evaluation';
import { fetchEvaluationRuns } from '../api/client';
import { transformEvaluationRuns } from '../api/transformers';

export function useEvaluationRuns() {
  const [runs, setRuns] = useState<EvaluationRun[]>([]);
  const [error, setError] = useState<Error | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    fetchEvaluationRuns()
      .then((data) => {
        if (!cancelled) setRuns(transformEvaluationRuns(data.runs));
      })
      .catch((e) => {
        if (!cancelled) setError(e);
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return { runs, error, isLoading };
}
