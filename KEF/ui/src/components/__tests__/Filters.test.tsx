import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Filters } from '../Filters';
import type { FilterState } from '../../types/evaluation';

const baseFilters: FilterState = {
  scoreRange: 'all',
  documentSource: 'all',
  category: 'all',
};

function renderFilters(overrides: Partial<{
  filters: FilterState;
  updateFilter: (key: keyof FilterState, value: string) => void;
  clearFilters: () => void;
}> = {}) {
  return render(
    <Filters
      filters={overrides.filters ?? baseFilters}
      updateFilter={overrides.updateFilter ?? vi.fn()}
      clearFilters={overrides.clearFilters ?? vi.fn()}
      uniqueDocumentSources={['fare_rules.pdf']}
      uniqueCategories={['policy']}
    />,
  );
}

describe('Filters', () => {
  test('renders score, document, and category filters', () => {
    renderFilters();

    expect(screen.getByLabelText('Score range filter')).toBeInTheDocument();
    expect(screen.getByLabelText('Document source filter')).toBeInTheDocument();
    expect(screen.getByLabelText('Category filter')).toBeInTheDocument();
  });

  test('updates the document filter', async () => {
    const user = userEvent.setup();
    const updateFilter = vi.fn();
    renderFilters({ updateFilter });

    await user.selectOptions(screen.getByLabelText('Document source filter'), 'fare_rules.pdf');

    expect(updateFilter).toHaveBeenCalledWith('documentSource', 'fare_rules.pdf');
  });

  test('shows clear button when a filter is active', async () => {
    const user = userEvent.setup();
    const clearFilters = vi.fn();
    renderFilters({ filters: { ...baseFilters, scoreRange: 'pass' }, clearFilters });

    await user.click(screen.getByText('Clear'));

    expect(clearFilters).toHaveBeenCalled();
  });
});
