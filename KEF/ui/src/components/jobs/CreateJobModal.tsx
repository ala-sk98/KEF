import { useEffect, useState } from 'react';
import { X, Info } from 'lucide-react';
import type { JobType, CreateJobRequest } from '../../types/jobs';
import { useDocTypeConfig, getDocTypeOptions } from '../shared/DocTypeSelect';
import { SearchableSelect } from '../shared/SearchableSelect';
import { fetchConfig, fetchEvaluationDatasets } from '../../api/client';
import type { ApiEvaluationDatasetInfo } from '../../api/types';

interface CreateJobModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (req: CreateJobRequest) => Promise<unknown>;
}

const JOB_TYPE_DESCRIPTIONS: Record<JobType, { description: string; output: string }> = {
  qa_generation: {
    description: 'Generate multi-document Q&A rows from local files or the configured Postgres corpus.',
    output: 'An agent-generated evaluation dataset under evaluation_sets/agent_generated.',
  },
  evaluation: {
    description: 'Run existing Q&A pairs against the configured RAG endpoint and score the results.',
    output: 'Evaluation metrics, retrieved context, and per-question responses.',
  },
};

const BASELINE_PRESETS = {
  smoke: 1,
  small: 25,
  medium: 50,
  large: 250,
} as const;

type BaselinePreset = keyof typeof BASELINE_PRESETS | 'full' | 'custom';

const DATASET_SOURCE_LABELS: Record<string, string> = {
  manual_curated: 'Manual curated',
  agent_generated: 'Agent generated',
  mixed: 'Mixed',
};

function datasetKey(dataset: ApiEvaluationDatasetInfo): string {
  return `${dataset.dataset_source}/${dataset.dataset_id}`;
}

function datasetLabel(dataset: ApiEvaluationDatasetInfo): string {
  return `${dataset.display_name} (${dataset.question_count})`;
}

function InfoTooltip({ description, output }: { description: string; output: string }) {
  const [open, setOpen] = useState(false);

  return (
    <div
      className="relative inline-block"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
    >
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        className="inline-flex items-center justify-center p-1 text-gray-400 hover:text-blue-600 focus:outline-none"
        aria-label="Job type info"
      >
        <Info className="h-4 w-4" />
      </button>
      {open && (
        <div className="absolute left-0 top-full z-50 mt-2 w-72 rounded-md border border-blue-200 bg-blue-50 p-3 text-xs text-blue-900 shadow-lg">
          <p className="mb-2 font-medium">{description}</p>
          <p>
            <span className="mr-1.5 text-[10px] font-bold uppercase tracking-wider text-blue-600">
              Output:
            </span>
            {output}
          </p>
        </div>
      )}
    </div>
  );
}

export function CreateJobModal({ open, onClose, onSubmit }: CreateJobModalProps) {
  const [jobType, setJobType] = useState<JobType>('evaluation');
  const [docType, setDocType] = useState('');
  const [corpusSource, setCorpusSource] = useState<'local_documents' | 'postgres'>('local_documents');
  const [documentsPath, setDocumentsPath] = useState('');
  const [datasetId, setDatasetId] = useState('');
  const [qaDataPath, setQaDataPath] = useState('');
  const [questionsPerDoc, setQuestionsPerDoc] = useState(10);
  const [maxFiles, setMaxFiles] = useState('');
  const [maxGroups, setMaxGroups] = useState('');
  const [maxQuestions, setMaxQuestions] = useState(String(BASELINE_PRESETS.smoke));
  const [evaluationName, setEvaluationName] = useState('');
  const [ragEndpoint, setRagEndpoint] = useState('');
  const [evaluationModel, setEvaluationModel] = useState('');
  const [baselinePreset, setBaselinePreset] = useState<BaselinePreset>('smoke');
  const [semanticEnabled, setSemanticEnabled] = useState(false);
  const [aiJudgeEnabled, setAiJudgeEnabled] = useState(false);
  const [evaluationDatasets, setEvaluationDatasets] = useState<ApiEvaluationDatasetInfo[]>([]);
  const [selectedDatasetKey, setSelectedDatasetKey] = useState('');
  const [datasetsLoading, setDatasetsLoading] = useState(false);
  const [datasetError, setDatasetError] = useState<string | null>(null);
  const [configLoading, setConfigLoading] = useState(false);
  const [configError, setConfigError] = useState<string | null>(null);
  const [postgresCorpusConfigured, setPostgresCorpusConfigured] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const docTypeConfig = useDocTypeConfig(open);
  const selectedDataset = evaluationDatasets.find((dataset) => datasetKey(dataset) === selectedDatasetKey);

  useEffect(() => {
    if (docTypeConfig && !docType) {
      const defaultDoc = docTypeConfig.doc_types?.[0];
      if (defaultDoc) setDocType(defaultDoc);
    }
  }, [docTypeConfig, docType]);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    setDatasetsLoading(true);
    setDatasetError(null);
    fetchEvaluationDatasets()
      .then((response) => {
        if (cancelled) return;
        setEvaluationDatasets(response.datasets);
        const preferred =
          response.datasets.find((dataset) => dataset.dataset_source === 'manual_curated') ??
          response.datasets[0];
        if (preferred) {
          setSelectedDatasetKey((current) => current || datasetKey(preferred));
          setDocType((current) => current || preferred.doc_type);
        }
      })
      .catch((err) => {
        if (!cancelled) setDatasetError(err instanceof Error ? err.message : 'Failed to load datasets');
      })
      .finally(() => {
        if (!cancelled) setDatasetsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [open]);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    setConfigLoading(true);
    setConfigError(null);
    fetchConfig()
      .then((response) => {
        if (cancelled) return;
        setPostgresCorpusConfigured(Boolean(response.corpus?.RAG_CORPUS_DATABASE_URL_CONFIGURED));
      })
      .catch((err) => {
        if (!cancelled) {
          setConfigError(err instanceof Error ? err.message : 'Failed to load configuration');
          setPostgresCorpusConfigured(false);
        }
      })
      .finally(() => {
        if (!cancelled) setConfigLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [open]);

  useEffect(() => {
    if (!configLoading && !postgresCorpusConfigured && corpusSource === 'postgres') {
      setCorpusSource('local_documents');
    }
  }, [configLoading, postgresCorpusConfigured, corpusSource]);

  if (!open) return null;

  function handleDatasetChange(value: string) {
    setSelectedDatasetKey(value);
    const dataset = evaluationDatasets.find((item) => datasetKey(item) === value);
    if (dataset) setDocType(dataset.doc_type);
  }

  function handlePresetChange(value: BaselinePreset) {
    setBaselinePreset(value);
    if (value === 'full') {
      setMaxQuestions('');
      return;
    }
    if (value !== 'custom') {
      setMaxQuestions(String(BASELINE_PRESETS[value]));
    }
  }

  function handleMaxQuestionsChange(value: string) {
    setMaxQuestions(value);
    const matchingPreset = Object.entries(BASELINE_PRESETS).find(([, count]) => String(count) === value);
    setBaselinePreset((matchingPreset?.[0] as BaselinePreset | undefined) ?? 'custom');
  }

  function buildParams(): Record<string, unknown> {
    if (jobType === 'qa_generation') {
      const params: Record<string, unknown> = { doc_type: docType, questions_per_doc: questionsPerDoc };
      if (corpusSource === 'postgres') params.corpus_source = corpusSource;
      if (documentsPath.trim()) params.documents_path = documentsPath.trim();
      if (datasetId.trim()) params.dataset_id = datasetId.trim();
      if (maxFiles) params.max_files = Number(maxFiles);
      if (maxGroups) params.max_groups = Number(maxGroups);
      return params;
    }

    const params: Record<string, unknown> = { doc_type: docType };
    if (evaluationName.trim()) params.evaluation_name = evaluationName.trim();
    if (selectedDataset) {
      params.dataset_source = selectedDataset.dataset_source;
      params.dataset_id = selectedDataset.dataset_id;
      params.doc_type = selectedDataset.doc_type || docType;
    } else if (qaDataPath.trim()) {
      params.qa_data_path = qaDataPath.trim();
    }
    if (ragEndpoint.trim()) params.rag_endpoint = ragEndpoint.trim();
    if (aiJudgeEnabled && evaluationModel.trim()) params.evaluation_model = evaluationModel.trim();
    if (maxQuestions) params.max_questions = Number(maxQuestions);
    params.enable_semantic_evaluation = semanticEnabled;
    params.enable_llm_judge = aiJudgeEnabled;
    params.enable_retrieval_metrics = true;
    return params;
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setSubmitError(null);
    try {
      await onSubmit({ job_type: jobType, params: buildParams() });
      onClose();
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : 'Failed to create job');
    } finally {
      setSubmitting(false);
    }
  }

  const description = JOB_TYPE_DESCRIPTIONS[jobType];
  const postgresCorpusDisabled = configLoading || !postgresCorpusConfigured;
  const submitDisabled =
    submitting ||
    (jobType === 'qa_generation'
      ? !docType || (corpusSource === 'postgres' && postgresCorpusDisabled)
      : !docType || (!selectedDataset && !qaDataPath.trim()));
  const groupedDatasets = evaluationDatasets.reduce<Record<string, ApiEvaluationDatasetInfo[]>>((groups, dataset) => {
    const label = DATASET_SOURCE_LABELS[dataset.dataset_source] ?? dataset.dataset_source;
    groups[label] = [...(groups[label] ?? []), dataset];
    return groups;
  }, {});

  return (
    <div
      data-testid="create-job-modal"
      className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/50 py-4 sm:items-center"
    >
      <div className="mx-4 flex max-h-[90vh] w-full max-w-2xl flex-col overflow-hidden rounded-lg bg-white shadow-xl">
        <div className="flex items-center justify-between border-b px-6 py-4">
          <h2 className="text-lg font-semibold text-gray-900">New Job</h2>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-600" aria-label="Close modal">
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="flex-1 space-y-4 overflow-y-auto px-6 py-4">
          <div>
            <div className="mb-1 flex items-center gap-2">
              <label htmlFor="job-type" className="block text-sm font-medium text-gray-700">
                Job Type
              </label>
              <InfoTooltip description={description.description} output={description.output} />
            </div>
            <select
              id="job-type"
              value={jobType}
              onChange={(e) => setJobType(e.target.value as JobType)}
              className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
            >
              <option value="evaluation">Evaluation</option>
              <option value="qa_generation">Q&A Generation</option>
            </select>
          </div>

          <div>
            <label htmlFor="doc-type" className="mb-1 block text-sm font-medium text-gray-700">
              Source
            </label>
            <SearchableSelect
              id="doc-type"
              value={docType}
              onChange={setDocType}
              options={getDocTypeOptions(docTypeConfig)}
              placeholder="Search sources..."
              groupBy
            />
          </div>

          {jobType === 'qa_generation' ? (
            <>
              <div>
                <label htmlFor="corpus-source" className="mb-1 block text-sm font-medium text-gray-700">
                  Corpus Source
                </label>
                <select
                  id="corpus-source"
                  value={corpusSource}
                  onChange={(e) => setCorpusSource(e.target.value as 'local_documents' | 'postgres')}
                  className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm disabled:bg-gray-50 disabled:text-gray-400"
                >
                  <option value="local_documents">Local documents</option>
                  <option value="postgres" disabled={postgresCorpusDisabled}>
                    Configured Postgres corpus
                  </option>
                </select>
                {configError && <p className="mt-1 text-xs text-red-600">{configError}</p>}
                {!configLoading && !postgresCorpusConfigured && (
                  <p className="mt-1 text-xs text-gray-500">RAG_CORPUS_DATABASE_URL is not configured.</p>
                )}
              </div>
              <div>
                <label htmlFor="documents-path" className="mb-1 block text-sm font-medium text-gray-700">
                  {corpusSource === 'postgres' ? 'Export Path' : 'Documents Path'}{' '}
                  <span className="font-normal text-gray-400">(optional)</span>
                </label>
                <input
                  id="documents-path"
                  type="text"
                  value={documentsPath}
                  onChange={(e) => setDocumentsPath(e.target.value)}
                  className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
                  placeholder={
                    corpusSource === 'postgres'
                      ? `data/corpus_exports/${docType || 'air_canada'}/<job-id>`
                      : `data/documents/${docType || 'air_canada'}`
                  }
                />
              </div>
              <div>
                <label htmlFor="dataset-id" className="mb-1 block text-sm font-medium text-gray-700">
                  Dataset ID <span className="font-normal text-gray-400">(optional)</span>
                </label>
                <input
                  id="dataset-id"
                  type="text"
                  value={datasetId}
                  onChange={(e) => setDatasetId(e.target.value)}
                  className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
                  placeholder="multi_doc_air_canada_probe"
                />
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div>
                  <label htmlFor="questions-per-doc" className="mb-1 block text-sm font-medium text-gray-700">
                    Questions Per Group
                  </label>
                  <input
                    id="questions-per-doc"
                    type="number"
                    min={1}
                    value={questionsPerDoc}
                    onChange={(e) => setQuestionsPerDoc(Number(e.target.value))}
                    className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label htmlFor="max-files" className="mb-1 block text-sm font-medium text-gray-700">
                    Max Files <span className="font-normal text-gray-400">(optional)</span>
                  </label>
                  <input
                    id="max-files"
                    type="number"
                    min={1}
                    value={maxFiles}
                    onChange={(e) => setMaxFiles(e.target.value)}
                    className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
                    placeholder="All"
                  />
                </div>
                <div>
                  <label htmlFor="max-groups" className="mb-1 block text-sm font-medium text-gray-700">
                    Max Groups <span className="font-normal text-gray-400">(optional)</span>
                  </label>
                  <input
                    id="max-groups"
                    type="number"
                    min={1}
                    value={maxGroups}
                    onChange={(e) => setMaxGroups(e.target.value)}
                    className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
                    placeholder="25"
                  />
                </div>
              </div>
            </>
          ) : (
            <>
              <div>
                <label htmlFor="evaluation-dataset" className="mb-1 block text-sm font-medium text-gray-700">
                  Evaluation Dataset
                </label>
                <select
                  id="evaluation-dataset"
                  value={selectedDatasetKey}
                  onChange={(e) => handleDatasetChange(e.target.value)}
                  className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
                  disabled={datasetsLoading || evaluationDatasets.length === 0}
                >
                  <option value="">Use Q&A data path</option>
                  {Object.entries(groupedDatasets).map(([label, datasets]) => (
                    <optgroup key={label} label={label}>
                      {datasets.map((dataset) => (
                        <option key={datasetKey(dataset)} value={datasetKey(dataset)}>
                          {datasetLabel(dataset)}
                        </option>
                      ))}
                    </optgroup>
                  ))}
                </select>
                {datasetError && <p className="mt-1 text-xs text-red-600">{datasetError}</p>}
              </div>
              <div>
                <label htmlFor="evaluation-name" className="mb-1 block text-sm font-medium text-gray-700">
                  Evaluation Name <span className="font-normal text-gray-400">(optional)</span>
                </label>
                <input
                  id="evaluation-name"
                  type="text"
                  value={evaluationName}
                  onChange={(e) => setEvaluationName(e.target.value)}
                  className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
                  placeholder="e.g. air-canada-rag-baseline"
                />
              </div>
              <div>
                <label htmlFor="qa-data-path" className="mb-1 block text-sm font-medium text-gray-700">
                  Q&A Data Path <span className="font-normal text-gray-400">(optional fallback)</span>
                </label>
                <input
                  id="qa-data-path"
                  type="text"
                  value={qaDataPath}
                  onChange={(e) => setQaDataPath(e.target.value)}
                  className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
                  placeholder={`generated_qa/${docType || 'air_canada'}`}
                />
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label htmlFor="baseline-preset" className="mb-1 block text-sm font-medium text-gray-700">
                    Baseline Preset
                  </label>
                  <select
                    id="baseline-preset"
                    value={baselinePreset}
                    onChange={(e) => handlePresetChange(e.target.value as BaselinePreset)}
                    className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
                  >
                    <option value="smoke">Smoke - 1</option>
                    <option value="small">Small - 25</option>
                    <option value="medium">Medium - 50</option>
                    <option value="large">Large - 250</option>
                    <option value="full">Full - all</option>
                    <option value="custom">Custom</option>
                  </select>
                </div>
                <div>
                  <label htmlFor="max-questions" className="mb-1 block text-sm font-medium text-gray-700">
                    Max Questions <span className="font-normal text-gray-400">(blank for full)</span>
                  </label>
                  <input
                    id="max-questions"
                    type="number"
                    min={1}
                    value={maxQuestions}
                    onChange={(e) => handleMaxQuestionsChange(e.target.value)}
                    className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
                    placeholder="All"
                  />
                </div>
              </div>
              <div>
                <label htmlFor="rag-endpoint" className="mb-1 block text-sm font-medium text-gray-700">
                  RAG Endpoint <span className="font-normal text-gray-400">(optional)</span>
                </label>
                <input
                  id="rag-endpoint"
                  type="url"
                  value={ragEndpoint}
                  onChange={(e) => setRagEndpoint(e.target.value)}
                  className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
                  placeholder="http://localhost:9000"
                />
              </div>
              <label className="flex items-center gap-2 text-sm text-gray-700">
                <input
                  type="checkbox"
                  checked={aiJudgeEnabled}
                  onChange={(e) => setAiJudgeEnabled(e.target.checked)}
                  className="h-4 w-4 rounded border-gray-300 text-blue-600"
                />
                AI judge scoring
              </label>
              <div>
                <label htmlFor="evaluation-model" className="mb-1 block text-sm font-medium text-gray-700">
                  Evaluation Model <span className="font-normal text-gray-400">(optional)</span>
                </label>
                <input
                  id="evaluation-model"
                  type="text"
                  value={evaluationModel}
                  onChange={(e) => setEvaluationModel(e.target.value)}
                  disabled={!aiJudgeEnabled}
                  className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm disabled:bg-gray-50 disabled:text-gray-400"
                  placeholder="gpt-5.5"
                />
              </div>
              <label className="flex items-center gap-2 text-sm text-gray-700">
                <input
                  type="checkbox"
                  checked={semanticEnabled}
                  onChange={(e) => setSemanticEnabled(e.target.checked)}
                  className="h-4 w-4 rounded border-gray-300 text-blue-600"
                />
                Semantic scoring
              </label>
            </>
          )}

          {submitError && <p className="text-sm text-red-600">{submitError}</p>}

          <div className="flex justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-md border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitDisabled}
              className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {submitting ? 'Creating...' : 'Create Job'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
