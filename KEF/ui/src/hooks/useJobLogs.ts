import { useSSE } from './useSSE';
import { apiPathPrefix } from '../utils/pathPrefix';

const MAX_LOGS = 1000;

export function useJobLogs(jobId: string | null, isRunning: boolean) {
  const { messages: logs, isConnected } = useSSE(
    `${apiPathPrefix}/api/v1/jobs/${jobId}/logs`,
    { enabled: !!jobId && isRunning, accumulate: true, maxMessages: MAX_LOGS },
  );

  return { logs, isConnected };
}
