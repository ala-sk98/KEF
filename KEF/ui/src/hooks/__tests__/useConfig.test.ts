import { renderHook, waitFor } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import { http, HttpResponse } from 'msw';
import { server } from '../../test/mocks/server';
import { useConfig } from '../useConfig';
import { configFixture, concurrencyFixture } from '../../test/fixtures/apiFixtures';

describe('useConfig', () => {
  it('returns loading state initially', () => {
    const { result } = renderHook(() => useConfig());
    expect(result.current.isLoading).toBe(true);
    expect(result.current.config).toBeNull();
  });

  it('fetches config and concurrency on mount', async () => {
    const { result } = renderHook(() => useConfig());

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false);
    });

    expect(result.current.config).toEqual(configFixture);
    expect(result.current.concurrency).toEqual(concurrencyFixture);
    expect(result.current.error).toBeNull();
  });

  it('sets error on fetch failure', async () => {
    server.use(
      http.get('/api/v1/config', () => {
        return new HttpResponse(null, { status: 500 });
      }),
    );

    const { result } = renderHook(() => useConfig());

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false);
    });

    expect(result.current.error).toBeTruthy();
  });

  it('saveConfig updates and refetches', async () => {
    const { result } = renderHook(() => useConfig());

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false);
    });

    await result.current.saveConfig({ models: { DEFAULT_MODEL: 'gpt-5.5' } });

    await waitFor(() => {
      expect(result.current.isSaving).toBe(false);
    });

    expect(result.current.saveSuccess).toBe(true);
    expect(result.current.saveError).toBeNull();
  });

  it('saveConfig sets saveError on failure', async () => {
    server.use(
      http.put('/api/v1/config', () => {
        return new HttpResponse(null, { status: 500 });
      }),
    );

    const { result } = renderHook(() => useConfig());

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false);
    });

    await result.current.saveConfig({ models: { DEFAULT_MODEL: 'bad' } }).catch(() => {});

    await waitFor(() => {
      expect(result.current.isSaving).toBe(false);
    });

    expect(result.current.saveError).toBeTruthy();
    expect(result.current.saveSuccess).toBe(false);
  });
});
