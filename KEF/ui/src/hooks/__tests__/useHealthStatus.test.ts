import { renderHook, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { server } from '../../test/mocks/server';
import { useHealthStatus } from '../useHealthStatus';

describe('useHealthStatus', () => {
  test('returns loading state initially', () => {
    const { result } = renderHook(() => useHealthStatus());
    expect(result.current.isLoading).toBe(true);
    expect(result.current.data).toBeNull();
  });

  test('returns health data after fetch succeeds', async () => {
    const { result } = renderHook(() => useHealthStatus());
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.data?.status).toBe('ok');
    expect(result.current.error).toBeNull();
  });

  test('returns error when API is unreachable', async () => {
    server.use(http.get('/api/v1/health', () => HttpResponse.error()));
    const { result } = renderHook(() => useHealthStatus());
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.error).toBeTruthy();
  });
});
