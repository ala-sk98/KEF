/**
 * Format an ISO date string for display, or return a fallback for null/missing values.
 */
export function formatDate(iso: string | null, fallback = '-'): string {
  if (!iso) return fallback;
  return new Date(iso).toLocaleString();
}
