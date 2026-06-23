import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes } from 'react-router-dom';
import { renderWithRouter } from '../../test/renderWithRouter';
import { DashboardLayout } from '../DashboardLayout';

function renderLayout(initialRoute = '/test') {
  return renderWithRouter(
    <Routes>
      <Route element={<DashboardLayout />}>
        <Route path="/test" element={<div>Test Page Content</div>} />
      </Route>
    </Routes>,
    { routerProps: { initialEntries: [initialRoute] } }
  );
}

describe('DashboardLayout', () => {
  test('renders sidebar navigation', () => {
    renderLayout();
    expect(screen.getByRole('link', { name: /evaluations/i })).toBeInTheDocument();
  });

  test('renders routed page content via Outlet', () => {
    renderLayout();
    expect(screen.getByText('Test Page Content')).toBeInTheDocument();
  });

  test('sidebar collapses when toggle is clicked', async () => {
    const user = userEvent.setup();
    renderLayout();
    expect(screen.getByText('Evaluations')).toBeInTheDocument();
    const toggleBtn = screen.getByRole('button', { name: /toggle sidebar/i });
    await user.click(toggleBtn);
    expect(screen.queryByText('Evaluations')).not.toBeInTheDocument();
  });
});
