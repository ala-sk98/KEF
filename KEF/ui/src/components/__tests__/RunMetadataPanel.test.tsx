import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { RunMetadataPanel } from '../RunMetadataPanel';
import type { RunMetadata } from '../../types/evaluation';

const metadata: RunMetadata = {
  llm_judge_model_name: 'gpt-5.5',
  llm_judge_model_version: 'v1',
  prompt_hash: 'abc123',
};

describe('RunMetadataPanel', () => {
  test('returns null when no metadata is available', () => {
    const { container } = render(<RunMetadataPanel />);
    expect(container.firstChild).toBeNull();
  });

  test('renders the toggle button collapsed by default', () => {
    render(<RunMetadataPanel metadata={metadata} />);
    const toggle = screen.getByRole('button', { name: /run metadata/i });
    expect(toggle).toBeInTheDocument();
    // Content is hidden initially.
    expect(screen.queryByText(/judge configuration/i)).not.toBeInTheDocument();
  });

  /**
   * Without aria-expanded/aria-controls the disclosure button is invisible
   * to assistive tech: screen readers cannot announce whether the panel is
   * open or move users from the trigger to the content region. Pin the
   * three-attribute contract (aria-expanded, aria-controls, matching
   * panel id) so a future refactor of the toggle UI keeps the a11y wire-up.
   */
  describe('accessibility', () => {
    test('button has aria-expanded reflecting the open/closed state', async () => {
      const user = userEvent.setup();
      render(<RunMetadataPanel metadata={metadata} />);
      const toggle = screen.getByRole('button', { name: /run metadata/i });

      expect(toggle).toHaveAttribute('aria-expanded', 'false');

      await user.click(toggle);
      expect(toggle).toHaveAttribute('aria-expanded', 'true');

      await user.click(toggle);
      expect(toggle).toHaveAttribute('aria-expanded', 'false');
    });

    test('button aria-controls points at an element rendered when open', async () => {
      const user = userEvent.setup();
      render(<RunMetadataPanel metadata={metadata} />);
      const toggle = screen.getByRole('button', { name: /run metadata/i });

      const controlsId = toggle.getAttribute('aria-controls');
      expect(controlsId).toBeTruthy();

      await user.click(toggle);

      const panel = document.getElementById(controlsId!);
      expect(panel).not.toBeNull();
      // The panel hosts the metadata sections.
      expect(panel!.textContent).toMatch(/judge configuration/i);
    });
  });
});
