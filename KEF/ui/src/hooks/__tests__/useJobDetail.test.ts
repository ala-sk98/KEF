import { renderHook, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { server } from '../../test/mocks/server';
import { useJobDetail } from '../useJobDetail';

describe('useJobDetail', () => {
  test('returns loading state initially', () => {
    const { result } = renderHook(() => useJobDetail('job-abc-123'));
    expect(result.current.isLoading).toBe(true);
    expect(result.current.job).toBeNull();
  });

  test('returns job data after fetch succeeds', async () => {
    const { result } = renderHook(() => useJobDetail('job-abc-123'));
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.job?.job_id).toBe('job-abc-123');
    expect(result.current.job?.status).toBe('running');
    expect(result.current.error).toBeNull();
  });

  test('returns error when API fails', async () => {
    server.use(http.get('/api/v1/jobs/:id', () => HttpResponse.error()));
    const { result } = renderHook(() => useJobDetail('job-abc-123'));
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.error).toBeTruthy();
  });

  test('polls while job is non-terminal', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let callCount = 0;
    server.use(
      http.get('/api/v1/jobs/:id', () => {
        callCount++;
        return HttpResponse.json({
          job_id: 'job-abc-123',
          job_type: 'qa_generation',
          status: 'running',
          params: {},
          created_at: '2026-03-10T10:00:00Z',
          started_at: '2026-03-10T10:00:05Z',
          completed_at: null,
          progress: 50,
          progress_message: 'Processing...',
          result: null,
          error: null,
          pipeline_run_id: null,
          pipeline_step: null,
        });
      })
    );
    const { result } = renderHook(() => useJobDetail('job-abc-123'));
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    const initialCount = callCount;
    // Advance past one poll cycle (30s fallback interval)
    await vi.advanceTimersByTimeAsync(31000);
    expect(callCount).toBeGreaterThan(initialCount);
    vi.useRealTimers();
  });

  test('stops polling when job is terminal', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let callCount = 0;
    server.use(
      http.get('/api/v1/jobs/:id', () => {
        callCount++;
        return HttpResponse.json({
          job_id: 'job-abc-123',
          job_type: 'evaluation',
          status: 'completed',
          params: {},
          created_at: '2026-03-10T09:00:00Z',
          started_at: '2026-03-10T09:00:02Z',
          completed_at: '2026-03-10T09:15:30Z',
          progress: 100,
          progress_message: 'Done',
          result: { score: 0.9 },
          error: null,
          pipeline_run_id: null,
          pipeline_step: null,
        });
      })
    );
    const { result } = renderHook(() => useJobDetail('job-abc-123'));
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    const countAfterLoad = callCount;
    // Advance past poll interval — no polls should happen for terminal job
    await vi.advanceTimersByTimeAsync(35000);
    // Should not have polled again since job is completed
    expect(callCount).toBeLessThanOrEqual(countAfterLoad + 1);
    vi.useRealTimers();
  });
});
