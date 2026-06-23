import { render, screen, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { server } from '../../test/mocks/server';
import { App } from '../../App';

describe('App', () => {
  test('renders sidebar navigation', async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByRole('link', { name: /evaluations/i })).toBeInTheDocument();
    });
  });

  test('renders evaluation list after data loads', async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /evaluations/i })).toBeInTheDocument();
    });
  });

  test('shows error message when API fails', async () => {
    server.use(
      http.get('/api/v1/artifacts/evaluations', () => HttpResponse.error()),
      http.get('/api/v1/health', () => HttpResponse.error())
    );
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText(/failed to load/i)).toBeInTheDocument();
    });
  });
});
