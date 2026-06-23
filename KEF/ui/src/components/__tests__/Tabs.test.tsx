import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Tabs } from '../Tabs';

const TABS = [
  { id: 'overview', label: 'Overview' },
  { id: 'responses', label: 'Responses', count: 142 },
  { id: 'documents', label: 'Documents', count: 0 },
];

describe('Tabs', () => {
  test('renders all tabs with labels and counts', () => {
    render(<Tabs tabs={TABS} active="overview" onChange={() => {}} />);
    expect(screen.getByRole('tab', { name: /overview/i })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: /responses/i })).toHaveTextContent('142');
    expect(screen.getByRole('tab', { name: /documents/i })).toHaveTextContent('0');
  });

  test('marks active tab with aria-selected and active class', () => {
    render(<Tabs tabs={TABS} active="responses" onChange={() => {}} />);
    const responses = screen.getByRole('tab', { name: /responses/i });
    expect(responses).toHaveAttribute('aria-selected', 'true');
    expect(responses.className).toContain('active');
    expect(screen.getByRole('tab', { name: /overview/i })).toHaveAttribute('aria-selected', 'false');
  });

  test('calls onChange when a tab is clicked', async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    render(<Tabs tabs={TABS} active="overview" onChange={onChange} />);
    await user.click(screen.getByRole('tab', { name: /responses/i }));
    expect(onChange).toHaveBeenCalledWith('responses');
  });

  test('omits the count badge when count is null/undefined', () => {
    render(<Tabs tabs={TABS} active="overview" onChange={() => {}} />);
    const overview = screen.getByRole('tab', { name: /overview/i });
    expect(overview.querySelector('.kef-tab-count')).toBeNull();
  });

  /**
   * WAI-ARIA Tabs pattern keyboard support.
   *
   * Tab from outside the tablist should land on the *active* tab only,
   * and Left/Right/Home/End should rove focus and selection across the
   * other tabs. The pre-fix component had no keydown handling and every
   * tab was `tabIndex={0}`, so keyboard users had to Tab through every
   * tab and could not change selection with the arrow keys at all.
   */
  describe('keyboard navigation (WAI-ARIA Tabs pattern)', () => {
    test('only the active tab is in the tab order (roving tabindex)', () => {
      render(<Tabs tabs={TABS} active="responses" onChange={() => {}} />);
      expect(screen.getByRole('tab', { name: /overview/i })).toHaveAttribute('tabindex', '-1');
      expect(screen.getByRole('tab', { name: /responses/i })).toHaveAttribute('tabindex', '0');
      expect(screen.getByRole('tab', { name: /documents/i })).toHaveAttribute('tabindex', '-1');
    });

    test('ArrowRight selects the next tab and wraps from end to start', async () => {
      const user = userEvent.setup();
      const onChange = vi.fn();
      render(<Tabs tabs={TABS} active="overview" onChange={onChange} />);
      screen.getByRole('tab', { name: /overview/i }).focus();

      await user.keyboard('{ArrowRight}');
      expect(onChange).toHaveBeenLastCalledWith('responses');

      // Simulate the parent updating `active`. Re-render and continue.
      onChange.mockClear();
      render(<Tabs tabs={TABS} active="documents" onChange={onChange} />);
      // Two instances now exist; target the one we just rendered.
      const documentTabs = screen.getAllByRole('tab', { name: /documents/i });
      const documentsTab = documentTabs[documentTabs.length - 1];
      documentsTab.focus();
      await user.keyboard('{ArrowRight}');
      expect(onChange).toHaveBeenLastCalledWith('overview');
    });

    test('ArrowLeft selects the previous tab and wraps from start to end', async () => {
      const user = userEvent.setup();
      const onChange = vi.fn();
      render(<Tabs tabs={TABS} active="overview" onChange={onChange} />);
      screen.getByRole('tab', { name: /overview/i }).focus();

      await user.keyboard('{ArrowLeft}');
      expect(onChange).toHaveBeenLastCalledWith('documents');
    });

    test('Home selects the first tab; End selects the last', async () => {
      const user = userEvent.setup();
      const onChange = vi.fn();
      render(<Tabs tabs={TABS} active="responses" onChange={onChange} />);
      const responses = screen.getByRole('tab', { name: /responses/i });
      responses.focus();

      await user.keyboard('{Home}');
      expect(onChange).toHaveBeenLastCalledWith('overview');

      await user.keyboard('{End}');
      expect(onChange).toHaveBeenLastCalledWith('documents');
    });
  });
});
