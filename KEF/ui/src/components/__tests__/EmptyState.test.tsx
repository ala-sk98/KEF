import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { EmptyState } from '../EmptyState';

describe('EmptyState', () => {
  test('renders title and description', () => {
    render(<EmptyState title="No items" description="Nothing to show here" />);
    expect(screen.getByText('No items')).toBeInTheDocument();
    expect(screen.getByText('Nothing to show here')).toBeInTheDocument();
  });

  test('renders action button when actionLabel and onAction provided', () => {
    const onAction = vi.fn();
    render(
      <EmptyState
        title="No items"
        description="Nothing here"
        actionLabel="Create one"
        onAction={onAction}
      />
    );
    expect(screen.getByText('Create one')).toBeInTheDocument();
  });

  test('calls onAction when action button is clicked', async () => {
    const user = userEvent.setup();
    const onAction = vi.fn();
    render(
      <EmptyState
        title="No items"
        description="Nothing here"
        actionLabel="Create one"
        onAction={onAction}
      />
    );
    await user.click(screen.getByText('Create one'));
    expect(onAction).toHaveBeenCalledTimes(1);
  });

  test('does not render action button when actionLabel is not provided', () => {
    render(<EmptyState title="No items" description="Nothing here" />);
    expect(screen.queryByRole('button')).not.toBeInTheDocument();
  });

  test('does not render action button when onAction is not provided', () => {
    render(
      <EmptyState
        title="No items"
        description="Nothing here"
        actionLabel="Create one"
      />
    );
    expect(screen.queryByRole('button')).not.toBeInTheDocument();
  });
});
