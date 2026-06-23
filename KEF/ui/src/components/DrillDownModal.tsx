import React, { useEffect } from 'react';
import { ResponseData } from '../types/evaluation';
import { RagAnswerViewer } from './RagAnswerViewer';
import { scoreTextColor } from '../utils/scoreColor';
import {
  X,
  FileText,
  HelpCircle,
  CheckCircle,
  AlertCircle,
  BrainCircuit,
  Search,
  ExternalLink,
} from 'lucide-react';

interface DrillDownModalProps {
  isOpen: boolean;
  onClose: () => void;
  data: ResponseData | null;
}

function previewText(value: string, limit = 700): string {
  const clean = value.replace(/\s+/g, ' ').trim();
  if (clean.length <= limit) return clean;
  return `${clean.slice(0, limit).trim()}...`;
}

export const DrillDownModal: React.FC<DrillDownModalProps> = ({
  isOpen,
  onClose,
  data,
}) => {
  useEffect(() => {
    document.body.style.overflow = isOpen ? 'hidden' : 'unset';
    return () => {
      document.body.style.overflow = 'unset';
    };
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen || !data) return null;

  const showRecall =
    data.scores.source_document_recall !== null &&
    data.scores.source_document_recall !== undefined;
  const expectedSources = data.expected_sources ?? [];
  const retrievedContext = data.retrieved_context ?? [];

  const ScoreItem = ({ label, score }: { label: string; score: number | null | undefined }) => (
    <div className="flex justify-between items-center py-2 border-b border-gray-100 last:border-0">
      <span className="text-sm text-gray-600">{label}</span>
      <span className={`font-semibold ${scoreTextColor(score != null && score > 1 ? score / 5 : score)}`}>
        {score == null ? '-' : score.toFixed(2)}
      </span>
    </div>
  );

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto" aria-labelledby="modal-title" role="dialog" aria-modal="true">
      <div className="flex items-end justify-center min-h-screen pt-4 px-4 pb-20 text-center sm:block sm:p-0">
        <div className="fixed inset-0 bg-gray-500 bg-opacity-75 transition-opacity" aria-hidden="true" onClick={onClose} />

        <span className="hidden sm:inline-block sm:align-middle sm:h-screen" aria-hidden="true">
          &#8203;
        </span>

        <div className="inline-block align-bottom bg-white rounded-lg text-left overflow-hidden shadow-xl transform transition-all sm:my-8 sm:align-middle sm:max-w-4xl sm:w-full">
          <div className="bg-gray-50 px-4 py-4 sm:px-6 border-b border-gray-200 flex justify-between items-center sticky top-0 z-10">
            <div>
              <h3 className="text-lg leading-6 font-medium text-gray-900" id="modal-title">
                Evaluation Details
              </h3>
              <p className="mt-1 text-sm text-gray-500 flex items-center gap-2">
                <FileText className="h-4 w-4" />
                {data.document_source} - ID: {data.question_id}
                {data.data_source && (
                  <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-indigo-100 text-indigo-800">
                    {data.data_source}
                  </span>
                )}
              </p>
            </div>
            <button
              type="button"
              className="bg-white rounded-md text-gray-400 hover:text-gray-500 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 p-1"
              onClick={onClose}
            >
              <span className="sr-only">Close</span>
              <X className="h-6 w-6" aria-hidden="true" />
            </button>
          </div>

          <div className="px-4 py-5 sm:p-6 max-h-[calc(100vh-10rem)] overflow-y-auto">
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="lg:col-span-2 space-y-6">
                <div className="bg-blue-50 rounded-lg p-4 border border-blue-100">
                  <h4 className="flex items-center text-sm font-semibold text-blue-800 mb-2">
                    <HelpCircle className="h-4 w-4 mr-2" />
                    Question
                  </h4>
                  <p className="text-gray-900 text-lg">{data.question}</p>
                </div>

                <div className="bg-green-50 rounded-lg p-4 border border-green-100">
                  <h4 className="flex items-center text-sm font-semibold text-green-800 mb-2">
                    <CheckCircle className="h-4 w-4 mr-2" />
                    Ground Truth Answer
                  </h4>
                  <p className="text-gray-800 whitespace-pre-line">{data.ground_truth_answer}</p>
                </div>

                <div className="bg-gray-50 rounded-lg p-4 border border-gray-200">
                  <h4 className="flex items-center text-sm font-semibold text-gray-700 mb-2">
                    <AlertCircle className="h-4 w-4 mr-2" />
                    CHAIAgent Response
                  </h4>
                  {data.rag_answer ? (
                    <RagAnswerViewer ragAnswer={data.rag_answer} />
                  ) : (
                    <p className="text-gray-400 italic">No answer received.</p>
                  )}
                </div>

                {(expectedSources.length > 0 || retrievedContext.length > 0) && (
                  <div className="bg-white rounded-lg p-4 border border-gray-200">
                    <h4 className="flex items-center text-sm font-semibold text-gray-800 mb-3">
                      <Search className="h-4 w-4 mr-2" />
                      Retrieval Evidence
                    </h4>

                    {expectedSources.length > 0 && (
                      <div className="mb-4">
                        <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-gray-500">
                          Expected Sources
                        </div>
                        <div className="space-y-1">
                          {expectedSources.map((source) => (
                            <a
                              key={source}
                              href={source}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="flex items-start gap-1.5 break-all text-sm text-blue-700 hover:text-blue-900 hover:underline"
                            >
                              <ExternalLink className="mt-0.5 h-3.5 w-3.5 flex-shrink-0" />
                              {source}
                            </a>
                          ))}
                        </div>
                      </div>
                    )}

                    {retrievedContext.length > 0 && (
                      <div className="space-y-3">
                        <div className="text-xs font-semibold uppercase tracking-wide text-gray-500">
                          Retrieved Context
                        </div>
                        {retrievedContext.map((item, index) => (
                          <div
                            key={`${item.rank ?? index}-${item.source_url ?? item.title ?? index}`}
                            className="rounded-md border border-gray-200 bg-gray-50 p-3"
                          >
                            <div className="mb-2 flex flex-wrap items-center gap-2 text-xs text-gray-500">
                              <span className="font-semibold text-gray-700">Rank {item.rank ?? index + 1}</span>
                              {item.score != null && <span>Score {item.score.toFixed(3)}</span>}
                              {item.title && <span className="font-medium text-gray-700">{item.title}</span>}
                            </div>
                            {item.source_url && (
                              <a
                                href={item.source_url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="mb-2 flex items-start gap-1.5 break-all text-xs text-blue-700 hover:text-blue-900 hover:underline"
                              >
                                <ExternalLink className="mt-0.5 h-3 w-3 flex-shrink-0" />
                                {item.source_url}
                              </a>
                            )}
                            <p className="text-sm leading-6 text-gray-800">{previewText(item.content)}</p>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {(data.rag_judge_reasoning?.trim() || data.ai_judge_reasoning?.trim()) && (
                  <div className="bg-purple-50 rounded-lg p-4 border border-purple-100">
                    <h4 className="flex items-center text-sm font-semibold text-purple-800 mb-2">
                      <BrainCircuit className="h-4 w-4 mr-2" />
                      RAG Judge Reasoning
                    </h4>
                    <p className="text-gray-800 italic break-words overflow-y-auto max-h-64 whitespace-pre-line">
                      {data.rag_judge_reasoning?.trim() || data.ai_judge_reasoning?.trim()}
                    </p>
                  </div>
                )}
              </div>

              <div className="lg:col-span-1">
                <div className="sticky top-0 space-y-3">
                  <div className="bg-white border border-gray-200 rounded-lg shadow-sm">
                    <div className="px-4 py-3 border-b border-gray-200 bg-gray-50 rounded-t-lg">
                      <h4 className="text-sm font-semibold text-gray-800">Score Breakdown</h4>
                    </div>
                    <div className="p-4">
                      <div className="mb-6 text-center">
                        <div className="text-sm text-gray-500 mb-1">Composite Score</div>
                        <div className={`text-5xl font-bold ${scoreTextColor(data.scores.composite_score)}`}>
                          {(data.scores.composite_score ?? 0).toFixed(2)}
                        </div>
                        {data.scores.score_completeness_percent != null && data.scores.score_completeness_percent < 1 && (
                          <div
                            data-testid="completeness-chip"
                            title="Composite was re-normalized over the components that produced a value."
                            className="mt-2 inline-flex items-center gap-1 text-[11px] font-medium text-yellow-800 bg-yellow-50 border border-yellow-200 rounded px-2 py-0.5"
                          >
                            <AlertCircle className="h-3 w-3" />
                            Partial: {Math.round(data.scores.score_completeness_percent * 100)}% scored
                          </div>
                        )}
                      </div>

                      <div className="space-y-1">
                        <ScoreItem label="Groundedness (0-5)" score={data.scores.groundedness_score} />
                        <ScoreItem label="Answer Quality (0-5)" score={data.scores.answer_quality_score} />
                        <ScoreItem label="Semantic Similarity" score={data.scores.semantic_similarity} />
                        {showRecall && (
                          <ScoreItem label="Source Document Recall" score={data.scores.source_document_recall} />
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div className="bg-gray-50 px-4 py-3 sm:px-6 sm:flex sm:flex-row-reverse border-t border-gray-200">
            <button
              type="button"
              className="w-full inline-flex justify-center rounded-md border border-gray-300 shadow-sm px-4 py-2 bg-white text-base font-medium text-gray-700 hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 sm:ml-3 sm:w-auto sm:text-sm"
              onClick={onClose}
            >
              Close
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
