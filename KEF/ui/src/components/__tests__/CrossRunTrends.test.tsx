import { render, screen, waitFor } from '@testing-library/react';
import { CrossRunTrends } from '../CrossRunTrends';

describe('CrossRunTrends', () => {
  test('renders retrieval trend lines when retrieval metrics are available', async () => {
    render(<CrossRunTrends currentRunId="rag_qa_evaluations" />);

    await waitFor(() => {
      expect(screen.getByText('Source URL Recall@3')).toBeInTheDocument();
      expect(screen.getByText('Multi-source Coverage@3')).toBeInTheDocument();
    });
  });
});
