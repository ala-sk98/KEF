import { renderHook, waitFor } from '@testing-library/react';
import { useRunData } from '../useRunData';

const defaultFilters = { scoreRange: 'all', documentSource: 'all', category: 'all' };

describe('useRunData', () => {
  test('fetches metrics and responses when runId is provided', async () => {
    const { result } = renderHook(() => useRunData('rag_qa_evaluations', defaultFilters));
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.metrics).not.toBeNull();
    expect(result.current.metrics?.overall_performance.total_questions).toBe(9);
    expect(result.current.responses.length).toBeGreaterThan(0);
  });

  test('responses have UI-shaped fields after transformation', async () => {
    const { result } = renderHook(() => useRunData('rag_qa_evaluations', defaultFilters));
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    const r = result.current.responses[0];
    expect(r).toHaveProperty('question');
    expect(r).toHaveProperty('document_source');
    expect(r).toHaveProperty('category');
    expect(r).toHaveProperty('ai_judge_reasoning');
    expect(r.scores).toHaveProperty('composite_score');
  });

  test('returns pagination metadata', async () => {
    const { result } = renderHook(() => useRunData('rag_qa_evaluations', defaultFilters));
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.pagination.total).toBe(2);
    expect(result.current.pagination.limit).toBe(100);
    expect(result.current.pagination.offset).toBe(0);
  });

  test('returns unique filter values from API', async () => {
    const { result } = renderHook(() => useRunData('rag_qa_evaluations', defaultFilters));
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.uniqueDocumentSources.length).toBeGreaterThan(0);
    expect(result.current.uniqueCategories.length).toBeGreaterThan(0);
  });

  test('returns null metrics and empty responses when runId is empty', () => {
    const { result } = renderHook(() => useRunData('', defaultFilters));
    expect(result.current.metrics).toBeNull();
    expect(result.current.responses).toEqual([]);
    expect(result.current.isLoading).toBe(false);
  });
});
