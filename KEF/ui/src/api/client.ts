import type {
  ApiHealthResponse,
  ApiEvaluationListResponse,
  ApiMetricsResponse,
  ApiResponsesResponse,
  ApiDocumentTypesResponse,
  ApiDocumentListResponse,
  ApiCorpusExportsResponse,
  ApiConfigResponse,
  ApiConcurrencyResponse,
  ApiDocTypesConfigResponse,
  ApiJobResponse,
  ApiJobListResponse,
  ApiRagQueryRequest,
  ApiRagQueryResponse,
  ApiQaFilesResponse,
  ApiQaFileContentResponse,
  ApiQaPair,
  ApiEvaluationDatasetsResponse,
  ApiEvaluationDatasetDetail,
} from './types';
import { ApiError } from './errors';

const pathPrefix = import.meta.env.BASE_URL.replace(/\/$/, '');
const BASE_URL = `${pathPrefix}/api/v1`;

export interface RequestOptions {
  environment?: string;
  baseUrl?: string;
}

export function getBaseUrl(options?: RequestOptions): string {
  if (options?.baseUrl) {
    console.log('Using options.baseUrl:', options.baseUrl);
    return options.baseUrl;
  }
  if (options?.environment === 'Local') {
    console.log('Using LOCAL_BACKEND_URL:', BASE_URL);
    return BASE_URL;
  }
  console.log('Using DEFAULT_BASE_URL:', BASE_URL);
  return BASE_URL;
}

async function request<T>(path: string, init?: RequestInit, options?: RequestOptions): Promise<T> {
  const baseUrl = getBaseUrl(options);
  const res = await fetch(`${baseUrl}${path}`, { credentials: 'include', ...init });
  if (!res.ok) {
    const body = await res.text();
    throw new ApiError(res.status, body);
  }
  const text = await res.text();
  return text ? JSON.parse(text) : (undefined as T);
}

export function checkHealth(options?: RequestOptions): Promise<ApiHealthResponse> {
  return request<ApiHealthResponse>('/health', undefined, options);
}

export function fetchEvaluationRuns(options?: RequestOptions): Promise<ApiEvaluationListResponse> {
  return request<ApiEvaluationListResponse>('/artifacts/evaluations', undefined, options);
}

export function fetchRunMetrics(runId: string, options?: RequestOptions): Promise<ApiMetricsResponse> {
  return request<ApiMetricsResponse>(`/artifacts/evaluations/${encodeURIComponent(runId)}/metrics`, undefined, options);
}

export function fetchRunResponses(
  runId: string,
  params?: {
    limit?: number;
    offset?: number;
    min_score?: number;
    document_source?: string;
    category?: string;
    score_range?: string;
  },
  options?: RequestOptions,
): Promise<ApiResponsesResponse> {
  const query = new URLSearchParams();
  if (params?.limit !== undefined) query.set('limit', String(params.limit));
  if (params?.offset !== undefined) query.set('offset', String(params.offset));
  if (params?.min_score !== undefined) query.set('min_score', String(params.min_score));
  if (params?.document_source) query.set('document_source', params.document_source);
  if (params?.category) query.set('category', params.category);
  if (params?.score_range) query.set('score_range', params.score_range);
  const qs = query.toString();
  return request<ApiResponsesResponse>(
    `/artifacts/evaluations/${encodeURIComponent(runId)}/responses${qs ? `?${qs}` : ''}`,
    undefined,
    options,
  );
}

export function queryRag(
  body: ApiRagQueryRequest,
  options?: RequestOptions,
): Promise<ApiRagQueryResponse> {
  return request<ApiRagQueryResponse>('/rag/query', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }, options);
}

export function fetchDocumentTypes(options?: RequestOptions): Promise<ApiDocumentTypesResponse> {
  return request<ApiDocumentTypesResponse>('/artifacts/documents/types', undefined, options);
}

export function fetchDocuments(docType: string, options?: RequestOptions): Promise<ApiDocumentListResponse> {
  return request<ApiDocumentListResponse>(
    `/artifacts/documents?doc_type=${encodeURIComponent(docType)}`,
    undefined,
    options,
  );
}

export function deleteDocument(docType: string, filename: string, options?: RequestOptions): Promise<{ status: string }> {
  return request<{ status: string }>(
    `/artifacts/documents/${encodeURIComponent(docType)}/${encodeURIComponent(filename)}`,
    { method: 'DELETE' },
    options,
  );
}

export function deleteDocumentType(docType: string, options?: RequestOptions): Promise<{ status: string; count: number }> {
  return request<{ status: string; count: number }>(
    `/artifacts/documents/${encodeURIComponent(docType)}`,
    { method: 'DELETE' },
    options,
  );
}

export function getDocumentPreviewUrl(docType: string, filePath: string, options?: RequestOptions): string {
  const baseUrl = getBaseUrl(options);
  // Support both forward and backward slashes for cross-platform compatibility
  const basename = filePath.split(/[/\\]/).pop() ?? filePath;
  return `${baseUrl}/artifacts/documents/${encodeURIComponent(docType)}/${encodeURIComponent(basename)}`;
}

export function fetchCorpusExportTypes(options?: RequestOptions): Promise<ApiDocumentTypesResponse> {
  return request<ApiDocumentTypesResponse>('/artifacts/corpus-exports/types', undefined, options);
}

export function fetchCorpusExports(docType: string, options?: RequestOptions): Promise<ApiCorpusExportsResponse> {
  return request<ApiCorpusExportsResponse>(
    `/artifacts/corpus-exports?doc_type=${encodeURIComponent(docType)}`,
    undefined,
    options,
  );
}

export function fetchCorpusExportFiles(
  docType: string,
  exportId: string,
  options?: RequestOptions,
): Promise<ApiDocumentListResponse> {
  return request<ApiDocumentListResponse>(
    `/artifacts/corpus-exports/${encodeURIComponent(docType)}/${encodeURIComponent(exportId)}`,
    undefined,
    options,
  );
}

export function getCorpusExportPreviewUrl(
  docType: string,
  exportId: string,
  filePath: string,
  options?: RequestOptions,
): string {
  const baseUrl = getBaseUrl(options);
  const basename = filePath.split(/[/\\]/).pop() ?? filePath;
  const encodedPath = [
    encodeURIComponent(docType),
    encodeURIComponent(exportId),
    encodeURIComponent(basename),
  ].join('/');
  return `${baseUrl}/artifacts/corpus-exports/${encodedPath}`;
}

export function fetchConfig(options?: RequestOptions): Promise<ApiConfigResponse> {
  return request<ApiConfigResponse>('/config', undefined, options);
}

export function updateConfig(body: Partial<ApiConfigResponse>, options?: RequestOptions): Promise<ApiConfigResponse> {
  return request<ApiConfigResponse>('/config', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }, options);
}

export function fetchDocTypeConfig(options?: RequestOptions): Promise<ApiDocTypesConfigResponse> {
  return request<ApiDocTypesConfigResponse>('/config/doc-types', undefined, options);
}

export function fetchConcurrency(options?: RequestOptions): Promise<ApiConcurrencyResponse> {
  return request<ApiConcurrencyResponse>('/config/concurrency', undefined, options);
}

export function updateConcurrency(overrides: ApiConcurrencyResponse, options?: RequestOptions): Promise<ApiConcurrencyResponse> {
  return request<ApiConcurrencyResponse>('/config/concurrency', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(overrides),
  }, options);
}

export function fetchJobs(params?: {
  status?: string;
  job_type?: string;
  limit?: number;
  offset?: number;
}, options?: RequestOptions): Promise<ApiJobListResponse> {
  const query = new URLSearchParams();
  if (params?.status) query.set('status', params.status);
  if (params?.job_type) query.set('job_type', params.job_type);
  if (params?.limit !== undefined) query.set('limit', String(params.limit));
  if (params?.offset !== undefined) query.set('offset', String(params.offset));
  const qs = query.toString();
  return request<ApiJobListResponse>(`/jobs${qs ? `?${qs}` : ''}`, undefined, options);
}

export function fetchJob(jobId: string, options?: RequestOptions): Promise<ApiJobResponse> {
  return request<ApiJobResponse>(`/jobs/${encodeURIComponent(jobId)}`, undefined, options);
}

export function createJob(req: {
  job_type: string;
  params: Record<string, unknown>;
}, options?: RequestOptions): Promise<ApiJobResponse> {
  return request<ApiJobResponse>('/jobs', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req),
  }, options);
}

export function cancelJob(jobId: string, options?: RequestOptions): Promise<ApiJobResponse> {
  return request<ApiJobResponse>(`/jobs/${encodeURIComponent(jobId)}`, {
    method: 'DELETE',
  }, options);
}

export function terminateJob(jobId: string, options?: RequestOptions): Promise<ApiJobResponse> {
  return request<ApiJobResponse>(`/jobs/${encodeURIComponent(jobId)}/terminate`, {
    method: 'POST',
  }, options);
}

export function retryJob(jobId: string, options?: RequestOptions): Promise<ApiJobResponse> {
  return request<ApiJobResponse>(`/jobs/${encodeURIComponent(jobId)}/retry`, {
    method: 'POST',
  }, options);
}

export function fetchQaFiles(options?: RequestOptions): Promise<ApiQaFilesResponse> {
  return request<ApiQaFilesResponse>('/artifacts/qa-pairs', undefined, options);
}

export function fetchEvaluationDatasets(options?: RequestOptions): Promise<ApiEvaluationDatasetsResponse> {
  return request<ApiEvaluationDatasetsResponse>('/artifacts/evaluation-datasets', undefined, options);
}

export function fetchEvaluationDataset(
  datasetSource: string,
  datasetId: string,
  options?: RequestOptions,
): Promise<ApiEvaluationDatasetDetail> {
  return request<ApiEvaluationDatasetDetail>(
    `/artifacts/evaluation-datasets/${encodeURIComponent(datasetSource)}/${encodeURIComponent(datasetId)}`,
    undefined,
    options,
  );
}

export function fetchQaFile(fileId: string, options?: RequestOptions): Promise<ApiQaFileContentResponse> {
  return request<ApiQaFileContentResponse>(`/artifacts/qa-pairs/${encodeURIComponent(fileId)}`, undefined, options);
}

export function addQaPair(
  fileId: string,
  pair: Omit<ApiQaPair, 'index'>,
  options?: RequestOptions,
): Promise<ApiQaPair> {
  return request<ApiQaPair>(`/artifacts/qa-pairs/${encodeURIComponent(fileId)}/pairs`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(pair),
  }, options);
}

export function editQaPair(
  fileId: string,
  idx: number,
  pair: Omit<ApiQaPair, 'index'>,
  options?: RequestOptions,
): Promise<ApiQaPair> {
  return request<ApiQaPair>(`/artifacts/qa-pairs/${encodeURIComponent(fileId)}/pairs/${idx}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(pair),
  }, options);
}

export function deleteQaPair(fileId: string, idx: number, options?: RequestOptions): Promise<void> {
  return request<void>(`/artifacts/qa-pairs/${encodeURIComponent(fileId)}/pairs/${idx}`, { method: 'DELETE' }, options);
}
