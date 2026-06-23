import { useState, useEffect, useMemo } from 'react';
import type { ApiQaFileInfo } from '../api/types';
import { fetchEvaluationDatasets, fetchQaFiles } from '../api/client';
import { getCategoryLabel, getCategoryOrder } from '../utils/categoryLabels';

export interface QaFileGroup {
  category: string;
  label: string;
  files: ApiQaFileInfo[];
  fileCount: number;
  totalPairs: number;
  avgQuality: number | null;
}

export function useQaFiles() {
  const [files, setFiles] = useState<ApiQaFileInfo[]>([]);
  const [error, setError] = useState<Error | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');

  useEffect(() => {
    let cancelled = false;
    Promise.all([fetchQaFiles(), fetchEvaluationDatasets()])
      .then(([qaData, datasetData]) => {
        if (cancelled) return;
        const datasetFiles: ApiQaFileInfo[] = datasetData.datasets.map((dataset) => ({
          name: `${dataset.dataset_source}/${dataset.dataset_id}`,
          qa_count: dataset.question_count,
          average_quality: null,
          doc_source_category: dataset.dataset_source,
          artifact_type: 'evaluation_dataset',
          dataset_source: dataset.dataset_source,
          dataset_id: dataset.dataset_id,
          display_name: dataset.display_name,
          doc_type: dataset.doc_type,
          created_at: dataset.created_at,
          read_only: true,
        }));
        setFiles([...datasetFiles, ...qaData.files.map((file) => ({ artifact_type: 'qa_file' as const, ...file }))]);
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

  const groups = useMemo(() => {
    const byCategory = new Map<string, ApiQaFileInfo[]>();
    for (const f of files) {
      const cat = f.doc_source_category ?? 'other';
      const list = byCategory.get(cat);
      if (list) {
        list.push(f);
      } else {
        byCategory.set(cat, [f]);
      }
    }

    const order = getCategoryOrder();
    const sortedKeys = [...byCategory.keys()].sort((a, b) => {
      const ai = order.indexOf(a);
      const bi = order.indexOf(b);
      return (ai === -1 ? 999 : ai) - (bi === -1 ? 999 : bi);
    });

    return sortedKeys.map((cat): QaFileGroup => {
      const groupFiles = byCategory.get(cat)!;
      const qualityScores = groupFiles
        .map((f) => f.average_quality)
        .filter((q): q is number => q != null);
      const avgQuality =
        qualityScores.length > 0
          ? qualityScores.reduce((a, b) => a + b, 0) / qualityScores.length
          : null;
      return {
        category: cat,
        label: getCategoryLabel(cat),
        files: groupFiles,
        fileCount: groupFiles.length,
        totalPairs: groupFiles.reduce((sum, f) => sum + f.qa_count, 0),
        avgQuality,
      };
    });
  }, [files]);

  return { files, groups, searchQuery, setSearchQuery, error, isLoading };
}
