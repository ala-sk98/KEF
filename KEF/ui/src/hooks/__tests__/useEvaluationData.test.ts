import { renderHook, waitFor } from '@testing-library/react';
import { useEvaluationData } from '../useEvaluationData';

describe('useEvaluationData', () => {
  test('fetches runs from API', async () => {
    const { result } = renderHook(() => useEvaluationData());
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.runs.length).toBeGreaterThan(0);
    expect(result.current.runs[0]).toHaveProperty('id');
  });

  test('fetches data for selectedRun', async () => {
    const { result } = renderHook(() => useEvaluationData());
    await waitFor(() => expect(result.current.metrics).not.toBeNull());
    expect(result.current.metrics?.overall_performance.total_questions).toBe(9);
  });

  test('responses are loaded from API', async () => {
    const { result } = renderHook(() => useEvaluationData());
    await waitFor(() => expect(result.current.responses.length).toBeGreaterThan(0));
    expect(result.current.responses.length).toBe(2); // fixture has 2 responses
  });

  test('exposes pagination state', async () => {
    const { result } = renderHook(() => useEvaluationData());
    await waitFor(() => expect(result.current.responses.length).toBeGreaterThan(0));
    expect(result.current.pagination).toHaveProperty('total');
    expect(result.current.pagination).toHaveProperty('limit');
    expect(result.current.pagination).toHaveProperty('offset');
  });

  test('exposes unique filter values from API', async () => {
    const { result } = renderHook(() => useEvaluationData());
    await waitFor(() => expect(result.current.responses.length).toBeGreaterThan(0));
    expect(result.current.uniqueDocumentSources).toBeInstanceOf(Array);
    expect(result.current.uniqueCategories).toBeInstanceOf(Array);
  });
});
