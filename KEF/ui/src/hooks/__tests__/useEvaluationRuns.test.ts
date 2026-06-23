import { renderHook, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { server } from '../../test/mocks/server';
import { useEvaluationRuns } from '../useEvaluationRuns';

describe('useEvaluationRuns', () => {
  test('fetches and transforms evaluation runs on mount', async () => {
    const { result } = renderHook(() => useEvaluationRuns());
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.runs.length).toBeGreaterThan(0);
    expect(result.current.runs[0]).toHaveProperty('id');
    expect(result.current.runs[0]).toHaveProperty('label');
  });

  test('returns empty array when API returns no runs', async () => {
    server.use(
      http.get('/api/v1/artifacts/evaluations', () => HttpResponse.json({ runs: [] }))
    );
    const { result } = renderHook(() => useEvaluationRuns());
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.runs).toEqual([]);
  });
});
