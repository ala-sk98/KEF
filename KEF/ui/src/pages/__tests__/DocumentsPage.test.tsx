import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { server } from '../../test/mocks/server';
import { renderWithRouter } from '../../test/renderWithRouter';
import { DocumentsPage } from '../DocumentsPage';

describe('DocumentsPage', () => {
  test('renders page title', () => {
    renderWithRouter(<DocumentsPage />);
    expect(screen.getByRole('heading', { name: /corpus/i })).toBeInTheDocument();
  });

  test('renders Air Canada corpus tab', async () => {
    renderWithRouter(<DocumentsPage />);
    await waitFor(() => {
      expect(screen.getByRole('tab', { name: /air canada/i })).toBeInTheDocument();
    });
  });

  test('Air Canada tab is active by default', async () => {
    renderWithRouter(<DocumentsPage />);
    const tab = await screen.findByRole('tab', { name: /air canada/i });
    expect(tab).toHaveAttribute('aria-selected', 'true');
  });

  test('displays file list after loading', async () => {
    renderWithRouter(<DocumentsPage />);
    await waitFor(() => {
      expect(screen.getByText('baggage_policy.pdf')).toBeInTheDocument();
    });
    expect(screen.getByText('change_booking.html')).toBeInTheDocument();
    expect(screen.queryByText(/corpus_exports\/air_canada\/postgres-qa-job/)).not.toBeInTheDocument();
  });

  test('shows loading state', () => {
    renderWithRouter(<DocumentsPage />);
    expect(screen.getByText(/loading/i)).toBeInTheDocument();
  });

  test('shows empty state when no documents', async () => {
    server.use(http.get('/api/v1/artifacts/documents', () => HttpResponse.json({ files: [] })));
    renderWithRouter(<DocumentsPage />);
    await waitFor(() => {
      expect(screen.getByText(/no documents found/i)).toBeInTheDocument();
    });
  });

  test('shows error state on failure', async () => {
    server.use(
      http.get('/api/v1/artifacts/documents', () =>
        HttpResponse.json({ detail: 'Server error' }, { status: 500 }),
      ),
    );
    renderWithRouter(<DocumentsPage />);
    await waitFor(() => {
      expect(screen.getByRole('alert')).toBeInTheDocument();
    });
  });

  test('shows placeholder when no document is selected', async () => {
    renderWithRouter(<DocumentsPage />);
    await screen.findByText('baggage_policy.pdf');
    expect(screen.getByText(/select a document to preview/i)).toBeInTheDocument();
  });

  test('clicking a document shows preview iframe', async () => {
    const user = userEvent.setup();
    renderWithRouter(<DocumentsPage />);

    await user.click(await screen.findByText('baggage_policy.pdf'));

    const iframe = screen.getByTitle('Document preview');
    expect(iframe).toBeInTheDocument();
    expect(iframe).toHaveAttribute(
      'src',
      '/api/v1/artifacts/documents/air_canada/baggage_policy.pdf',
    );
  });

  test('clicking a different document updates the preview', async () => {
    const user = userEvent.setup();
    renderWithRouter(<DocumentsPage />);

    await user.click(await screen.findByText('baggage_policy.pdf'));
    expect(screen.getByTitle('Document preview')).toHaveAttribute(
      'src',
      '/api/v1/artifacts/documents/air_canada/baggage_policy.pdf',
    );

    await user.click(screen.getByText('change_booking.html'));
    expect(screen.getByTitle('Document preview')).toHaveAttribute(
      'src',
      '/api/v1/artifacts/documents/air_canada/change_booking.html',
    );
  });

  test('browses generated corpus exports as read-only files', async () => {
    const user = userEvent.setup();
    renderWithRouter(<DocumentsPage />);

    await user.click(screen.getByRole('button', { name: /corpus exports/i }));
    await screen.findByRole('tab', { name: /air canada/i });

    expect(await screen.findByText(/corpus_exports\/air_canada\/postgres-qa-job/)).toBeInTheDocument();
    await user.click(screen.getByText('0001_refunds_25e08b7f.txt'));

    expect(screen.getByTitle('Document preview')).toHaveAttribute(
      'src',
      '/api/v1/artifacts/corpus-exports/air_canada/postgres-qa-job/0001_refunds_25e08b7f.txt',
    );
    expect(screen.queryByText(/delete all/i)).not.toBeInTheDocument();
  });

  test('shows no document types message when types list is empty', async () => {
    server.use(http.get('/api/v1/artifacts/documents/types', () => HttpResponse.json({ types: [] })));
    renderWithRouter(<DocumentsPage />);
    await waitFor(() => {
      expect(screen.getByText(/no document types found/i)).toBeInTheDocument();
    });
  });

  test('renders dynamic tabs from API', async () => {
    server.use(
      http.get('/api/v1/artifacts/documents/types', () =>
        HttpResponse.json({ types: ['air_canada', 'agent_generated'] }),
      ),
    );
    renderWithRouter(<DocumentsPage />);
    await waitFor(() => {
      expect(screen.getByRole('tab', { name: /air canada/i })).toBeInTheDocument();
    });
    expect(screen.getByRole('tab', { name: /agent generated/i })).toBeInTheDocument();
  });
});
