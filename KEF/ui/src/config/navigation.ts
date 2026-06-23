import {
  Briefcase,
  FileText,
  MessageSquare,
  BarChart3,
  Search,
  Settings,
  LucideIcon,
} from 'lucide-react';

export type NavGroup = 'evaluate' | 'workflow' | 'system';

export interface NavigationItem {
  to: string;
  label: string;
  icon: LucideIcon;
  group: NavGroup;
}

export const NAV_ITEMS: NavigationItem[] = [
  { to: '/evaluations', label: 'Evaluations', icon: BarChart3, group: 'evaluate' },
  { to: '/rag', label: 'RAG Playground', icon: Search, group: 'evaluate' },
  { to: '/jobs', label: 'Jobs', icon: Briefcase, group: 'workflow' },
  { to: '/documents', label: 'Corpus', icon: FileText, group: 'workflow' },
  { to: '/qa-pairs', label: 'Gold Sets', icon: MessageSquare, group: 'workflow' },
  { to: '/config', label: 'Config', icon: Settings, group: 'system' },
];
