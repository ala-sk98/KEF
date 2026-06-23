import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QAPairsPage as QaPairsPage } from '../QaPairsPage';
import {
  agentGeneratedEvaluationDatasetDetailFixture,
  evaluationDatasetDetailFixture,
  mixedEvaluationDatasetDetailFixture,
  qaFilesFixture,
} from '../../test/fixtures/apiFixtures';
import { renderWithRouter } from '../../test/renderWithRouter';

function renderPage() {
  return renderWithRouter(<QaPairsPage />);
}

describe('QaPairsPage', () => {
  it('renders page title', () => {
    renderPage();
    expect(screen.getByText('Gold Sets')).toBeInTheDocument();
  });

  it('shows loading state initially', () => {
    renderPage();
    expect(screen.getByText(/loading/i)).toBeInTheDocument();
  });

  it('renders file list after loading', async () => {
    renderPage();
    await waitFor(() => {
      expect(screen.getByText(qaFilesFixture.files[0].name)).toBeInTheDocument();
    });
    expect(screen.getByText(qaFilesFixture.files[1].name)).toBeInTheDocument();
  });

  it('shows manual curated datasets as read-only', async () => {
    const user = userEvent.setup();
    renderPage();

    await waitFor(() => {
      expect(screen.getByRole('tab', { name: /manual curated/i })).toBeInTheDocument();
    });
    await user.click(screen.getByRole('tab', { name: /manual curated/i }));
    await user.click(screen.getByText('FAQ Silver Set'));

    await waitFor(() => {
      expect(screen.getByText(evaluationDatasetDetailFixture.rows[0].question)).toBeInTheDocument();
    });
    expect(screen.getByText(/read-only dataset/i)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /add qa pair/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /edit/i })).not.toBeInTheDocument();
  });

  it('shows mixed datasets with row provenance badges', async () => {
    const user = userEvent.setup();
    renderPage();

    await waitFor(() => {
      expect(screen.getByRole('tab', { name: /mixed/i })).toBeInTheDocument();
    });
    await user.click(screen.getByRole('tab', { name: /mixed/i }));
    await user.click(screen.getByText('Combined Baseline'));

    await waitFor(() => {
      expect(screen.getByText(mixedEvaluationDatasetDetailFixture.rows[0].question)).toBeInTheDocument();
    });
    expect(screen.getByText('manual_curated')).toBeInTheDocument();
    expect(screen.getByText('agent_generated')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /add qa pair/i })).not.toBeInTheDocument();
  });

  it('opens a dataset from the dataset query parameter', async () => {
    renderWithRouter(<QaPairsPage />, {
      routerProps: { initialEntries: ['/qa-pairs?dataset=agent_generated%2Fmulti_doc_probe'] },
    });

    await waitFor(() => {
      expect(screen.getByText(agentGeneratedEvaluationDatasetDetailFixture.rows[0].question)).toBeInTheDocument();
    });
    expect(screen.getByText('agent_generated')).toBeInTheDocument();
    expect(screen.getByText('multi_document')).toBeInTheDocument();
  });

  it('shows pair count in file list', async () => {
    renderPage();
    await waitFor(() => {
      expect(screen.getByText(qaFilesFixture.files[0].name)).toBeInTheDocument();
    });
    expect(screen.getByText('3 pairs')).toBeInTheDocument();
    expect(screen.getByText('5 pairs')).toBeInTheDocument();
  });

  it('shows empty state when no file is selected', async () => {
    renderPage();
    await waitFor(() => {
      expect(screen.getByText(qaFilesFixture.files[0].name)).toBeInTheDocument();
    });
    expect(screen.getByText(/select a file/i)).toBeInTheDocument();
  });

  it('shows pairs when a file is selected', async () => {
    const user = userEvent.setup();
    renderPage();
    await waitFor(() => {
      expect(screen.getByText(qaFilesFixture.files[0].name)).toBeInTheDocument();
    });

    await user.click(screen.getByText(qaFilesFixture.files[0].name));

    await waitFor(() => {
      expect(screen.getByText(/standard checked baggage allowance/)).toBeInTheDocument();
    });
  });

  it('shows metadata stats when a file is selected', async () => {
    const user = userEvent.setup();
    renderPage();
    await waitFor(() => {
      expect(screen.getByText(qaFilesFixture.files[0].name)).toBeInTheDocument();
    });

    await user.click(screen.getByText(qaFilesFixture.files[0].name));

    await waitFor(() => {
      expect(screen.getByTestId('qa-metadata')).toBeInTheDocument();
    });
    expect(screen.getByText('air-canada-baggage.pdf')).toBeInTheDocument();
  });

  it('highlights selected file', async () => {
    const user = userEvent.setup();
    renderPage();
    await waitFor(() => {
      expect(screen.getByText(qaFilesFixture.files[0].name)).toBeInTheDocument();
    });

    const fileButton = screen.getByText(qaFilesFixture.files[0].name);
    await user.click(fileButton);

    await waitFor(() => {
      const listItem = fileButton.closest('button');
      expect(listItem?.className).toContain('bg-blue');
    });
  });

  it('shows Add QA Pair button when file is selected', async () => {
    const user = userEvent.setup();
    renderPage();
    await waitFor(() => {
      expect(screen.getByText(qaFilesFixture.files[0].name)).toBeInTheDocument();
    });

    await user.click(screen.getByText(qaFilesFixture.files[0].name));

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /add qa pair/i })).toBeInTheDocument();
    });
  });

  it('opens editor when Add QA Pair is clicked', async () => {
    const user = userEvent.setup();
    renderPage();
    await waitFor(() => {
      expect(screen.getByText(qaFilesFixture.files[0].name)).toBeInTheDocument();
    });

    await user.click(screen.getByText(qaFilesFixture.files[0].name));
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /add qa pair/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /add qa pair/i }));

    expect(screen.getByLabelText(/question/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/answer/i)).toBeInTheDocument();
  });

  it('displays score color coding for pairs', async () => {
    const user = userEvent.setup();
    renderPage();
    await waitFor(() => {
      expect(screen.getByText(qaFilesFixture.files[0].name)).toBeInTheDocument();
    });

    await user.click(screen.getByText(qaFilesFixture.files[0].name));

    await waitFor(() => {
      // High score (0.92) should be green
      const greenBadge = screen.getByText('0.92');
      expect(greenBadge.className).toContain('bg-green-100');

      // Low score (0.45) should be red
      const redBadge = screen.getByText('0.45');
      expect(redBadge.className).toContain('bg-red-100');

      // Mid score (0.72) should be yellow
      const yellowBadge = screen.getByText('0.72');
      expect(yellowBadge.className).toContain('bg-yellow-100');
    });
  });

  it('shows category badge on pairs', async () => {
    const user = userEvent.setup();
    renderPage();
    await waitFor(() => {
      expect(screen.getByText(qaFilesFixture.files[0].name)).toBeInTheDocument();
    });

    await user.click(screen.getByText(qaFilesFixture.files[0].name));

    await waitFor(() => {
      expect(screen.getByText('needs_refinement')).toBeInTheDocument();
    });
  });
});
