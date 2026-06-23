import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithRouter } from '../../../test/renderWithRouter';
import { JobsTable } from '../JobsTable';
import type { Job } from '../../../types/jobs';

const pendingJob: Job = {
  job_id: 'job-001',
  job_type: 'evaluation',
  status: 'pending',
  params: {},
  created_at: '2026-03-10T12:00:00Z',
  started_at: null,
  completed_at: null,
  progress: 0,
  progress_message: null,
  result: null,
  error: null,
  pipeline_run_id: null,
  pipeline_step: null,
};

const runningJob: Job = {
  ...pendingJob,
  job_id: 'job-002',
  job_type: 'qa_generation',
  status: 'running',
  progress: 0.45,
};

const failedJob: Job = {
  ...pendingJob,
  job_id: 'job-003',
  job_type: 'evaluation',
  status: 'failed',
  error: 'Connection refused',
};

const completedJob: Job = {
  ...pendingJob,
  job_id: 'job-004',
  status: 'completed',
  progress: 100,
};

describe('JobsTable', () => {
  const onCancel = vi.fn();
  const onRetry = vi.fn();

  afterEach(() => {
    vi.clearAllMocks();
  });

  it('shows empty message when no jobs', () => {
    renderWithRouter(<JobsTable jobs={[]} onCancel={onCancel} onRetry={onRetry} />);
    expect(screen.getByText('No jobs found.')).toBeInTheDocument();
  });

  it('renders rows for each job', () => {
    renderWithRouter(<JobsTable jobs={[pendingJob, runningJob]} onCancel={onCancel} onRetry={onRetry} />);
    expect(screen.getByTestId('job-row-job-001')).toBeInTheDocument();
    expect(screen.getByTestId('job-row-job-002')).toBeInTheDocument();
  });

  it('displays status badges with correct text', () => {
    renderWithRouter(<JobsTable jobs={[pendingJob, failedJob]} onCancel={onCancel} onRetry={onRetry} />);
    expect(screen.getByTestId('status-badge-job-001')).toHaveTextContent('pending');
    expect(screen.getByTestId('status-badge-job-003')).toHaveTextContent('failed');
  });

  it('shows progress bar for running jobs', () => {
    renderWithRouter(<JobsTable jobs={[runningJob]} onCancel={onCancel} onRetry={onRetry} />);
    const bar = screen.getByTestId('progress-bar-job-002');
    expect(bar).toHaveStyle({ width: '45%' });
  });

  it('shows cancel button for pending and running jobs', () => {
    renderWithRouter(
      <JobsTable jobs={[pendingJob, runningJob, completedJob]} onCancel={onCancel} onRetry={onRetry} />,
    );
    expect(screen.getByLabelText('Cancel job job-001')).toBeInTheDocument();
    expect(screen.getByLabelText('Cancel job job-002')).toBeInTheDocument();
    expect(screen.queryByLabelText('Cancel job job-004')).not.toBeInTheDocument();
  });

  it('shows retry button only for failed jobs', () => {
    renderWithRouter(
      <JobsTable jobs={[pendingJob, failedJob, completedJob]} onCancel={onCancel} onRetry={onRetry} />,
    );
    expect(screen.getByLabelText('Retry job job-003')).toBeInTheDocument();
    expect(screen.queryByLabelText('Retry job job-001')).not.toBeInTheDocument();
  });

  it('calls onCancel when cancel button clicked and confirmed', async () => {
    const user = userEvent.setup();
    const confirmSpy = vi.spyOn(window, 'confirm').mockReturnValue(true);
    renderWithRouter(<JobsTable jobs={[pendingJob]} onCancel={onCancel} onRetry={onRetry} />);
    await user.click(screen.getByLabelText('Cancel job job-001'));
    expect(onCancel).toHaveBeenCalledWith('job-001');
    confirmSpy.mockRestore();
  });

  it('does not call onCancel when confirm is dismissed', async () => {
    const user = userEvent.setup();
    const confirmSpy = vi.spyOn(window, 'confirm').mockReturnValue(false);
    renderWithRouter(<JobsTable jobs={[pendingJob]} onCancel={onCancel} onRetry={onRetry} />);
    await user.click(screen.getByLabelText('Cancel job job-001'));
    expect(onCancel).not.toHaveBeenCalled();
    confirmSpy.mockRestore();
  });

  it('calls onRetry when retry button clicked', async () => {
    const user = userEvent.setup();
    renderWithRouter(<JobsTable jobs={[failedJob]} onCancel={onCancel} onRetry={onRetry} />);
    await user.click(screen.getByLabelText('Retry job job-003'));
    expect(onRetry).toHaveBeenCalledWith('job-003');
  });

  it('renders job id as link to detail page', () => {
    renderWithRouter(<JobsTable jobs={[pendingJob]} onCancel={onCancel} onRetry={onRetry} />);
    const link = screen.getByText('job-001');
    expect(link.closest('a')).toHaveAttribute('href', '/jobs/job-001');
  });

  it('H-13: displays progress scaled from 0-1 to percentage', () => {
    const halfDoneJob: Job = {
      ...pendingJob,
      job_id: 'job-half',
      status: 'running',
      progress: 0.5,
    };
    renderWithRouter(<JobsTable jobs={[halfDoneJob]} onCancel={onCancel} onRetry={onRetry} />);
    const bar = screen.getByTestId('progress-bar-job-half');
    expect(bar).toHaveStyle({ width: '50%' });
    expect(screen.getByText('50%')).toBeInTheDocument();
  });
});
