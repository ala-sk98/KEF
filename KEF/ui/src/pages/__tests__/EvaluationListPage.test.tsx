import { screen, waitFor } from '@testing-library/react';
import { renderWithRouter } from '../../test/renderWithRouter';
import { EvaluationListPage } from '../EvaluationListPage';

describe('EvaluationListPage', () => {
  test('renders heading', () => {
    renderWithRouter(<EvaluationListPage />);
    expect(screen.getByRole('heading', { name: /evaluations/i })).toBeInTheDocument();
  });

  test('lists available evaluation runs', async () => {
    renderWithRouter(<EvaluationListPage />);
    await waitFor(() => {
      expect(screen.getByText('rag_qa_evaluations')).toBeInTheDocument();
    });
  });

  test('each run links to its detail page', async () => {
    renderWithRouter(<EvaluationListPage />);
    await waitFor(() => {
      const links = screen.getAllByRole('link');
      const evalLink = links.find((l) => l.getAttribute('href') === '/evaluations/rag_qa_evaluations');
      expect(evalLink).toBeDefined();
    });
  });
});
