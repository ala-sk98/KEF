import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Pagination } from '../Pagination';

describe('Pagination', () => {
  test('renders page info text', () => {
    render(<Pagination total={50} limit={10} offset={0} onChange={vi.fn()} />);
    expect(screen.getByText(/1-10 of 50/)).toBeInTheDocument();
  });

  test('renders correct page info for middle page', () => {
    render(<Pagination total={50} limit={10} offset={20} onChange={vi.fn()} />);
    expect(screen.getByText(/21-30 of 50/)).toBeInTheDocument();
  });

  test('renders correct page info for last partial page', () => {
    render(<Pagination total={25} limit={10} offset={20} onChange={vi.fn()} />);
    expect(screen.getByText(/21-25 of 25/)).toBeInTheDocument();
  });

  test('previous button is disabled on first page', () => {
    render(<Pagination total={50} limit={10} offset={0} onChange={vi.fn()} />);
    const prevButton = screen.getByLabelText('Previous page');
    expect(prevButton).toBeDisabled();
  });

  test('next button is disabled on last page', () => {
    render(<Pagination total={50} limit={10} offset={40} onChange={vi.fn()} />);
    const nextButton = screen.getByLabelText('Next page');
    expect(nextButton).toBeDisabled();
  });

  test('calls onChange with previous offset when previous clicked', async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    render(<Pagination total={50} limit={10} offset={20} onChange={onChange} />);
    await user.click(screen.getByLabelText('Previous page'));
    expect(onChange).toHaveBeenCalledWith(10);
  });

  test('calls onChange with next offset when next clicked', async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    render(<Pagination total={50} limit={10} offset={20} onChange={onChange} />);
    await user.click(screen.getByLabelText('Next page'));
    expect(onChange).toHaveBeenCalledWith(30);
  });

  test('renders nothing when total is 0', () => {
    const { container } = render(
      <Pagination total={0} limit={10} offset={0} onChange={vi.fn()} />
    );
    expect(container.firstChild).toBeNull();
  });

  test('both buttons disabled when all items fit on one page', () => {
    render(<Pagination total={5} limit={10} offset={0} onChange={vi.fn()} />);
    expect(screen.getByLabelText('Previous page')).toBeDisabled();
    expect(screen.getByLabelText('Next page')).toBeDisabled();
  });
});
