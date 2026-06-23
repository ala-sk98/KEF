import { renderHook, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { server } from '../../test/mocks/server';
import { useDocuments } from '../useDocuments';

describe('useDocuments', () => {
  test('fetches documents for the given doc type', async () => {
    const { result } = renderHook(() => useDocuments('air_canada'));
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.files).toEqual([
      'documents/air_canada/baggage_policy.pdf',
      'documents/air_canada/change_booking.html',
    ]);
    expect(result.current.error).toBeNull();
  });

  test('re-fetches when docType changes', async () => {
    const { result, rerender } = renderHook(
      ({ docType }) => useDocuments(docType),
      { initialProps: { docType: 'air_canada' } },
    );
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.files.length).toBe(2);

    rerender({ docType: 'manual_curated' });
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.files).toEqual([
      'documents/air_canada/baggage_policy.pdf',
      'documents/air_canada/change_booking.html',
    ]);
  });

  test('returns empty array when no documents found', async () => {
    server.use(http.get('/api/v1/artifacts/documents', () => HttpResponse.json({ files: [] })));
    const { result } = renderHook(() => useDocuments('air_canada'));
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.files).toEqual([]);
  });

  test('sets error on fetch failure', async () => {
    server.use(
      http.get('/api/v1/artifacts/documents', () =>
        HttpResponse.json({ detail: 'Server error' }, { status: 500 }),
      ),
    );
    const { result } = renderHook(() => useDocuments('air_canada'));
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.error).toBeInstanceOf(Error);
    expect(result.current.files).toEqual([]);
  });
});
