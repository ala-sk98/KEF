import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { RunHeader } from '../RunHeader';
import type { EvaluationRun, MetricsData } from '../../types/evaluation';

function renderRunHeader(runs: EvaluationRun[], selectedRun: string, onRunChange = () => {}) {
  return render(
    <RunHeader
      runs={runs}
      selectedRun={selectedRun}
      onRunChange={onRunChange}
      onExportCSV={() => {}}
    />,
  );
}

/** Minimal MetricsData scaffold used for header-chip visibility tests. */
function makeMetrics(partial: Partial<MetricsData> = {}): MetricsData {
  return {
    overall_performance: {
      total_questions: 10,
      successful_evaluations: 10,
      average_composite_score: 0.8,
      pass_rates: { acceptable_0_7: 0.8, good_0_8: 0.7 },
      ...partial.overall_performance,
    },
    component_metrics: {
      semantic_similarity: 0.9,
      retrieval_map_8: 0.9,
    },
    score_distribution: { excellent: 4, good: 3, acceptable: 2, poor: 1, failing: 0 },
    ...partial,
  } as MetricsData;
}

function renderRunHeaderWithMetrics(metrics: MetricsData, selectedRun = 'r1') {
  return render(
    <RunHeader
      runs={[{ id: selectedRun, label: 'Run', doc_type: 'policy' }]}
      selectedRun={selectedRun}
      onRunChange={() => {}}
      onExportCSV={() => {}}
      metrics={metrics}
    />,
  );
}

describe('RunHeader run-mode badge', () => {
  test('shows uppercased doc_type badge for RAG run', () => {
    const runs: EvaluationRun[] = [{ id: 'r1', label: 'Run 1', doc_type: 'policy' }];
    renderRunHeader(runs, 'r1');
    const badge = screen.getByTestId('run-mode-badge');
    expect(badge).toBeInTheDocument();
    expect(badge).toHaveTextContent('POLICY');
    expect(badge.className).toContain('bg-indigo');
  });

  test('shows uppercased doc_type badge for procedure run', () => {
    const runs: EvaluationRun[] = [{ id: 'r1', label: 'Run 1', doc_type: 'procedure' }];
    renderRunHeader(runs, 'r1');
    const badge = screen.getByTestId('run-mode-badge');
    expect(badge).toHaveTextContent('PROCEDURE');
  });

  test('shows evaluation_mode badge when doc_type missing', () => {
    const runs: EvaluationRun[] = [
      { id: 'r2', label: 'Run 2', evaluation_mode: 'CHAIAgent RAG' },
    ];
    renderRunHeader(runs, 'r2');
    const badge = screen.getByTestId('run-mode-badge');
    expect(badge).toBeInTheDocument();
    expect(badge).toHaveTextContent('CHAIAgent RAG');
    expect(badge.className).toContain('bg-purple');
  });

  test('prefers doc_type over evaluation_mode when both are set', () => {
    const runs: EvaluationRun[] = [
      { id: 'r3', label: 'Run 3', doc_type: 'policy', evaluation_mode: 'CHAIAgent RAG' },
    ];
    renderRunHeader(runs, 'r3');
    const badge = screen.getByTestId('run-mode-badge');
    expect(badge).toHaveTextContent('POLICY');
  });

  test('hides badge when neither doc_type nor evaluation_mode is set', () => {
    const runs: EvaluationRun[] = [{ id: 'r4', label: 'Run 4' }];
    renderRunHeader(runs, 'r4');
    expect(screen.queryByTestId('run-mode-badge')).not.toBeInTheDocument();
  });

  test('hides badge when both doc_type and evaluation_mode are empty strings', () => {
    const runs: EvaluationRun[] = [
      { id: 'r5', label: 'Run 5', doc_type: '', evaluation_mode: '' },
    ];
    renderRunHeader(runs, 'r5');
    expect(screen.queryByTestId('run-mode-badge')).not.toBeInTheDocument();
  });

  test('hides badge when selected run is not in the runs list', () => {
    const runs: EvaluationRun[] = [{ id: 'r1', label: 'Run 1', doc_type: 'policy' }];
    renderRunHeader(runs, 'nonexistent');
    expect(screen.queryByTestId('run-mode-badge')).not.toBeInTheDocument();
  });
});

describe('RunHeader compare-runs picker', () => {
  test('opens popover and switches runs', async () => {
    const user = userEvent.setup();
    const onRunChange = vi.fn();
    const runs: EvaluationRun[] = [
      { id: 'run_alpha', label: 'Run Alpha', doc_type: 'policy' },
      { id: 'run_beta', label: 'Run Beta', doc_type: 'procedure' },
    ];
    renderRunHeader(runs, 'run_alpha', onRunChange);

    await user.click(screen.getByRole('button', { name: /select evaluation run/i }));
    const beta = await screen.findByRole('option', { name: /run_beta/i });
    await user.click(beta);

    expect(onRunChange).toHaveBeenCalledWith('run_beta');
  });

  test('search filters the run list', async () => {
    const user = userEvent.setup();
    const runs: EvaluationRun[] = [
      { id: 'policy_run_1', label: 'Policy 1', doc_type: 'policy' },
      { id: 'procedure_run_1', label: 'Procedure 1', doc_type: 'procedure' },
    ];
    renderRunHeader(runs, 'policy_run_1');

    await user.click(screen.getByRole('button', { name: /select evaluation run/i }));
    const search = screen.getByPlaceholderText(/search runs/i);
    await user.type(search, 'procedure');

    expect(screen.queryByRole('option', { name: /policy_run_1/i })).not.toBeInTheDocument();
    expect(screen.getByRole('option', { name: /procedure_run_1/i })).toBeInTheDocument();
  });
});

/**
 * Keyboard a11y for the combobox-style run picker.
 *
 * The picker is a button (trigger) that opens a popover with a search
 * input plus a listbox of options. Before this work the only way to
 * dismiss it was an outside mouse click, and option navigation required
 * Tabbing through every focusable child. ARIA combobox guidance calls
 * for Escape-to-close, ArrowDown from the input into the listbox, and
 * Up/Down to rove between options.
 */
describe('RunHeader run picker keyboard navigation', () => {
  const runs: EvaluationRun[] = [
    { id: 'run_alpha', label: 'Run Alpha', doc_type: 'policy' },
    { id: 'run_beta', label: 'Run Beta', doc_type: 'procedure' },
    { id: 'run_gamma', label: 'Run Gamma', doc_type: 'policy' },
  ];

  test('Escape from the search input closes the picker and refocuses the trigger', async () => {
    const user = userEvent.setup();
    renderRunHeader(runs, 'run_alpha');

    const trigger = screen.getByRole('button', { name: /select evaluation run/i });
    await user.click(trigger);
    const search = await screen.findByPlaceholderText(/search runs/i);
    expect(search).toHaveFocus();

    await user.keyboard('{Escape}');

    expect(screen.queryByPlaceholderText(/search runs/i)).not.toBeInTheDocument();
    expect(trigger).toHaveFocus();
  });

  test('ArrowDown from the search input moves focus into the listbox', async () => {
    const user = userEvent.setup();
    renderRunHeader(runs, 'run_alpha');

    await user.click(screen.getByRole('button', { name: /select evaluation run/i }));
    await screen.findByPlaceholderText(/search runs/i);

    await user.keyboard('{ArrowDown}');

    const firstOption = screen.getByRole('option', { name: /run_alpha/i });
    expect(firstOption).toHaveFocus();
  });

  test('ArrowDown/ArrowUp on an option rove focus through the list', async () => {
    const user = userEvent.setup();
    renderRunHeader(runs, 'run_alpha');

    await user.click(screen.getByRole('button', { name: /select evaluation run/i }));
    await screen.findByPlaceholderText(/search runs/i);
    await user.keyboard('{ArrowDown}'); // search -> first option

    await user.keyboard('{ArrowDown}'); // first -> second
    expect(screen.getByRole('option', { name: /run_beta/i })).toHaveFocus();

    await user.keyboard('{ArrowDown}'); // second -> third
    expect(screen.getByRole('option', { name: /run_gamma/i })).toHaveFocus();

    await user.keyboard('{ArrowUp}'); // third -> second
    expect(screen.getByRole('option', { name: /run_beta/i })).toHaveFocus();
  });

  test('Escape from an option closes the picker and refocuses the trigger', async () => {
    const user = userEvent.setup();
    renderRunHeader(runs, 'run_alpha');

    const trigger = screen.getByRole('button', { name: /select evaluation run/i });
    await user.click(trigger);
    await screen.findByPlaceholderText(/search runs/i);
    await user.keyboard('{ArrowDown}');

    await user.keyboard('{Escape}');

    expect(screen.queryByPlaceholderText(/search runs/i)).not.toBeInTheDocument();
    expect(trigger).toHaveFocus();
  });
});

describe('RunHeader score-completeness chip', () => {
  test('renders rounded percent when below 100%', () => {
    renderRunHeaderWithMetrics(
      makeMetrics({
        overall_performance: {
          total_questions: 10,
          successful_evaluations: 10,
          average_composite_score: 0.8,
          pass_rates: { acceptable_0_7: 0.8, good_0_8: 0.7 },
          average_score_completeness_percent: 0.78,
          fully_scored_count: 6,
        },
      }),
    );
    const chip = screen.getByTestId('run-header-completeness-chip');
    expect(chip).toHaveTextContent('78%');
    expect(chip.className).toContain('bg-warn-bg');
  });

  test('hides chip when completeness is exactly 1.0 (every row fully scored)', () => {
    renderRunHeaderWithMetrics(
      makeMetrics({
        overall_performance: {
          total_questions: 10,
          successful_evaluations: 10,
          average_composite_score: 0.8,
          pass_rates: { acceptable_0_7: 0.8, good_0_8: 0.7 },
          average_score_completeness_percent: 1.0,
          fully_scored_count: 10,
        },
      }),
    );
    expect(screen.queryByTestId('run-header-completeness-chip')).not.toBeInTheDocument();
  });

  test('hides chip when completeness is null/undefined', () => {
    renderRunHeaderWithMetrics(makeMetrics());
    expect(screen.queryByTestId('run-header-completeness-chip')).not.toBeInTheDocument();
  });
});
