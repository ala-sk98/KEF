import { render, screen } from '@testing-library/react';
import { LogViewer } from '../LogViewer';

describe('LogViewer', () => {
  test('renders log lines', () => {
    render(<LogViewer logs={['line 1', 'line 2', 'line 3']} isStreaming={false} />);
    expect(screen.getByText('line 1')).toBeInTheDocument();
    expect(screen.getByText('line 2')).toBeInTheDocument();
    expect(screen.getByText('line 3')).toBeInTheDocument();
  });

  test('renders empty state when no logs', () => {
    render(<LogViewer logs={[]} isStreaming={false} />);
    expect(screen.getByText(/no logs/i)).toBeInTheDocument();
  });

  test('shows streaming indicator when isStreaming is true', () => {
    render(<LogViewer logs={['line 1']} isStreaming={true} />);
    expect(screen.getByText(/streaming/i)).toBeInTheDocument();
  });

  test('does not show streaming indicator when isStreaming is false', () => {
    render(<LogViewer logs={['line 1']} isStreaming={false} />);
    expect(screen.queryByText(/streaming/i)).not.toBeInTheDocument();
  });

  test('renders in a pre element with terminal styling', () => {
    const { container } = render(<LogViewer logs={['test']} isStreaming={false} />);
    const pre = container.querySelector('pre');
    expect(pre).toBeInTheDocument();
    expect(pre?.className).toContain('bg-gray-900');
    expect(pre?.className).toContain('text-green-400');
    expect(pre?.className).toContain('font-mono');
  });
});
