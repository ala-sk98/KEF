import { http, HttpResponse } from 'msw';
import {
  healthFixture,
  evaluationListFixture,
  metricsFixture,
  responsesFixture,
  airCanadaDocumentsFixture,
  corpusExportFilesFixture,
  corpusExportsFixture,
  configFixture,
  concurrencyFixture,
  jobListFixture,
  jobFixturePending,
  jobFixture,
  qaFilesFixture,
  qaFileContentFixture,
  evaluationDatasetsFixture,
  evaluationDatasetDetailFixture,
  agentGeneratedEvaluationDatasetDetailFixture,
  mixedEvaluationDatasetDetailFixture,
} from '../fixtures/apiFixtures';

export const handlers = [
  http.get('/api/v1/health', () => {
    return HttpResponse.json(healthFixture);
  }),

  http.get('/api/v1/artifacts/evaluations', () => {
    return HttpResponse.json(evaluationListFixture);
  }),

  http.get('/api/v1/artifacts/evaluations/:runId/metrics', () => {
    return HttpResponse.json(metricsFixture);
  }),

  http.get('/api/v1/artifacts/evaluations/:runId/responses', ({ request }) => {
    const url = new URL(request.url);
    const limit = Number(url.searchParams.get('limit') ?? 20);
    const offset = Number(url.searchParams.get('offset') ?? 0);
    return HttpResponse.json({
      ...responsesFixture,
      responses: responsesFixture.responses.slice(offset, offset + limit),
      limit,
      offset,
    });
  }),

  http.get('/api/v1/artifacts/documents/types', () => {
    return HttpResponse.json({ types: ['air_canada'] });
  }),

  http.get('/api/v1/artifacts/documents', () => {
    return HttpResponse.json(airCanadaDocumentsFixture);
  }),

  http.get('/api/v1/artifacts/corpus-exports/types', () => {
    return HttpResponse.json({ types: ['air_canada'] });
  }),

  http.get('/api/v1/artifacts/corpus-exports', () => {
    return HttpResponse.json(corpusExportsFixture);
  }),

  http.get('/api/v1/artifacts/corpus-exports/:docType/:exportId', () => {
    return HttpResponse.json(corpusExportFilesFixture);
  }),

  http.get('/api/v1/config', () => {
    return HttpResponse.json(configFixture);
  }),

  http.put('/api/v1/config', async ({ request }) => {
    const body = await request.json();
    return HttpResponse.json({ ...configFixture, ...(body as object) });
  }),

  http.get('/api/v1/config/concurrency', () => {
    return HttpResponse.json(concurrencyFixture);
  }),

  http.put('/api/v1/config/concurrency', async ({ request }) => {
    const body = await request.json();
    return HttpResponse.json({ ...concurrencyFixture, ...(body as object) });
  }),

  http.get('/api/v1/config/doc-types', () => {
    return HttpResponse.json({
      doc_types: ['air_canada'],
      groups: {
        documents: { label: 'RAG Corpus', types: ['air_canada'] },
      },
    });
  }),

  http.get('/api/v1/jobs', ({ request }) => {
    const url = new URL(request.url);
    const limit = Number(url.searchParams.get('limit') ?? 20);
    const offset = Number(url.searchParams.get('offset') ?? 0);
    const status = url.searchParams.get('status');
    const jobType = url.searchParams.get('job_type');
    let filtered = jobListFixture.jobs;
    if (status) filtered = filtered.filter((j) => j.status === status);
    if (jobType) filtered = filtered.filter((j) => j.job_type === jobType);
    return HttpResponse.json({
      jobs: filtered.slice(offset, offset + limit),
      total: filtered.length,
      limit,
      offset,
    });
  }),

  http.post('/api/v1/jobs', async ({ request }) => {
    const body = (await request.json()) as Record<string, unknown>;
    return HttpResponse.json(
      {
        ...jobFixturePending,
        job_id: 'job-new-001',
        job_type: body.job_type,
        params: body.params as Record<string, unknown>,
      },
      { status: 201 },
    );
  }),

  http.get('/api/v1/jobs/:id', () => {
    return HttpResponse.json(jobFixture);
  }),

  http.delete('/api/v1/jobs/:id', ({ params }) => {
    return HttpResponse.json({ ...jobFixture, job_id: params.id, status: 'cancelled' });
  }),

  http.post('/api/v1/jobs/:id/retry', () => {
    return HttpResponse.json({ ...jobFixture, status: 'pending', job_id: 'job-retry-001' });
  }),

  http.get('/api/v1/artifacts/qa-pairs', ({ request }) => {
    const url = new URL(request.url);
    // Only match the list endpoint, not file-specific ones
    if (url.pathname === '/api/v1/artifacts/qa-pairs') {
      return HttpResponse.json(qaFilesFixture);
    }
  }),

  http.get('/api/v1/artifacts/evaluation-datasets', () => {
    return HttpResponse.json(evaluationDatasetsFixture);
  }),

  http.get('/api/v1/artifacts/evaluation-datasets/:datasetSource/:datasetId', ({ params }) => {
    if (params.datasetSource === 'agent_generated' && params.datasetId === 'multi_doc_probe') {
      return HttpResponse.json(agentGeneratedEvaluationDatasetDetailFixture);
    }
    if (params.datasetSource === 'mixed' && params.datasetId === 'combined_baseline') {
      return HttpResponse.json(mixedEvaluationDatasetDetailFixture);
    }
    return HttpResponse.json(evaluationDatasetDetailFixture);
  }),

  http.get('/api/v1/artifacts/qa-pairs/:fileId', () => {
    return HttpResponse.json(qaFileContentFixture);
  }),

  http.post('/api/v1/artifacts/qa-pairs/:fileId/pairs', async ({ request }) => {
    const body = (await request.json()) as Record<string, unknown>;
    return HttpResponse.json({
      index: qaFileContentFixture.pairs.length,
      ...body,
    }, { status: 201 });
  }),

  http.put('/api/v1/artifacts/qa-pairs/:fileId/pairs/:idx', async ({ request, params }) => {
    const body = (await request.json()) as Record<string, unknown>;
    return HttpResponse.json({
      index: Number(params.idx),
      ...body,
    });
  }),

  http.delete('/api/v1/artifacts/qa-pairs/:fileId/pairs/:idx', () => {
    return new HttpResponse(null, { status: 204 });
  }),
];
