import { useState, useEffect, useCallback } from 'react';
import type { MetricsData, ResponseData, FilterState } from '../types/evaluation';
import { fetchRunMetrics, fetchRunResponses } from '../api/client';
import { transformMetrics, transformResponses } from '../api/transformers';

const PAGE_SIZE = 100;

interface PaginationState {
  total: number;
  limit: number;
  offset: number;
}

export function useRunData(runId: string, filters: FilterState) {
  const [refreshKey, setRefreshKey] = useState(0);
  const [metrics, setMetrics] = useState<MetricsData | null>(null);
  const [responses, setResponses] = useState<ResponseData[]>([]);
  const [uniqueDocumentSources, setUniqueDocumentSources] = useState<string[]>([]);
  const [uniqueCategories, setUniqueCategories] = useState<string[]>([]);
  const [pagination, setPagination] = useState<PaginationState>({ total: 0, limit: PAGE_SIZE, offset: 0 });
  const [error, setError] = useState<Error | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  // Build API filter params from FilterState
  const buildFilterParams = (offset: number) => {
    const params: Record<string, string | number> = { limit: PAGE_SIZE, offset };
    if (filters.documentSource !== 'all') params.document_source = filters.documentSource;
    if (filters.category !== 'all') params.category = filters.category;
    if (filters.scoreRange !== 'all') params.score_range = filters.scoreRange;
    return params;
  };

  // Fetch metrics once when runId changes
  useEffect(() => {
    if (!runId) return;
    let cancelled = false;
    setIsLoading(true);
    fetchRunMetrics(runId)
      .then((rawMetrics) => {
        if (cancelled) return;
        setMetrics(transformMetrics(rawMetrics));
      })
      .catch((e) => {
        if (!cancelled) setError(e);
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => { cancelled = true; };
  }, [runId, refreshKey]);

  // Fetch responses when runId, filters, or page offset changes
  useEffect(() => {
    if (!runId) return;
    let cancelled = false;
    setIsLoading(true);
    fetchRunResponses(runId, buildFilterParams(pagination.offset))
      .then((rawResponses) => {
        if (cancelled) return;
        setResponses(transformResponses(rawResponses.responses));
        setPagination((prev) => ({ ...prev, total: rawResponses.total }));
        setUniqueDocumentSources(rawResponses.unique_document_sources ?? []);
        setUniqueCategories(rawResponses.unique_categories ?? []);
      })
      .catch((e) => {
        if (!cancelled) setError(e);
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => { cancelled = true; };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runId, filters, pagination.offset, refreshKey]);

  // Reset to first page when filters change
  useEffect(() => {
    setPagination((prev) => ({ ...prev, offset: 0 }));
  }, [filters]);

  const setOffset = useCallback((offset: number) => {
    setPagination((prev) => ({ ...prev, offset }));
  }, []);

  const refreshData = useCallback(() => {
    setRefreshKey((k) => k + 1);
  }, []);

  return {
    metrics,
    responses,
    uniqueDocumentSources,
    uniqueCategories,
    pagination,
    setOffset,
    refreshData,
    error,
    isLoading,
  };
}
