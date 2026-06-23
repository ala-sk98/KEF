import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { describe, it, expect } from 'vitest';
import { http, HttpResponse } from 'msw';
import { server } from '../../test/mocks/server';
import { ConfigPage } from '../ConfigPage';

function renderPage() {
  return render(
    <MemoryRouter>
      <ConfigPage />
    </MemoryRouter>,
  );
}

describe('ConfigPage', () => {
  it('renders page title', async () => {
    renderPage();
    expect(screen.getByText('Configuration')).toBeInTheDocument();
  });

  it('shows loading state initially', () => {
    renderPage();
    expect(screen.getByText(/loading/i)).toBeInTheDocument();
  });

  it('renders Models section with config values', async () => {
    renderPage();
    await waitFor(() => {
      expect(screen.getAllByDisplayValue('gpt-5.5').length).toBeGreaterThanOrEqual(1);
    });
    expect(screen.getByDisplayValue('local-tfidf')).toBeInTheDocument();
    expect(screen.getByText('OpenAI reasoning effort')).toBeInTheDocument();
    expect(screen.getByDisplayValue('xhigh')).toBeInTheDocument();
    expect(screen.getByText('Judge output budget')).toBeInTheDocument();
    expect(screen.getByDisplayValue('16384')).toBeInTheDocument();
  });

  it('renders Batch Settings section with numeric values', async () => {
    renderPage();
    await waitFor(() => {
      expect(screen.getAllByDisplayValue('5').length).toBeGreaterThanOrEqual(1);
    });
    expect(screen.getByDisplayValue('3')).toBeInTheDocument();
    expect(screen.getByDisplayValue('10')).toBeInTheDocument();
  });

  it('renders Concurrency Limits section', async () => {
    renderPage();
    await waitFor(() => {
      expect(screen.getByText('Concurrency Limits')).toBeInTheDocument();
    });
    expect(screen.getByText('qa_generation')).toBeInTheDocument();
    expect(screen.getByText('evaluation')).toBeInTheDocument();
  });

  it('renders corpus readiness from config', async () => {
    renderPage();
    await waitFor(() => {
      expect(screen.getByText('Corpus Connection')).toBeInTheDocument();
    });
    expect(screen.getByText('Configured')).toBeInTheDocument();
    expect(screen.getByText('embeddings')).toBeInTheDocument();
  });

  it('shows unconfigured corpus state', async () => {
    server.use(
      http.get('/api/v1/config', () =>
        HttpResponse.json({
          models: {
            DEFAULT_MODEL: 'gpt-5.5',
            DEFAULT_EMBEDDING_MODEL: 'local-tfidf',
          },
          batch: { EVALUATION_BATCH_SIZE: 3 },
          concurrency: { MAX_CONCURRENT_QA_GENERATION: 1 },
          corpus: {
            RAG_CORPUS_DATABASE_URL_CONFIGURED: false,
            RAG_CORPUS_TABLE: 'embeddings',
          },
        }),
      ),
    );
    renderPage();

    expect(await screen.findByText('Not configured')).toBeInTheDocument();
  });

  it('shows error banner when config fetch fails', async () => {
    server.use(
      http.get('/api/v1/config', () => {
        return new HttpResponse(null, { status: 500 });
      }),
    );
    renderPage();
    await waitFor(() => {
      expect(screen.getByText(/failed to load/i)).toBeInTheDocument();
    });
  });

  it('saves model config and shows success banner', async () => {
    const user = userEvent.setup();
    renderPage();

    await waitFor(() => {
      expect(screen.getByDisplayValue('local-tfidf')).toBeInTheDocument();
    });

    // Dirty a model field first — Save is gated on dirtyCount > 0
    const modelInput = screen.getByDisplayValue('local-tfidf') as HTMLInputElement;
    await user.clear(modelInput);
    await user.type(modelInput, 'local-tfidf-v2');

    const saveButtons = screen.getAllByRole('button', { name: /save/i });
    await user.click(saveButtons[0]);

    await waitFor(() => {
      expect(screen.getByText(/saved/i)).toBeInTheDocument();
    });
  });

  it('disables Save when no fields are dirty', async () => {
    renderPage();
    await waitFor(() => {
      expect(screen.getByDisplayValue('local-tfidf')).toBeInTheDocument();
    });
    // The footer Save button is the one matched by /save/i with no "change(s)" suffix
    const saveButtons = screen.getAllByRole('button', { name: /save/i });
    const footerSave = saveButtons.find((b) => b.textContent?.trim() === 'Save');
    expect(footerSave).toBeDefined();
    expect(footerSave).toBeDisabled();
  });

  it('does not POST model+batch payload when only concurrency is dirty', async () => {
    // Register an override that fails the test if the model+batch endpoint is hit.
    let modelBatchHits = 0;
    server.use(
      http.put('/api/v1/config', async () => {
        modelBatchHits += 1;
        return new HttpResponse(null, { status: 500 });
      }),
    );

    const user = userEvent.setup();
    renderPage();

    await waitFor(() => {
      expect(screen.getByText('qa_generation')).toBeInTheDocument();
    });

    // Dirty concurrency only — first '+' button bumps qa_generation.
    const plusButtons = screen.getAllByRole('button', { name: '+' });
    await user.click(plusButtons[0]);

    const saveButtons = screen.getAllByRole('button', { name: /save/i });
    const footerSave = saveButtons.find((b) => /^Save( \d+ change)?/.test(b.textContent?.trim() ?? ''));
    expect(footerSave).toBeDefined();
    await user.click(footerSave!);

    await waitFor(() => {
      expect(screen.getByText(/saved/i)).toBeInTheDocument();
    });

    expect(modelBatchHits).toBe(0);
  });

  it('shows error banner when save fails', async () => {
    server.use(
      http.put('/api/v1/config', () => {
        return new HttpResponse(null, { status: 500 });
      }),
    );
    const user = userEvent.setup();
    renderPage();

    await waitFor(() => {
      expect(screen.getByDisplayValue('local-tfidf')).toBeInTheDocument();
    });

    // Dirty a model field so Save is enabled and the PUT actually fires.
    const modelInput = screen.getByDisplayValue('local-tfidf') as HTMLInputElement;
    await user.clear(modelInput);
    await user.type(modelInput, 'local-tfidf-v2');

    const saveButtons = screen.getAllByRole('button', { name: /save/i });
    await user.click(saveButtons[0]);

    await waitFor(() => {
      expect(screen.getByText(/failed to save/i)).toBeInTheDocument();
    });
  });

  it('renders concurrency stepper buttons', async () => {
    renderPage();
    await waitFor(() => {
      expect(screen.getByText('qa_generation')).toBeInTheDocument();
    });
    const plusButtons = screen.getAllByRole('button', { name: '+' });
    const minusButtons = screen.getAllByRole('button', { name: '-' });
    expect(plusButtons.length).toBeGreaterThanOrEqual(2);
    expect(minusButtons.length).toBeGreaterThanOrEqual(2);
  });

  it('increments concurrency limit on + click', async () => {
    const user = userEvent.setup();
    renderPage();

    await waitFor(() => {
      expect(screen.getByText('qa_generation')).toBeInTheDocument();
    });

    const plusButtons = screen.getAllByRole('button', { name: '+' });
    await user.click(plusButtons[0]);

    await waitFor(() => {
      const row = screen.getByText('qa_generation').closest('div');
      expect(row?.textContent).toContain('2');
    });
  });

});
