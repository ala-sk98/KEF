import { render, screen } from '@testing-library/react';
import { Header } from '../Header';
import { EvaluationRun } from '../../types/evaluation';

function renderHeader(runs: EvaluationRun[], selectedRun: string) {
  return render(
    <Header
      runs={runs}
      selectedRun={selectedRun}
      onRunChange={() => {}}
      onExportCSV={() => {}}
    />
  );
}

describe('Header run-mode badge', () => {
  test('shows uppercased doc_type badge for RAG run', () => {
    const runs: EvaluationRun[] = [
      { id: 'r1', label: 'Run 1', doc_type: 'policy' }
    ];
    renderHeader(runs, 'r1');
    const badge = screen.getByTestId('run-mode-badge');
    expect(badge).toBeInTheDocument();
    expect(badge).toHaveTextContent('POLICY');
    expect(badge.className).toContain('bg-indigo');
  });

  test('shows uppercased doc_type badge for procedure run', () => {
    const runs: EvaluationRun[] = [
      { id: 'r1', label: 'Run 1', doc_type: 'procedure' }
    ];
    renderHeader(runs, 'r1');
    const badge = screen.getByTestId('run-mode-badge');
    expect(badge).toHaveTextContent('PROCEDURE');
  });

  test('shows evaluation_mode badge when doc_type missing', () => {
    const runs: EvaluationRun[] = [
      { id: 'r2', label: 'Run 2', evaluation_mode: 'CHAIAgent RAG' }
    ];
    renderHeader(runs, 'r2');
    const badge = screen.getByTestId('run-mode-badge');
    expect(badge).toBeInTheDocument();
    expect(badge).toHaveTextContent('CHAIAgent RAG');
    expect(badge.className).toContain('bg-purple');
  });

  test('prefers doc_type over evaluation_mode when both are set', () => {
    const runs: EvaluationRun[] = [
      { id: 'r3', label: 'Run 3', doc_type: 'policy', evaluation_mode: 'CHAIAgent RAG' }
    ];
    renderHeader(runs, 'r3');
    const badge = screen.getByTestId('run-mode-badge');
    expect(badge).toHaveTextContent('POLICY');
  });

  test('hides badge when neither doc_type nor evaluation_mode is set', () => {
    const runs: EvaluationRun[] = [{ id: 'r4', label: 'Run 4' }];
    renderHeader(runs, 'r4');
    expect(screen.queryByTestId('run-mode-badge')).not.toBeInTheDocument();
  });

  test('hides badge when both doc_type and evaluation_mode are empty strings', () => {
    const runs: EvaluationRun[] = [
      { id: 'r5', label: 'Run 5', doc_type: '', evaluation_mode: '' }
    ];
    renderHeader(runs, 'r5');
    expect(screen.queryByTestId('run-mode-badge')).not.toBeInTheDocument();
  });

  test('hides badge when selected run is not in the runs list', () => {
    const runs: EvaluationRun[] = [
      { id: 'r1', label: 'Run 1', doc_type: 'policy' }
    ];
    renderHeader(runs, 'nonexistent');
    expect(screen.queryByTestId('run-mode-badge')).not.toBeInTheDocument();
  });
});
