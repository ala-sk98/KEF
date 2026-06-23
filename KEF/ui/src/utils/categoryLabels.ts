const CATEGORY_LABELS: Record<string, string> = {
  air_canada: 'Air Canada',
  manual_curated: 'Manual Curated',
  agent_generated: 'Agent Generated',
  mixed: 'Mixed',
  api: 'API',
  other: 'Other',
};

const CATEGORY_ORDER: string[] = [
  'air_canada',
  'manual_curated',
  'agent_generated',
  'mixed',
  'api',
  'other',
];

export function getCategoryLabel(raw: string): string {
  if (CATEGORY_LABELS[raw]) return CATEGORY_LABELS[raw];
  // For unknown API tool combos, humanize the slug
  return raw
    .split('_')
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(' ');
}

export function getCategoryOrder(): string[] {
  return CATEGORY_ORDER;
}
