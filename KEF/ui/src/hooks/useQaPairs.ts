import { useState, useEffect, useCallback } from 'react';
import type { QaPair } from '../types/qaPairs';
import type { ApiEvaluationDatasetRow, ApiQaMetadata } from '../api/types';
import {
  fetchQaFile,
  fetchEvaluationDataset,
  addQaPair as apiAddPair,
  editQaPair as apiEditPair,
  deleteQaPair as apiDeletePair,
} from '../api/client';

const DATASET_SOURCES = new Set(['manual_curated', 'agent_generated', 'mixed']);

function splitDatasetFileId(id: string): { datasetSource: string; datasetId: string } | null {
  const [datasetSource, ...rest] = id.split('/');
  const datasetId = rest.join('/');
  if (!DATASET_SOURCES.has(datasetSource) || !datasetId) return null;
  return { datasetSource, datasetId };
}

export function useQaPairs(fileId: string | null) {
  const [pairs, setPairs] = useState<QaPair[]>([]);
  const [metadata, setMetadata] = useState<ApiQaMetadata | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  const loadPairs = useCallback(async (id: string) => {
    setIsLoading(true);
    setError(null);
    try {
      const datasetRef = splitDatasetFileId(id);
      if (datasetRef) {
        const dataset = await fetchEvaluationDataset(datasetRef.datasetSource, datasetRef.datasetId);
        setPairs(
          dataset.rows.map((row: ApiEvaluationDatasetRow) => ({
            index: row.index,
            question: row.question,
            answer: row.answer,
            source_document_id: row.document_id,
            expected_sources: row.expected_sources,
            category: dataset.dataset_source === 'mixed' ? row.provenance?.dataset_source : undefined,
            provenance: row.provenance,
            metadata: row.metadata,
          })),
        );
        setMetadata({
          qa_count: dataset.question_count,
          average_quality: null,
          source_document_name: null,
          source_doc_type: null,
          dataset_source: dataset.dataset_source,
          dataset_id: dataset.dataset_id,
          display_name: dataset.display_name,
          doc_type: dataset.doc_type,
          created_at: dataset.created_at,
          read_only: true,
        });
      } else {
        const data = await fetchQaFile(id);
        setPairs(data.pairs);
        setMetadata(data.metadata);
      }
    } catch (e) {
      setError(e as Error);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!fileId) {
      setPairs([]);
      setMetadata(null);
      setError(null);
      setIsLoading(false);
      return;
    }
    loadPairs(fileId);
  }, [fileId, loadPairs]);

  const addPair = useCallback(
    async (pair: { question: string; answer: string }) => {
      if (!fileId || splitDatasetFileId(fileId)) return;
      await apiAddPair(fileId, pair);
      await loadPairs(fileId);
    },
    [fileId, loadPairs],
  );

  const editPair = useCallback(
    async (idx: number, pair: { question: string; answer: string }) => {
      if (!fileId || splitDatasetFileId(fileId)) return;
      await apiEditPair(fileId, idx, pair);
      await loadPairs(fileId);
    },
    [fileId, loadPairs],
  );

  const deletePair = useCallback(
    async (idx: number) => {
      if (!fileId || splitDatasetFileId(fileId)) return;
      await apiDeletePair(fileId, idx);
      await loadPairs(fileId);
    },
    [fileId, loadPairs],
  );

  return { pairs, metadata, error, isLoading, addPair, editPair, deletePair };
}
