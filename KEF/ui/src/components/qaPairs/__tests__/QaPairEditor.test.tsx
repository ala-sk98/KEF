import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QaPairEditor } from '../QaPairEditor';
import type { QaPair } from '../../../types/qaPairs';

describe('QaPairEditor', () => {
  const onSave = vi.fn();
  const onCancel = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders empty form in create mode', () => {
    render(<QaPairEditor onSave={onSave} onCancel={onCancel} />);
    expect(screen.getByLabelText(/question/i)).toHaveValue('');
    expect(screen.getByLabelText(/answer/i)).toHaveValue('');
  });

  it('pre-fills form in edit mode', () => {
    const pair: QaPair = { index: 0, question: 'Existing Q?', answer: 'Existing A.' };
    render(<QaPairEditor pair={pair} onSave={onSave} onCancel={onCancel} />);
    expect(screen.getByLabelText(/question/i)).toHaveValue('Existing Q?');
    expect(screen.getByLabelText(/answer/i)).toHaveValue('Existing A.');
  });

  it('calls onSave with form data when submitted', async () => {
    const user = userEvent.setup();
    render(<QaPairEditor onSave={onSave} onCancel={onCancel} />);

    await user.type(screen.getByLabelText(/question/i), 'New question?');
    await user.type(screen.getByLabelText(/answer/i), 'New answer.');
    await user.click(screen.getByRole('button', { name: /save/i }));

    expect(onSave).toHaveBeenCalledWith({
      question: 'New question?',
      answer: 'New answer.',
    });
  });

  it('calls onCancel when cancel button is clicked', async () => {
    const user = userEvent.setup();
    render(<QaPairEditor onSave={onSave} onCancel={onCancel} />);
    await user.click(screen.getByRole('button', { name: /cancel/i }));
    expect(onCancel).toHaveBeenCalled();
  });

  it('disables save when question or answer is empty', () => {
    render(<QaPairEditor onSave={onSave} onCancel={onCancel} />);
    expect(screen.getByRole('button', { name: /save/i })).toBeDisabled();
  });
});
