import { LucideIcon } from 'lucide-react';

interface PageShellProps {
  icon: LucideIcon;
  iconColor: string;
  title: string;
  description: string;
}

export function PageShell({ icon: Icon, iconColor, title, description }: PageShellProps) {
  return (
    <div className="p-8">
      <div className="flex items-center gap-3 mb-6">
        <Icon className={`h-7 w-7 ${iconColor}`} />
        <h1 className="text-2xl font-bold text-gray-900">{title}</h1>
      </div>
      <p className="text-gray-500">{description}</p>
    </div>
  );
}
