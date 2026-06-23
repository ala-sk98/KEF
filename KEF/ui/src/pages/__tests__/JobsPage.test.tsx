import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithRouter } from '../../test/renderWithRouter';
import { JobsPage } from '../JobsPage';

describe('JobsPage', () => {
  it('renders page title and New Job button', async () => {
    renderWithRouter(<JobsPage />);
    expect(screen.getByText('Jobs')).toBeInTheDocument();
    expect(screen.getByText('New Job')).toBeInTheDocument();
  });

  it('shows loading state initially', () => {
    renderWithRouter(<JobsPage />);
    expect(screen.getByText('Loading jobs...')).toBeInTheDocument();
  });

  it('renders job rows after loading', async () => {
    renderWithRouter(<JobsPage />);
    await waitFor(() => {
      expect(screen.queryByText('Loading jobs...')).not.toBeInTheDocument();
    });
    expect(screen.getByTestId('job-row-job-001')).toBeInTheDocument();
    expect(screen.getByTestId('job-row-job-002')).toBeInTheDocument();
  });

  it('renders filter dropdowns', async () => {
    renderWithRouter(<JobsPage />);
    expect(screen.getByLabelText('Status')).toBeInTheDocument();
    expect(screen.getByLabelText('Type')).toBeInTheDocument();
  });

  it('opens create modal when New Job clicked', async () => {
    const user = userEvent.setup();
    renderWithRouter(<JobsPage />);
    await user.click(screen.getByText('New Job'));
    expect(screen.getByTestId('create-job-modal')).toBeInTheDocument();
  });

  it('filters by status', async () => {
    const user = userEvent.setup();
    renderWithRouter(<JobsPage />);
    await waitFor(() => {
      expect(screen.queryByText('Loading jobs...')).not.toBeInTheDocument();
    });

    await user.selectOptions(screen.getByLabelText('Status'), 'completed');

    await waitFor(() => {
      expect(screen.queryByText('Loading jobs...')).not.toBeInTheDocument();
    });

    await waitFor(() => {
      expect(screen.getByTestId('job-row-job-003')).toBeInTheDocument();
    });
    expect(screen.queryByTestId('job-row-job-001')).not.toBeInTheDocument();
  });

  it('filters by job type', async () => {
    const user = userEvent.setup();
    renderWithRouter(<JobsPage />);
    await waitFor(() => {
      expect(screen.queryByText('Loading jobs...')).not.toBeInTheDocument();
    });

    await user.selectOptions(screen.getByLabelText('Type'), 'evaluation');

    await waitFor(() => {
      expect(screen.queryByText('Loading jobs...')).not.toBeInTheDocument();
    });

    await waitFor(() => {
      expect(screen.getByTestId('job-row-job-003')).toBeInTheDocument();
    });
    expect(screen.queryByTestId('job-row-job-002')).not.toBeInTheDocument();
  });
});
