import { render, screen } from '@testing-library/react';
import { ProgressBar } from '../ProgressBar';

describe('ProgressBar', () => {
  test('renders percentage label', () => {
    render(<ProgressBar progress={0.5} />);
    expect(screen.getByText('50%')).toBeInTheDocument();
  });

  test('renders 0% for zero progress', () => {
    render(<ProgressBar progress={0} />);
    expect(screen.getByText('0%')).toBeInTheDocument();
  });

  test('renders 100% for full progress', () => {
    render(<ProgressBar progress={1} />);
    expect(screen.getByText('100%')).toBeInTheDocument();
  });

  test('sets bar width style based on progress', () => {
    render(<ProgressBar progress={0.75} />);
    const bar = screen.getByRole('progressbar');
    const inner = bar.firstChild as HTMLElement;
    expect(inner.style.width).toBe('75%');
  });

  test('renders optional message', () => {
    render(<ProgressBar progress={0.3} message="Downloading..." />);
    expect(screen.getByText('Downloading...')).toBeInTheDocument();
  });

  test('does not render message when not provided', () => {
    const { container } = render(<ProgressBar progress={0.3} />);
    // Only the percentage text should be present, no message element
    expect(container.textContent).toBe('30%');
  });

  test('clamps display at 100% for progress > 1', () => {
    render(<ProgressBar progress={1.5} />);
    expect(screen.getByText('100%')).toBeInTheDocument();
  });

  test('clamps display at 0% for negative progress', () => {
    render(<ProgressBar progress={-0.5} />);
    expect(screen.getByText('0%')).toBeInTheDocument();
  });
});
