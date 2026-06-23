import { render, screen } from '@testing-library/react';
import { StatusBadge } from '../StatusBadge';

describe('StatusBadge', () => {
  test('renders the status text', () => {
    render(<StatusBadge status="running" />);
    expect(screen.getByText('running')).toBeInTheDocument();
  });

  test('applies yellow styling for pending status', () => {
    const { container } = render(<StatusBadge status="pending" />);
    const badge = container.firstChild as HTMLElement;
    expect(badge.className).toContain('bg-yellow');
  });

  test('applies blue styling for running status', () => {
    const { container } = render(<StatusBadge status="running" />);
    const badge = container.firstChild as HTMLElement;
    expect(badge.className).toContain('bg-blue');
  });

  test('applies pulse animation for running status', () => {
    const { container } = render(<StatusBadge status="running" />);
    const badge = container.firstChild as HTMLElement;
    expect(badge.className).toContain('animate-pulse');
  });

  test('applies green styling for completed status', () => {
    const { container } = render(<StatusBadge status="completed" />);
    const badge = container.firstChild as HTMLElement;
    expect(badge.className).toContain('bg-green');
  });

  test('applies red styling for failed status', () => {
    const { container } = render(<StatusBadge status="failed" />);
    const badge = container.firstChild as HTMLElement;
    expect(badge.className).toContain('bg-red');
  });

  test('applies gray styling for cancelled status', () => {
    const { container } = render(<StatusBadge status="cancelled" />);
    const badge = container.firstChild as HTMLElement;
    expect(badge.className).toContain('bg-gray');
  });

  test('applies gray styling for unknown status', () => {
    const { container } = render(<StatusBadge status="unknown" />);
    const badge = container.firstChild as HTMLElement;
    expect(badge.className).toContain('bg-gray');
  });

  test('does not apply pulse animation for non-running statuses', () => {
    const { container } = render(<StatusBadge status="completed" />);
    const badge = container.firstChild as HTMLElement;
    expect(badge.className).not.toContain('animate-pulse');
  });
});
