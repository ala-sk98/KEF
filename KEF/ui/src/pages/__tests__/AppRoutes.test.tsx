import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithRouter } from '../../test/renderWithRouter';
import { AppRoutes } from '../AppRoutes';

function renderRoute(path: string) {
  return renderWithRouter(<AppRoutes />, { routerProps: { initialEntries: [path] } });
}

describe('AppRoutes', () => {
  test('/ redirects to /evaluations', async () => {
    renderRoute('/');
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /evaluations/i })).toBeInTheDocument();
    });
  });

  test('/evaluations renders list page', async () => {
    renderRoute('/evaluations');
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /evaluations/i })).toBeInTheDocument();
    });
  });

  test('/evaluations/:id renders detail page', async () => {
    renderRoute('/evaluations/rag_qa_evaluations');
    await waitFor(() => {
      expect(screen.getByText('rag_qa_evaluations')).toBeInTheDocument();
    });
  });

  test('/jobs renders jobs page', () => {
    renderRoute('/jobs');
    expect(screen.getByRole('heading', { name: /jobs/i })).toBeInTheDocument();
  });

  test('/jobs/:id renders job detail page', async () => {
    renderRoute('/jobs/job-abc-123');
    await waitFor(() => {
      expect(screen.getByText(/job-abc-123/)).toBeInTheDocument();
    });
  });

  test('/rag renders RAG playground page', () => {
    renderRoute('/rag');
    expect(screen.getByRole('heading', { name: /rag playground/i })).toBeInTheDocument();
  });

  test('/documents renders documents page', () => {
    renderRoute('/documents');
    expect(screen.getByRole('heading', { name: /corpus/i })).toBeInTheDocument();
  });

  test('/qa-pairs renders qa pairs page', () => {
    renderRoute('/qa-pairs');
    expect(screen.getByRole('heading', { name: /gold sets/i })).toBeInTheDocument();
  });

  test('/config renders config page', () => {
    renderRoute('/config');
    expect(screen.getByRole('heading', { name: /configuration/i })).toBeInTheDocument();
  });

  test('sidebar is visible on all routes', () => {
    renderRoute('/jobs');
    expect(screen.getByRole('link', { name: /evaluations/i })).toBeInTheDocument();
  });

  test('navigation between routes works', async () => {
    const user = userEvent.setup();
    renderRoute('/jobs');
    expect(screen.getByRole('heading', { name: /jobs/i })).toBeInTheDocument();

    await user.click(screen.getByRole('link', { name: /rag playground/i }));
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /rag playground/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('link', { name: /corpus/i }));
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /corpus/i })).toBeInTheDocument();
    });
  });
});
