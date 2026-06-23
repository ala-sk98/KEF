import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { RagPlaygroundPage } from '../RagPlaygroundPage';
import { renderWithRouter } from '../../test/renderWithRouter';
import { server } from '../../test/mocks/server';

describe('RagPlaygroundPage', () => {
  test('submits a CHAIAgent query and renders retrieved source text', async () => {
    const user = userEvent.setup();
    let requestBody: Record<string, unknown> | null = null;

    server.use(
      http.post('/api/v1/rag/query', async ({ request }) => {
        requestBody = (await request.json()) as Record<string, unknown>;
        return HttpResponse.json({
          query: 'Where do refunds go?',
          answer: 'Refunds go to the original form of payment.',
          context: null,
          retrieved_chunks: [
            {
              rank: 1,
              title: 'Refund policy',
              source_url: 'https://www.aircanada.com/refunds',
              embedding_id: 'emb-1',
              text: 'Refund policy context with the original form of payment rule.',
              total_score: 0.91,
              embedding_score: 0.82,
              keyword_score: 0.71,
            },
          ],
          raw_response: { status: 'ok' },
        });
      }),
    );

    renderWithRouter(<RagPlaygroundPage />);

    await user.type(screen.getByLabelText(/query/i), 'Where do refunds go?');
    await user.click(screen.getByRole('button', { name: /run query/i }));

    await waitFor(() => {
      expect(requestBody).toMatchObject({
        query: 'Where do refunds go?',
        top_k: 8,
        retrieval_mode: 'chunk',
        include_answer: true,
      });
    });
    expect(await screen.findByText('Refunds go to the original form of payment.')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /aircanada.com\/refunds/i })).toHaveAttribute(
      'href',
      'https://www.aircanada.com/refunds',
    );
    expect(screen.getByText('Refund policy context with the original form of payment rule.')).toBeInTheDocument();
  });
});
