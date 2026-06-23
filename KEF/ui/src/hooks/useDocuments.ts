import { useState, useEffect, useCallback } from 'react';
import { fetchDocuments } from '../api/client';

export function useDocuments(docType: string) {
  const [files, setFiles] = useState<string[]>([]);
  const [error, setError] = useState<Error | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [refreshKey, setRefreshKey] = useState(0);

  const refetch = useCallback(() => setRefreshKey((k) => k + 1), []);

  useEffect(() => {
    if (!docType) {
      setFiles([]);
      setIsLoading(false);
      return;
    }
    let cancelled = false;
    setIsLoading(true);
    setError(null);
    fetchDocuments(docType)
      .then((data) => {
        if (!cancelled) setFiles(data.files);
      })
      .catch((e) => {
        if (!cancelled) {
          setError(e);
          setFiles([]);
        }
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [docType, refreshKey]);

  return { files, error, isLoading, refetch };
}
