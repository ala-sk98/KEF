import { useHealthStatus } from '../hooks/useHealthStatus';

export function HealthIndicator() {
  const { data, error, isLoading } = useHealthStatus();

  if (isLoading) {
    return (
      <div className="flex items-center gap-1.5 text-xs text-gray-400">
        <span className="h-2 w-2 rounded-full bg-gray-300 animate-pulse" />
        Checking...
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="flex items-center gap-1.5 text-xs text-red-500">
        <span className="h-2 w-2 rounded-full bg-red-500" />
        Disconnected
      </div>
    );
  }

  return (
    <div className="flex items-center gap-1.5 text-xs text-green-600">
      <span className="h-2 w-2 rounded-full bg-green-500" />
      Connected
    </div>
  );
}
