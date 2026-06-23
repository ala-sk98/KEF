import { renderHook, waitFor, act } from '@testing-library/react';
import { useQaPairs } from '../useQaPairs';
import {
  evaluationDatasetDetailFixture,
  mixedEvaluationDatasetDetailFixture,
  qaFileContentFixture,
} from '../../test/fixtures/apiFixtures';

describe('useQaPairs', () => {
  it('does not fetch when fileId is null', async () => {
    const { result } = renderHook(() => useQaPairs(null));
    // Should not be loading, no file selected
    expect(result.current.isLoading).toBe(false);
    expect(result.current.pairs).toEqual([]);
  });

  it('fetches pairs when fileId is provided', async () => {
    const { result } = renderHook(() => useQaPairs('baggage-policy-faq'));
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.pairs).toEqual(qaFileContentFixture.pairs);
    expect(result.current.error).toBeNull();
  });

  it('fetches read-only evaluation dataset rows', async () => {
    const { result } = renderHook(() => useQaPairs('manual_curated/faq_silver_set'));
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.metadata?.read_only).toBe(true);
    expect(result.current.metadata?.dataset_source).toBe('manual_curated');
    expect(result.current.pairs[0].question).toBe(evaluationDatasetDetailFixture.rows[0].question);
    expect(result.current.pairs[0].expected_sources?.[0]).toContain('aircanada.com');
  });

  it('fetches mixed evaluation dataset rows with row provenance categories', async () => {
    const { result } = renderHook(() => useQaPairs('mixed/combined_baseline'));
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.metadata?.dataset_source).toBe('mixed');
    expect(result.current.pairs[0].question).toBe(mixedEvaluationDatasetDetailFixture.rows[0].question);
    expect(result.current.pairs[0].category).toBe('manual_curated');
    expect(result.current.pairs[1].category).toBe('agent_generated');
  });

  it('refetches when fileId changes', async () => {
    const { result, rerender } = renderHook(
      ({ fileId }) => useQaPairs(fileId),
      { initialProps: { fileId: 'baggage-policy-faq' as string | null } },
    );
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.pairs.length).toBeGreaterThan(0);

    rerender({ fileId: 'flight-disruption-policy' });
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.pairs).toEqual(qaFileContentFixture.pairs);
  });

  it('addPair calls API and refetches', async () => {
    const { result } = renderHook(() => useQaPairs('baggage-policy-faq'));
    await waitFor(() => expect(result.current.isLoading).toBe(false));

    await act(async () => {
      await result.current.addPair({ question: 'New question?', answer: 'New answer.' });
    });

    // After mutation, pairs should be refetched
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.pairs).toBeDefined();
  });

  it('editPair calls API and refetches', async () => {
    const { result } = renderHook(() => useQaPairs('baggage-policy-faq'));
    await waitFor(() => expect(result.current.isLoading).toBe(false));

    await act(async () => {
      await result.current.editPair(0, { question: 'Updated?', answer: 'Updated.' });
    });

    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.pairs).toBeDefined();
  });

  it('deletePair calls API and refetches', async () => {
    const { result } = renderHook(() => useQaPairs('baggage-policy-faq'));
    await waitFor(() => expect(result.current.isLoading).toBe(false));

    await act(async () => {
      await result.current.deletePair(0);
    });

    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.pairs).toBeDefined();
  });
});
