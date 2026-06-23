/**
 * Shared score-color helpers.
 *
 * Unified thresholds (0.8 and 0.7) for color-coding evaluation scores across
 * the UI:
 *   - score >= 0.8        → green
 *   - 0.7 <= score < 0.8  → yellow
 *   - score < 0.7         → red
 *
 * Null/undefined scores fall back to neutral gray classes.
 */

const GOOD_THRESHOLD = 0.8;
const ACCEPTABLE_THRESHOLD = 0.7;

/**
 * Returns a combined background + text Tailwind class string for a given
 * score, suitable for badge / pill style elements.
 */
export function scoreColorClass(score: number | null | undefined): string {
  if (score == null || Number.isNaN(score)) {
    return 'bg-gray-100 text-gray-800';
  }
  if (score >= GOOD_THRESHOLD) return 'bg-green-100 text-green-800';
  if (score >= ACCEPTABLE_THRESHOLD) return 'bg-yellow-100 text-yellow-800';
  return 'bg-red-100 text-red-800';
}

/**
 * Returns a Tailwind text color class for a given score, suitable for
 * standalone numeric displays.
 */
export function scoreTextColor(score: number | null | undefined): string {
  if (score == null || Number.isNaN(score)) {
    return 'text-gray-600';
  }
  if (score >= GOOD_THRESHOLD) return 'text-green-600';
  if (score >= ACCEPTABLE_THRESHOLD) return 'text-yellow-600';
  return 'text-red-600';
}
