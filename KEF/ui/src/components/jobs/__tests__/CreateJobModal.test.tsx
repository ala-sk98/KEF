import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import '@testing-library/jest-dom';
import { http, HttpResponse } from 'msw';
import { server } from '../../../test/mocks/server';
import { configFixture } from '../../../test/fixtures/apiFixtures';
import { renderWithRouter } from '../../../test/renderWithRouter';
import { CreateJobModal } from '../CreateJobModal';

describe('CreateJobModal', () => {
  const onClose = vi.fn();
  const onSubmit = vi.fn().mockResolvedValue({});

  afterEach(() => {
    vi.clearAllMocks();
  });

  it('does not render when open is false', () => {
    renderWithRouter(<CreateJobModal open={false} onClose={onClose} onSubmit={onSubmit} />);
    expect(screen.queryByTestId('create-job-modal')).not.toBeInTheDocument();
  });

  it('renders evaluation fields by default', async () => {
    renderWithRouter(<CreateJobModal open={true} onClose={onClose} onSubmit={onSubmit} />);

    expect(screen.getByText('New Job')).toBeInTheDocument();
    expect(screen.getByLabelText('Job Type')).toHaveValue('evaluation');
    expect(await screen.findByLabelText('Evaluation Dataset')).toHaveValue('manual_curated/faq_silver_set');
    expect(screen.getByLabelText(/Evaluation Name/, { selector: 'input' })).toBeInTheDocument();
    expect(screen.getByLabelText(/Q&A Data Path/, { selector: 'input' })).toBeInTheDocument();
    expect(screen.getByLabelText('Baseline Preset')).toHaveValue('smoke');
    expect(screen.getByLabelText(/Max Questions/)).toHaveValue(1);
    expect(screen.getByLabelText(/RAG Endpoint/, { selector: 'input' })).toBeInTheDocument();
    expect(screen.getByLabelText(/Evaluation Model/, { selector: 'input' })).toBeDisabled();
    expect(screen.getByLabelText('AI judge scoring')).not.toBeChecked();
    expect(screen.getByLabelText('Semantic scoring')).not.toBeChecked();
    await waitFor(() => expect(screen.getByLabelText('Source')).toHaveValue('Air_canada'));
  });

  it('shows qa_generation fields when selected', async () => {
    const user = userEvent.setup();
    renderWithRouter(<CreateJobModal open={true} onClose={onClose} onSubmit={onSubmit} />);

    await user.selectOptions(screen.getByLabelText('Job Type'), 'qa_generation');

    expect(screen.getByLabelText('Corpus Source')).toHaveValue('local_documents');
    expect(screen.getByLabelText(/Documents Path/, { selector: 'input' })).toBeInTheDocument();
    expect(screen.getByLabelText(/Dataset ID/, { selector: 'input' })).toBeInTheDocument();
    expect(screen.getByLabelText('Questions Per Group', { selector: 'input' })).toBeInTheDocument();
    expect(screen.getByLabelText(/Max Files/, { selector: 'input' })).toBeInTheDocument();
    expect(screen.getByLabelText(/Max Groups/, { selector: 'input' })).toBeInTheDocument();
  });

  it('shows the correct description for each job type', async () => {
    const user = userEvent.setup();
    renderWithRouter(<CreateJobModal open={true} onClose={onClose} onSubmit={onSubmit} />);

    const infoButton = () => screen.getByRole('button', { name: /Job type info/i });

    await user.hover(infoButton());
    expect(await screen.findByText(/Run existing Q&A pairs against the configured RAG endpoint/)).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText('Job Type'), 'qa_generation');
    await user.hover(infoButton());
    expect(await screen.findByText(/Generate multi-document Q&A rows from local files/)).toBeInTheDocument();
  });

  it('calls onSubmit with evaluation params', async () => {
    const user = userEvent.setup();
    renderWithRouter(<CreateJobModal open={true} onClose={onClose} onSubmit={onSubmit} />);

    await waitFor(() => expect(screen.getByLabelText('Source')).toHaveValue('Air_canada'));
    await user.type(screen.getByLabelText(/Evaluation Name/, { selector: 'input' }), 'baseline');
    await user.selectOptions(screen.getByLabelText('Baseline Preset'), 'small');
    await user.type(screen.getByLabelText(/RAG Endpoint/, { selector: 'input' }), 'http://localhost:9000');
    await user.click(screen.getByLabelText('AI judge scoring'));
    await user.type(screen.getByLabelText(/Evaluation Model/, { selector: 'input' }), 'gpt-5.5');
    await user.click(screen.getByText('Create Job'));

    await waitFor(() => {
      expect(onSubmit).toHaveBeenCalledWith({
        job_type: 'evaluation',
        params: {
          doc_type: 'air_canada',
          dataset_source: 'manual_curated',
          dataset_id: 'faq_silver_set',
          evaluation_name: 'baseline',
          rag_endpoint: 'http://localhost:9000',
          evaluation_model: 'gpt-5.5',
          max_questions: 25,
          enable_semantic_evaluation: false,
          enable_llm_judge: true,
          enable_retrieval_metrics: true,
        },
      });
      expect(onClose).toHaveBeenCalled();
    });
  });

  it('submits mixed evaluation datasets', async () => {
    const user = userEvent.setup();
    renderWithRouter(<CreateJobModal open={true} onClose={onClose} onSubmit={onSubmit} />);

    await screen.findByLabelText('Evaluation Dataset');
    expect(screen.getByRole('group', { name: 'Mixed' })).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText('Evaluation Dataset'), 'mixed/combined_baseline');
    await user.click(screen.getByText('Create Job'));

    await waitFor(() => {
      expect(onSubmit).toHaveBeenCalledWith({
        job_type: 'evaluation',
        params: {
          doc_type: 'air_canada',
          dataset_source: 'mixed',
          dataset_id: 'combined_baseline',
          max_questions: 1,
          enable_semantic_evaluation: false,
          enable_llm_judge: false,
          enable_retrieval_metrics: true,
        },
      });
    });
  });

  it('submits full evaluation preset without a max_questions cap', async () => {
    const user = userEvent.setup();
    renderWithRouter(<CreateJobModal open={true} onClose={onClose} onSubmit={onSubmit} />);

    await screen.findByLabelText('Evaluation Dataset');
    await user.selectOptions(screen.getByLabelText('Baseline Preset'), 'full');
    await user.click(screen.getByText('Create Job'));

    await waitFor(() => {
      expect(onSubmit).toHaveBeenCalledWith({
        job_type: 'evaluation',
        params: {
          doc_type: 'air_canada',
          dataset_source: 'manual_curated',
          dataset_id: 'faq_silver_set',
          enable_semantic_evaluation: false,
          enable_llm_judge: false,
          enable_retrieval_metrics: true,
        },
      });
    });
  });

  it('submits a fallback Q&A path when no evaluation dataset is selected', async () => {
    const user = userEvent.setup();
    renderWithRouter(<CreateJobModal open={true} onClose={onClose} onSubmit={onSubmit} />);

    await screen.findByLabelText('Evaluation Dataset');
    await user.selectOptions(screen.getByLabelText('Evaluation Dataset'), '');
    await user.clear(screen.getByLabelText(/Max Questions/));
    await user.type(screen.getByLabelText(/Max Questions/), '3');
    await user.type(screen.getByLabelText(/Q&A Data Path/, { selector: 'input' }), 'generated_qa/air_canada');
    await user.click(screen.getByText('Create Job'));

    await waitFor(() => {
      expect(onSubmit).toHaveBeenCalledWith({
        job_type: 'evaluation',
        params: {
          doc_type: 'air_canada',
          qa_data_path: 'generated_qa/air_canada',
          max_questions: 3,
          enable_semantic_evaluation: false,
          enable_llm_judge: false,
          enable_retrieval_metrics: true,
        },
      });
    });
  });

  it('calls onSubmit with qa_generation params', async () => {
    const user = userEvent.setup();
    renderWithRouter(<CreateJobModal open={true} onClose={onClose} onSubmit={onSubmit} />);

    await waitFor(() => expect(screen.getByLabelText('Source')).toHaveValue('Air_canada'));
    await user.selectOptions(screen.getByLabelText('Job Type'), 'qa_generation');
    await user.clear(screen.getByLabelText('Questions Per Group', { selector: 'input' }));
    await user.type(screen.getByLabelText('Questions Per Group', { selector: 'input' }), '5');
    await user.type(screen.getByLabelText(/Documents Path/, { selector: 'input' }), 'data/documents/air_canada');
    await user.type(screen.getByLabelText(/Dataset ID/, { selector: 'input' }), 'multi_doc_probe');
    await user.type(screen.getByLabelText(/Max Files/, { selector: 'input' }), '12');
    await user.type(screen.getByLabelText(/Max Groups/, { selector: 'input' }), '4');
    await user.click(screen.getByText('Create Job'));

    await waitFor(() => {
      expect(onSubmit).toHaveBeenCalledWith({
        job_type: 'qa_generation',
        params: {
          doc_type: 'air_canada',
          questions_per_doc: 5,
          documents_path: 'data/documents/air_canada',
          dataset_id: 'multi_doc_probe',
          max_files: 12,
          max_groups: 4,
        },
      });
    });
  });

  it('submits qa_generation with configured Postgres corpus source', async () => {
    const user = userEvent.setup();
    renderWithRouter(<CreateJobModal open={true} onClose={onClose} onSubmit={onSubmit} />);

    await waitFor(() => expect(screen.getByLabelText('Source')).toHaveValue('Air_canada'));
    await user.selectOptions(screen.getByLabelText('Job Type'), 'qa_generation');
    await waitFor(() =>
      expect(screen.getByRole('option', { name: /configured postgres corpus/i })).not.toBeDisabled(),
    );
    await user.selectOptions(screen.getByLabelText('Corpus Source'), 'postgres');
    await user.type(screen.getByLabelText(/Export Path/, { selector: 'input' }), 'data/corpus_exports/air_canada/probe');
    await user.click(screen.getByText('Create Job'));

    await waitFor(() => {
      expect(onSubmit).toHaveBeenCalledWith({
        job_type: 'qa_generation',
        params: {
          doc_type: 'air_canada',
          questions_per_doc: 10,
          corpus_source: 'postgres',
          documents_path: 'data/corpus_exports/air_canada/probe',
        },
      });
    });
  });

  it('disables Postgres corpus generation when corpus DSN is not configured', async () => {
    const user = userEvent.setup();
    server.use(
      http.get('/api/v1/config', () =>
        HttpResponse.json({
          ...configFixture,
          corpus: { RAG_CORPUS_DATABASE_URL_CONFIGURED: false, RAG_CORPUS_TABLE: 'embeddings' },
        }),
      ),
    );
    renderWithRouter(<CreateJobModal open={true} onClose={onClose} onSubmit={onSubmit} />);

    await user.selectOptions(screen.getByLabelText('Job Type'), 'qa_generation');

    expect(await screen.findByText('RAG_CORPUS_DATABASE_URL is not configured.')).toBeInTheDocument();
    expect(screen.getByRole('option', { name: /configured postgres corpus/i })).toBeDisabled();
  });

  it('shows error message on submit failure', async () => {
    const user = userEvent.setup();
    const failSubmit = vi.fn().mockRejectedValue(new Error('Server error'));
    renderWithRouter(<CreateJobModal open={true} onClose={onClose} onSubmit={failSubmit} />);

    await waitFor(() => expect(screen.getByLabelText('Source')).toHaveValue('Air_canada'));
    await user.click(screen.getByText('Create Job'));

    expect(await screen.findByText('Server error')).toBeInTheDocument();
  });
});
