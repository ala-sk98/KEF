import { useState, useEffect, useCallback } from 'react';
import type { ApiConfigResponse, ApiConcurrencyResponse } from '../api/types';
import {
  fetchConfig,
  updateConfig,
  fetchConcurrency,
  updateConcurrency,
} from '../api/client';

export function useConfig() {
  const [config, setConfig] = useState<ApiConfigResponse | null>(null);
  const [concurrency, setConcurrency] = useState<ApiConcurrencyResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [saveError, setSaveError] = useState<Error | null>(null);
  const [saveSuccess, setSaveSuccess] = useState(false);

  useEffect(() => {
    let cancelled = false;

    Promise.all([fetchConfig(), fetchConcurrency()])
      .then(([configData, concurrencyData]) => {
        if (!cancelled) {
          setConfig(configData);
          setConcurrency(concurrencyData);
        }
      })
      .catch((e) => {
        if (!cancelled) setError(e);
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const saveConfig = useCallback(
    async (partial: Record<string, unknown>) => {
      setIsSaving(true);
      setSaveError(null);
      setSaveSuccess(false);
      try {
        await updateConfig(partial as Partial<ApiConfigResponse>);
        const refreshed = await fetchConfig();
        setConfig(refreshed);
        setSaveSuccess(true);
      } catch (e) {
        setSaveError(e as Error);
        throw e;
      } finally {
        setIsSaving(false);
      }
    },
    [],
  );

  const saveConcurrency = useCallback(
    async (overrides: ApiConcurrencyResponse) => {
      setIsSaving(true);
      setSaveError(null);
      setSaveSuccess(false);
      try {
        const updated = await updateConcurrency(overrides);
        setConcurrency(updated);
        setSaveSuccess(true);
      } catch (e) {
        setSaveError(e as Error);
        throw e;
      } finally {
        setIsSaving(false);
      }
    },
    [],
  );

  return {
    config,
    concurrency,
    isLoading,
    error,
    saveConfig,
    saveConcurrency,
    isSaving,
    saveError,
    saveSuccess,
  };
}
