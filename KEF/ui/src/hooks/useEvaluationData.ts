import { useState, useEffect } from 'react';
import { ResponseData, FilterState } from '../types/evaluation';
import { useEvaluationRuns } from './useEvaluationRuns';
import { useRunData } from './useRunData';

const DEFAULT_FILTERS: FilterState = {
  scoreRange: 'all',
  documentSource: 'all',
  category: 'all',
};

export const useEvaluationData = () => {
  const { runs, isLoading: runsLoading, error: runsError } = useEvaluationRuns();
  const [selectedRun, setSelectedRun] = useState<string>('');
  const [filters, setFilters] = useState<FilterState>(DEFAULT_FILTERS);
  const [selectedRow, setSelectedRow] = useState<ResponseData | null>(null);

  // Auto-select first run once loaded
  useEffect(() => {
    if (runs.length > 0 && !selectedRun) {
      setSelectedRun(runs[0].id);
    }
  }, [runs, selectedRun]);

  const {
    metrics,
    responses,
    uniqueDocumentSources,
    uniqueCategories,
    pagination,
    setOffset,
    isLoading: dataLoading,
    error: dataError,
  } = useRunData(selectedRun, filters);

  const updateFilter = (key: keyof FilterState, value: string) => {
    setFilters((prev) => ({ ...prev, [key]: value }));
  };

  const clearFilters = () => {
    setFilters(DEFAULT_FILTERS);
  };

  // Keep selectedRow in sync with refreshed responses data
  useEffect(() => {
    if (selectedRow && responses.length > 0) {
      const updated = responses.find((r) => r.question_id === selectedRow.question_id);
      if (updated && updated !== selectedRow) {
        setSelectedRow(updated);
      }
    }
  }, [responses, selectedRow]);

  return {
    runs,
    selectedRun,
    setSelectedRun,
    metrics,
    filters,
    updateFilter,
    clearFilters,
    uniqueDocumentSources,
    uniqueCategories,
    responses,
    pagination,
    setOffset,
    selectedRow,
    setSelectedRow,
    isLoading: runsLoading || dataLoading,
    error: runsError || dataError,
  };
};
