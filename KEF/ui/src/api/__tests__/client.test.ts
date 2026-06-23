import { http, HttpResponse } from 'msw';
import { server } from '../../test/mocks/server';
import { checkHealth, fetchEvaluationRuns, fetchRunMetrics, fetchRunResponses, fetchJob, cancelJob, retryJob } from '../client';
import { ApiError } from '../errors';

describe('checkHealth', () => {
  test('returns parsed health response', async () => {
    const result = await checkHealth();
    expect(result.status).toBe('ok');
    expect(result.version).toBe('1.0.0');
    expect(typeof result.uptime_seconds).toBe('number');
  });

  test('throws on network error', async () => {
    server.use(http.get('/api/v1/health', () => HttpResponse.error()));
    await expect(checkHealth()).rejects.toThrow();
  });
});

describe('fetchEvaluationRuns', () => {
  test('returns runs array', async () => {
    const result = await fetchEvaluationRuns();
    expect(result.runs).toBeInstanceOf(Array);
    expect(result.runs.length).toBeGreaterThan(0);
    expect(result.runs[0]).toHaveProperty('run_id');
  });
});

describe('fetchRunMetrics', () => {
  test('returns raw metrics for a given run_id', async () => {
    const result = await fetchRunMetrics('rag_qa_evaluations');
    expect(result.summary).toBeDefined();
    expect(result.component_scores).toBeDefined();
    expect(result.score_distribution).toBeDefined();
  });

  test('throws ApiError on 404', async () => {
    server.use(
      http.get('/api/v1/artifacts/evaluations/:runId/metrics', () => {
        return HttpResponse.json({ error: 'not_found' }, { status: 404 });
      })
    );
    await expect(fetchRunMetrics('nonexistent')).rejects.toThrow(ApiError);
  });
});

describe('fetchRunResponses', () => {
  test('returns paginated responses', async () => {
    const result = await fetchRunResponses('rag_qa_evaluations');
    expect(result.responses).toBeInstanceOf(Array);
    expect(result.total).toBeGreaterThan(0);
  });

  test('passes limit and offset as query params', async () => {
    const result = await fetchRunResponses('rag_qa_evaluations', { limit: 5, offset: 10 });
    expect(result.limit).toBe(5);
    expect(result.offset).toBe(10);
  });
});

describe('fetchJob', () => {
  test('returns job data for a given id', async () => {
    const result = await fetchJob('job-abc-123');
    expect(result.job_id).toBe('job-abc-123');
    expect(result.job_type).toBe('qa_generation');
    expect(result.status).toBe('running');
    expect(result.params).toBeDefined();
  });

  test('throws ApiError on 404', async () => {
    server.use(
      http.get('/api/v1/jobs/:id', () => {
        return HttpResponse.json({ error: 'not_found' }, { status: 404 });
      })
    );
    await expect(fetchJob('nonexistent')).rejects.toThrow(ApiError);
  });
});

describe('cancelJob', () => {
  test('sends DELETE and returns updated job', async () => {
    const result = await cancelJob('job-abc-123');
    expect(result.status).toBe('cancelled');
  });
});

describe('retryJob', () => {
  test('sends POST and returns new job', async () => {
    const result = await retryJob('job-abc-123');
    expect(result.status).toBe('pending');
    expect(result.job_id).toBe('job-retry-001');
  });
});
