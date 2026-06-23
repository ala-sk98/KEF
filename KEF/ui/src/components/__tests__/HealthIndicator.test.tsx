import { render, screen, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { server } from '../../test/mocks/server';
import { HealthIndicator } from '../HealthIndicator';

describe('HealthIndicator', () => {
  test('shows "Connected" when API is healthy', async () => {
    render(<HealthIndicator />);
    await waitFor(() => {
      expect(screen.getByText(/connected/i)).toBeInTheDocument();
    });
  });

  test('shows "Disconnected" when API is unreachable', async () => {
    server.use(http.get('/api/v1/health', () => HttpResponse.error()));
    render(<HealthIndicator />);
    await waitFor(() => {
      expect(screen.getByText(/disconnected/i)).toBeInTheDocument();
    });
  });
});
