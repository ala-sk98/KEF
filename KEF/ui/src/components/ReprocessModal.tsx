import { useState, useEffect } from 'react';
import { X, RotateCcw, Scale } from 'lucide-react';
import type { ResponseData } from '../types/evaluation';
import { createJob } from '../api/client';

type ReprocessMode = 'full' | 'rejudge';

interface ReprocessModalProps {
  open: boolean;
  onClose: () => void;
  selectedRows: ResponseData[];
  docType: string;
  sourceRunId: string;
  onJobCreated: (jobId: string) => void;
}

export function ReprocessModal({
  open,
  onClose,
  selectedRows,
  docType,
  sourceRunId,
  onJobCreated,
}: ReprocessModalProps) {
  const [evaluationName, setEvaluationName] = useState('');
  const [mode, setMode] = useState<ReprocessMode>('full');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setEvaluationName(`Reprocess ${sourceRunId}`);
    setError(null);
    setMode('full');
  }, [open, sourceRunId]);

  if (!open) return null;

  const questionIds = selectedRows.map((r) => r.question_id);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const params: Record<string, unknown> = {
        doc_type: docType,
        question_ids: questionIds,
        source_eval_run_id: sourceRunId,
      };

      if (mode === 'rejudge') {
        params.reprocess_mode = 'rejudge';
      }

      if (evaluationName.trim()) {
        params.evaluation_name = evaluationName.trim();
      }
      const resp = await createJob({ job_type: 'evaluation', params });
      onJobCreated(resp.job_id);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create job');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="fixed inset-0 bg-black/40" onClick={onClose} />
      <div className="relative bg-white rounded-lg shadow-xl w-full max-w-lg mx-4">
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200">
          <div className="flex items-center gap-2">
            <RotateCcw className="h-5 w-5 text-blue-600" />
            <h2 className="text-lg font-semibold text-gray-900">Re-process Selected Questions</h2>
          </div>
          <button type="button" onClick={onClose} className="text-gray-400 hover:text-gray-600">
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="px-6 py-4 space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Reprocess Mode
              </label>
              <div className="grid grid-cols-2 gap-3">
                <button
                  type="button"
                  onClick={() => setMode('full')}
                  className={`flex items-center gap-2 p-3 rounded-lg border-2 text-left text-sm transition-colors ${
                    mode === 'full'
                      ? 'border-blue-500 bg-blue-50 text-blue-700'
                      : 'border-gray-200 bg-white text-gray-600 hover:border-gray-300'
                  }`}
                >
                  <RotateCcw className="h-4 w-4 flex-shrink-0" />
                  <div>
                    <div className="font-medium">Full Re-process</div>
                    <div className="text-xs text-gray-500 mt-0.5">
                      Re-query CHAIAgent and re-score
                    </div>
                  </div>
                </button>
                <button
                  type="button"
                  onClick={() => setMode('rejudge')}
                  className={`flex items-center gap-2 p-3 rounded-lg border-2 text-left text-sm transition-colors ${
                    mode === 'rejudge'
                      ? 'border-purple-500 bg-purple-50 text-purple-700'
                      : 'border-gray-200 bg-white text-gray-600 hover:border-gray-300'
                  }`}
                >
                  <Scale className="h-4 w-4 flex-shrink-0" />
                  <div>
                    <div className="font-medium">Re-judge Only</div>
                    <div className="text-xs text-gray-500 mt-0.5">
                      Re-run judge on existing answers
                    </div>
                  </div>
                </button>
              </div>
            </div>

            <div className="bg-gray-50 rounded-md p-3 text-sm">
              <p className="font-medium text-gray-800 mb-1">
                {selectedRows.length} question{selectedRows.length !== 1 ? 's' : ''} selected
              </p>
              <p className="text-xs text-gray-500">
                Source: <span className="font-mono">{sourceRunId}</span>
              </p>
              <p className="text-xs text-blue-600 mt-1">
                Results will be merged back into the source evaluation.
              </p>
            </div>

            <div>
              <label htmlFor="reprocess-name" className="block text-sm font-medium text-gray-700 mb-1">
                Evaluation Name
              </label>
              <input
                id="reprocess-name"
                type="text"
                value={evaluationName}
                onChange={(e) => setEvaluationName(e.target.value)}
                className="w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 text-sm"
                placeholder="Optional label for this run"
              />
            </div>

            {error && (
              <div className="text-sm text-red-600 bg-red-50 border border-red-200 rounded-md p-3">
                {error}
              </div>
            )}
          </div>

          <div className="px-6 py-4 bg-gray-50 border-t border-gray-200 flex justify-end gap-3 rounded-b-lg">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md hover:bg-gray-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting || selectedRows.length === 0}
              className="px-4 py-2 text-sm font-medium text-white bg-blue-600 rounded-md hover:bg-blue-700 disabled:opacity-50"
            >
              {submitting ? 'Creating...' : 'Create Job'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
