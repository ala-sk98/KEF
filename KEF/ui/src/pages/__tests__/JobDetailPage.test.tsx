import { screen, waitFor } from '@testing-library/react';
import { render } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { http, HttpResponse } from 'msw';
import { server } from '../../test/mocks/server';
import { JobDetailPage } from '../JobDetailPage';
import { completedJobFixture, failedJobFixture } from '../../test/fixtures/apiFixtures';
import type { ApiJobResponse } from '../../api/types';

function renderJobDetailPage(jobId = 'job-abc-123') {
  return render(
    <MemoryRouter initialEntries={[`/jobs/${jobId}`]}>
      <Routes>
        <Route path="/jobs/:id" element={<JobDetailPage />} />
        <Route path="/jobs" element={<div>Jobs List</div>} />
      </Routes>
    </MemoryRouter>
  );
}

describe('JobDetailPage', () => {
  test('shows loading state initially', () => {
    renderJobDetailPage();
    expect(screen.getByText(/loading/i)).toBeInTheDocument();
  });

  test('renders job details after loading', async () => {
    renderJobDetailPage();
    await waitFor(() => {
      expect(screen.getByText('job-abc-123')).toBeInTheDocument();
    });
    expect(screen.getByText(/qa_generation/i)).toBeInTheDocument();
    expect(screen.getByText(/running/i)).toBeInTheDocument();
  });

  test('renders back link to jobs list', async () => {
    renderJobDetailPage();
    await waitFor(() => {
      expect(screen.getByText('job-abc-123')).toBeInTheDocument();
    });
    const backLink = screen.getByRole('link', { name: /back to jobs/i });
    expect(backLink).toHaveAttribute('href', '/jobs');
  });

  test('shows progress bar when job is running', async () => {
    renderJobDetailPage();
    await waitFor(() => {
      expect(screen.getByText('job-abc-123')).toBeInTheDocument();
    });
    expect(screen.getByText(/45%/)).toBeInTheDocument();
    expect(screen.getByText(/processing document 5 of 11/i)).toBeInTheDocument();
  });

  test('shows cancel button for running job', async () => {
    renderJobDetailPage();
    await waitFor(() => {
      expect(screen.getByText('job-abc-123')).toBeInTheDocument();
    });
    expect(screen.getByRole('button', { name: /cancel/i })).toBeInTheDocument();
  });

  test('shows results section for completed job', async () => {
    server.use(
      http.get('/api/v1/jobs/:id', () => HttpResponse.json(completedJobFixture))
    );
    renderJobDetailPage('job-def-456');
    await waitFor(() => {
      expect(screen.getByText('job-def-456')).toBeInTheDocument();
    });
    expect(screen.getByText(/results/i)).toBeInTheDocument();
    expect(screen.getByText(/total_evaluated/)).toBeInTheDocument();
  });

  test('links completed QA generation jobs to generated dataset', async () => {
    const generatedJob: ApiJobResponse = {
      ...completedJobFixture,
      job_id: 'job-generated-001',
      job_type: 'qa_generation',
      result: {
        dataset_source: 'agent_generated',
        dataset_id: 'multi_doc_probe',
        question_count: 3,
      },
    };
    server.use(http.get('/api/v1/jobs/:id', () => HttpResponse.json(generatedJob)));

    renderJobDetailPage('job-generated-001');

    await waitFor(() => {
      expect(screen.getByText('job-generated-001')).toBeInTheDocument();
    });
    expect(screen.getByText('Generated Dataset')).toBeInTheDocument();
    expect(screen.getByText(/agent_generated\/multi_doc_probe/)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /view in gold sets/i })).toHaveAttribute(
      'href',
      '/qa-pairs?dataset=agent_generated%2Fmulti_doc_probe',
    );
  });

  test('shows error section for failed job', async () => {
    server.use(
      http.get('/api/v1/jobs/:id', () => HttpResponse.json(failedJobFixture))
    );
    renderJobDetailPage('job-ghi-789');
    await waitFor(() => {
      expect(screen.getByText('job-ghi-789')).toBeInTheDocument();
    });
    expect(screen.getByText(/connection timeout after 3 retries/i)).toBeInTheDocument();
  });

  test('shows retry button for failed job', async () => {
    server.use(
      http.get('/api/v1/jobs/:id', () => HttpResponse.json(failedJobFixture))
    );
    renderJobDetailPage('job-ghi-789');
    await waitFor(() => {
      expect(screen.getByText('job-ghi-789')).toBeInTheDocument();
    });
    expect(screen.getByRole('button', { name: /retry/i })).toBeInTheDocument();
  });

  test('displays params as formatted JSON', async () => {
    renderJobDetailPage();
    await waitFor(() => {
      expect(screen.getByText('job-abc-123')).toBeInTheDocument();
    });
    expect(screen.getByText(/documents_path/)).toBeInTheDocument();
  });

  test('shows error state when API fails', async () => {
    server.use(
      http.get('/api/v1/jobs/:id', () => HttpResponse.json({ error: 'not found' }, { status: 404 }))
    );
    renderJobDetailPage('bad-id');
    await waitFor(() => {
      expect(screen.getByText(/error/i)).toBeInTheDocument();
    });
  });

  test('displays timestamps', async () => {
    renderJobDetailPage();
    await waitFor(() => {
      expect(screen.getByText('job-abc-123')).toBeInTheDocument();
    });
    expect(screen.getByText(/created/i)).toBeInTheDocument();
    expect(screen.getByText(/started/i)).toBeInTheDocument();
  });
});
