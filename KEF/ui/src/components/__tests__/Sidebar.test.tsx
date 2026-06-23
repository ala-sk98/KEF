import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithRouter } from '../../test/renderWithRouter';
import { Sidebar } from '../Sidebar';

describe('Sidebar', () => {
  test('renders all navigation links', () => {
    renderWithRouter(<Sidebar collapsed={false} onToggle={() => {}} />);
    expect(screen.getByRole('link', { name: /evaluations/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /rag playground/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /jobs/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /corpus/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /gold sets/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /config/i })).toBeInTheDocument();
  });

  test('links point to correct routes', () => {
    renderWithRouter(<Sidebar collapsed={false} onToggle={() => {}} />);
    expect(screen.getByRole('link', { name: /evaluations/i })).toHaveAttribute('href', '/evaluations');
    expect(screen.getByRole('link', { name: /rag playground/i })).toHaveAttribute('href', '/rag');
    expect(screen.getByRole('link', { name: /jobs/i })).toHaveAttribute('href', '/jobs');
    expect(screen.getByRole('link', { name: /corpus/i })).toHaveAttribute('href', '/documents');
    expect(screen.getByRole('link', { name: /gold sets/i })).toHaveAttribute('href', '/qa-pairs');
    expect(screen.getByRole('link', { name: /config/i })).toHaveAttribute('href', '/config');
  });

  test('shows only icons when collapsed', () => {
    renderWithRouter(<Sidebar collapsed={true} onToggle={() => {}} />);
    expect(screen.queryByText('Jobs')).not.toBeInTheDocument();
    expect(screen.queryByText('Evaluations')).not.toBeInTheDocument();
    expect(screen.getAllByRole('link')).toHaveLength(6);
  });

  test('calls onToggle when toggle button is clicked', async () => {
    const onToggle = vi.fn();
    const user = userEvent.setup();
    renderWithRouter(<Sidebar collapsed={false} onToggle={onToggle} />);
    await user.click(screen.getByRole('button', { name: /toggle sidebar/i }));
    expect(onToggle).toHaveBeenCalledOnce();
  });

  test.each([
    ['/evaluations', /evaluations/i],
    ['/rag', /rag playground/i],
    ['/jobs', /jobs/i],
    ['/documents', /corpus/i],
    ['/qa-pairs', /gold sets/i],
    ['/config', /config/i],
  ])('highlights active link for %s', (route, linkPattern) => {
    renderWithRouter(<Sidebar collapsed={false} onToggle={() => {}} />, {
      routerProps: { initialEntries: [route] },
    });
    const link = screen.getByRole('link', { name: linkPattern });
    expect(link.className).toContain('bg-accent-soft');
    expect(link.className).toContain('text-accent');
  });

  test('non-active links do not have active styling', () => {
    renderWithRouter(<Sidebar collapsed={false} onToggle={() => {}} />, {
      routerProps: { initialEntries: ['/jobs'] },
    });
    const ragLink = screen.getByRole('link', { name: /rag playground/i });
    expect(ragLink.className).toContain('text-text-2');
    const classes = ragLink.className.split(' ');
    expect(classes).not.toContain('text-accent');
    expect(classes).not.toContain('bg-accent-soft');
  });
});
