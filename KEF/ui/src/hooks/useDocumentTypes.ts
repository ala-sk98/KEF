import { useState, useEffect, useCallback } from 'react';
import { fetchDocumentTypes } from '../api/client';

export function useDocumentTypes() {
  const [types, setTypes] = useState<string[]>([]);
  const [error, setError] = useState<Error | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [refreshKey, setRefreshKey] = useState(0);

  const refetch = useCallback(() => setRefreshKey((k) => k + 1), []);

  useEffect(() => {
    let cancelled = false;
    setIsLoading(true);
    setError(null);
    fetchDocumentTypes()
      .then((data) => {
        if (!cancelled) setTypes(data.types);
      })
      .catch((e) => {
        if (!cancelled) {
          setError(e);
          setTypes([]);
        }
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [refreshKey]);

  return { types, error, isLoading, refetch };
}
