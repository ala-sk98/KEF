/** Score thresholds used for color-coding and categorization across the UI. */
export const SCORE_THRESHOLDS = {
  EXCELLENT: 0.9,
  GOOD: 0.8,
  ACCEPTABLE: 0.7,
  POOR: 0.5,
} as const;

/** Returns a Tailwind color class tuple [bg, text, border] for a given score. */
export function getScoreColorClasses(score: number): {
  bg: string;
  text: string;
  border: string;
} {
  if (score >= SCORE_THRESHOLDS.GOOD) {
    return { bg: 'bg-green-50', text: 'text-green-600', border: 'border-green-200' };
  }
  if (score >= SCORE_THRESHOLDS.ACCEPTABLE) {
    return { bg: 'bg-yellow-50', text: 'text-yellow-600', border: 'border-yellow-200' };
  }
  return { bg: 'bg-red-50', text: 'text-red-600', border: 'border-red-200' };
}

/** Returns a Tailwind bar color class for score visualization. */
export function getScoreBarColor(score: number): string {
  if (score >= SCORE_THRESHOLDS.GOOD) return 'bg-green-500';
  if (score >= SCORE_THRESHOLDS.ACCEPTABLE) return 'bg-yellow-500';
  return 'bg-red-500';
}
