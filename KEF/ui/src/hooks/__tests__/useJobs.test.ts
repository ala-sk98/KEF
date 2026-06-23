import { renderHook, act, waitFor } from '@testing-library/react';
import { useJobs } from '../useJobs';

describe('useJobs', () => {
  it('fetches jobs on mount and sets loading states', async () => {
    const { result } = renderHook(() => useJobs());
    expect(result.current.isLoading).toBe(true);

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false);
    });

    expect(result.current.jobs.length).toBeGreaterThan(0);
    expect(result.current.error).toBeNull();
  });

  it('returns total and pagination info', async () => {
    const { result } = renderHook(() => useJobs());
    await waitFor(() => {
      expect(result.current.isLoading).toBe(false);
    });

    expect(result.current.total).toBe(4);
    expect(result.current.page).toBe(0);
    expect(result.current.pageSize).toBe(20);
  });

  it('supports filter changes', async () => {
    const { result } = renderHook(() => useJobs());
    await waitFor(() => {
      expect(result.current.isLoading).toBe(false);
    });

    act(() => {
      result.current.setFilters({ status: 'completed' });
    });

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false);
    });

    expect(result.current.jobs.every((j) => j.status === 'completed')).toBe(true);
  });

  it('creates a job and prepends it to the list', async () => {
    const { result } = renderHook(() => useJobs());
    await waitFor(() => {
      expect(result.current.isLoading).toBe(false);
    });

    const initialCount = result.current.jobs.length;

    await act(async () => {
      await result.current.createJob({
        job_type: 'evaluation',
        params: { doc_type: 'air_canada' },
      });
    });

    expect(result.current.jobs.length).toBe(initialCount + 1);
    expect(result.current.jobs[0].job_id).toBe('job-new-001');
  });

  it('cancels a job and updates status in list', async () => {
    const { result } = renderHook(() => useJobs());
    await waitFor(() => {
      expect(result.current.isLoading).toBe(false);
    });

    const jobId = result.current.jobs[0].job_id;

    await act(async () => {
      await result.current.cancelJob(jobId);
    });

    const updated = result.current.jobs.find((j) => j.job_id === jobId);
    expect(updated?.status).toBe('cancelled');
  });

  it('retries a job and prepends new job to list', async () => {
    const { result } = renderHook(() => useJobs());
    await waitFor(() => {
      expect(result.current.isLoading).toBe(false);
    });

    const initialCount = result.current.jobs.length;

    await act(async () => {
      await result.current.retryJob('job-004');
    });

    expect(result.current.jobs.length).toBe(initialCount + 1);
    expect(result.current.jobs[0].job_id).toBe('job-retry-001');
  });
});
