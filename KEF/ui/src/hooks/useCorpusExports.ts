import { useState, useEffect, useCallback } from 'react';
import { fetchCorpusExports, fetchCorpusExportFiles, fetchCorpusExportTypes } from '../api/client';
import type { ApiCorpusExportInfo } from '../api/types';

export function useCorpusExportTypes() {
  const [types, setTypes] = useState<string[]>([]);
  const [error, setError] = useState<Error | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setIsLoading(true);
    setError(null);
    fetchCorpusExportTypes()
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
  }, []);

  return { types, error, isLoading };
}

export function useCorpusExports(docType: string) {
  const [exportItems, setExportItems] = useState<ApiCorpusExportInfo[]>([]);
  const [error, setError] = useState<Error | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    if (!docType) {
      setExportItems([]);
      setIsLoading(false);
      return;
    }

    let cancelled = false;
    setIsLoading(true);
    setError(null);
    fetchCorpusExports(docType)
      .then((data) => {
        if (!cancelled) setExportItems(data.exports);
      })
      .catch((e) => {
        if (!cancelled) {
          setError(e);
          setExportItems([]);
        }
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [docType]);

  return { exports: exportItems, error, isLoading };
}

export function useCorpusExportFiles(docType: string, exportId: string) {
  const [files, setFiles] = useState<string[]>([]);
  const [error, setError] = useState<Error | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);

  const refetch = useCallback(() => setRefreshKey((k) => k + 1), []);

  useEffect(() => {
    if (!docType || !exportId) {
      setFiles([]);
      setIsLoading(false);
      return;
    }

    let cancelled = false;
    setIsLoading(true);
    setError(null);
    fetchCorpusExportFiles(docType, exportId)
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
  }, [docType, exportId, refreshKey]);

  return { files, error, isLoading, refetch };
}
