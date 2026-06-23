import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QaPairRow } from '../QaPairRow';
import type { QaPair } from '../../../types/qaPairs';

const highScorePair: QaPair = {
  index: 0,
  question: 'When does online check-in open?',
  answer: 'Online check-in opens 24 hours before departure.',
  quality_score: 0.92,
};

const lowScorePair: QaPair = {
  index: 1,
  question: 'Can I bring a carry-on bag?',
  answer: 'Carry-on rules depend on fare and itinerary.',
  quality_score: 0.35,
};

const midScorePair: QaPair = {
  index: 2,
  question: 'Can I change my ticket?',
  answer: 'Eligible tickets can be changed subject to fare rules.',
  quality_score: 0.65,
};

const noScorePair: QaPair = {
  index: 3,
  question: 'Is same-day standby available?',
  answer: 'Availability depends on fare rules.',
};

describe('QaPairRow', () => {
  const onEdit = vi.fn();
  const onDelete = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders question and answer text', () => {
    render(<QaPairRow pair={highScorePair} onEdit={onEdit} onDelete={onDelete} />);
    expect(screen.getByText(/When does online check-in open/)).toBeInTheDocument();
    expect(screen.getByText(/opens 24 hours before departure/)).toBeInTheDocument();
  });

  it('shows green color for high quality score', () => {
    render(<QaPairRow pair={highScorePair} onEdit={onEdit} onDelete={onDelete} />);
    const badge = screen.getByText('0.92');
    expect(badge.className).toContain('bg-green-100');
    expect(badge.className).toContain('text-green-800');
  });

  it('shows red color for low quality score', () => {
    render(<QaPairRow pair={lowScorePair} onEdit={onEdit} onDelete={onDelete} />);
    const badge = screen.getByText('0.35');
    expect(badge.className).toContain('bg-red-100');
    expect(badge.className).toContain('text-red-800');
  });

  it('shows yellow color for mid quality score', () => {
    render(<QaPairRow pair={midScorePair} onEdit={onEdit} onDelete={onDelete} />);
    const badge = screen.getByText('0.65');
    expect(badge.className).toContain('bg-yellow-100');
    expect(badge.className).toContain('text-yellow-800');
  });

  it('does not show score badge when quality_score is undefined', () => {
    render(<QaPairRow pair={noScorePair} onEdit={onEdit} onDelete={onDelete} />);
    expect(screen.queryByTestId('quality-score')).not.toBeInTheDocument();
  });

  it('shows all expected sources as row badges', () => {
    render(
      <QaPairRow
        pair={{
          ...noScorePair,
          expected_sources: [
            'https://www.aircanada.com/refunds',
            'https://www.aircanada.com/credits',
          ],
        }}
        onEdit={onEdit}
        onDelete={onDelete}
      />,
    );

    expect(screen.getByRole('link', { name: /refunds/i })).toHaveAttribute(
      'href',
      'https://www.aircanada.com/refunds',
    );
    expect(screen.getByRole('link', { name: /credits/i })).toHaveAttribute(
      'href',
      'https://www.aircanada.com/credits',
    );
  });

  it('shows provenance and generation metadata badges', () => {
    render(
      <QaPairRow
        pair={{
          ...noScorePair,
          provenance: { source_row_number: 42 },
          metadata: { question_type: 'multi_document', difficulty: 'hard' },
        }}
        onEdit={onEdit}
        onDelete={onDelete}
      />,
    );

    expect(screen.getByText('row 42')).toBeInTheDocument();
    expect(screen.getByText('multi_document')).toBeInTheDocument();
    expect(screen.getByText('hard')).toBeInTheDocument();
  });

  it('expands to show full content on click', async () => {
    const user = userEvent.setup();
    const longAnswer = 'A'.repeat(300);
    const pair: QaPair = { index: 0, question: 'Q?', answer: longAnswer };
    render(<QaPairRow pair={pair} onEdit={onEdit} onDelete={onDelete} />);

    // Click to expand
    await user.click(screen.getByRole('button', { name: /expand/i }));
    expect(screen.getByText(longAnswer)).toBeInTheDocument();
  });

  it('calls onEdit when edit button is clicked', async () => {
    const user = userEvent.setup();
    render(<QaPairRow pair={highScorePair} onEdit={onEdit} onDelete={onDelete} />);
    await user.click(screen.getByRole('button', { name: /edit/i }));
    expect(onEdit).toHaveBeenCalledWith(highScorePair);
  });

  it('calls onDelete after confirmation', async () => {
    const user = userEvent.setup();
    render(<QaPairRow pair={highScorePair} onEdit={onEdit} onDelete={onDelete} />);
    await user.click(screen.getByRole('button', { name: /delete/i }));
    // Confirmation button should appear
    const confirmBtn = screen.getByRole('button', { name: /confirm/i });
    await user.click(confirmBtn);
    expect(onDelete).toHaveBeenCalledWith(highScorePair.index);
  });

  it('cancels delete when cancel confirmation is clicked', async () => {
    const user = userEvent.setup();
    render(<QaPairRow pair={highScorePair} onEdit={onEdit} onDelete={onDelete} />);
    await user.click(screen.getByRole('button', { name: /delete/i }));
    const cancelBtn = screen.getByRole('button', { name: /cancel/i });
    await user.click(cancelBtn);
    expect(onDelete).not.toHaveBeenCalled();
  });
});
