import { fireEvent, screen, waitFor } from '@testing-library/react';
import { render } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { EvaluationDetailPage } from '../EvaluationDetailPage';

function LocationProbe() {
  const loc = useLocation();
  return <div data-testid="current-pathname">{loc.pathname}</div>;
}

function renderDetailPage(runId = 'rag_qa_evaluations') {
  return render(
    <MemoryRouter initialEntries={[`/evaluations/${runId}`]}>
      <Routes>
        <Route
          path="/evaluations/:id"
          element={
            <>
              <EvaluationDetailPage />
              <LocationProbe />
            </>
          }
        />
      </Routes>
    </MemoryRouter>
  );
}

describe('EvaluationDetailPage', () => {
  test('renders run code chip in header after data loads', async () => {
    renderDetailPage();
    await waitFor(() => {
      expect(screen.getByText('rag_qa_evaluations')).toBeInTheDocument();
    });
  });

  test('shows loading state initially', () => {
    renderDetailPage();
    expect(screen.getByText(/loading/i)).toBeInTheDocument();
  });

  /**
   * Regression pin for 9db9cfe.
   *
   * Before that fix, picking a run from the RunHeader dropdown set
   * `selectedRun` in state but never updated the URL `:id` param. The
   * subsequent `URL → state` effect would immediately notice
   * `id !== selectedRun` and overwrite the freshly-picked run with the
   * stale URL value, snapping the dropdown back. Refresh and shared
   * links also broke because the URL never reflected the user's choice.
   *
   * The contract: selecting a run from the picker must propagate to the
   * URL pathname so the URL stays the source of truth.
   */
  test('selecting a run from the picker updates the URL :id param', async () => {
    renderDetailPage('rag_qa_evaluations');

    await waitFor(() => {
      expect(screen.getByTestId('current-pathname').textContent).toBe(
        '/evaluations/rag_qa_evaluations',
      );
    });

    // Open the run picker. The trigger button is labelled for a11y.
    const trigger = await screen.findByRole('button', { name: /select evaluation run/i });
    fireEvent.click(trigger);

    // Pick the second run from the listbox.
    const otherRunOption = await screen.findByRole('option', {
      name: /rag_qa_evaluations_test/i,
    });
    fireEvent.click(otherRunOption);

    await waitFor(() => {
      expect(screen.getByTestId('current-pathname').textContent).toBe(
        '/evaluations/rag_qa_evaluations_test',
      );
    });
  });

  /**
   * The Tabs component sets `aria-controls="tabpanel-<id>"` on every tab
   * button, so the page must render a matching `role="tabpanel"` element
   * with the same id and an `aria-labelledby` reference back to the tab.
   * Without this, the WAI-ARIA Tabs pattern is broken end-to-end and
   * screen readers can't navigate from tab → panel content.
   */
  test('renders the active tab content as role=tabpanel labelled by the tab', async () => {
    renderDetailPage('rag_qa_evaluations');

    // Wait for the overview panel (rendered for the default active tab).
    const panel = await screen.findByRole('tabpanel');
    expect(panel).toHaveAttribute('id', 'tabpanel-overview');
    expect(panel).toHaveAttribute('aria-labelledby', 'tab-overview');
  });
});
