import { renderHook, waitFor } from '@testing-library/react';
import { useQaFiles } from '../useQaFiles';
import { evaluationDatasetsFixture, qaFilesFixture } from '../../test/fixtures/apiFixtures';

describe('useQaFiles', () => {
  it('starts in loading state', () => {
    const { result } = renderHook(() => useQaFiles());
    expect(result.current.isLoading).toBe(true);
    expect(result.current.files).toEqual([]);
    expect(result.current.error).toBeNull();
  });

  it('fetches and returns file list', async () => {
    const { result } = renderHook(() => useQaFiles());
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.files).toHaveLength(qaFilesFixture.files.length + evaluationDatasetsFixture.datasets.length);
    expect(result.current.files).toEqual(
      expect.arrayContaining([
        expect.objectContaining({ name: qaFilesFixture.files[0].name, artifact_type: 'qa_file' }),
        expect.objectContaining({
          name: 'manual_curated/faq_silver_set',
          artifact_type: 'evaluation_dataset',
          read_only: true,
        }),
        expect.objectContaining({
          name: 'mixed/combined_baseline',
          doc_source_category: 'mixed',
          artifact_type: 'evaluation_dataset',
        }),
      ]),
    );
    expect(result.current.error).toBeNull();
  });
});
