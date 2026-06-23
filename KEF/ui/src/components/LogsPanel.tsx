import React, { useState, useEffect, useRef, useCallback } from 'react';
import { useJobLogs } from '../hooks/useJobLogs';
import { LogViewer } from './jobs/LogViewer';
import { apiPathPrefix } from '../utils/pathPrefix';

interface LogsPanelProps {
  jobId: string | null;
  onClose: () => void;
}

export const LogsPanel: React.FC<LogsPanelProps> = ({ jobId }) => {
  const [globalLogs, setGlobalLogs] = useState<string[]>([]);
  const [isGlobalConnected, setIsGlobalConnected] = useState(false);
  const esRef = useRef<EventSource | null>(null);
  const retryTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const { logs: specificLogs, isConnected: isSpecificConnected } = useJobLogs(jobId, !!jobId);

  const connectGlobal = useCallback(() => {
    if (jobId) return; // Don't connect global if we have a specific job

    const es = new EventSource(`${apiPathPrefix}/api/v1/jobs/events`);
    esRef.current = es;

    es.onopen = () => setIsGlobalConnected(true);

    es.addEventListener('log', (event: any) => {
      try {
        const payload = JSON.parse(event.data);
        const logLine = `[${payload.timestamp}] ${payload.level} (${payload.module}): ${payload.message}`;
        setGlobalLogs(prev => {
          const next = [...prev, logLine];
          return next.length > 1000 ? next.slice(-1000) : next;
        });
      } catch (e) {
        console.error("Error parsing global log event", e);
      }
    });

    es.onerror = () => {
      es.close();
      esRef.current = null;
      setIsGlobalConnected(false);
      retryTimerRef.current = setTimeout(() => {
        retryTimerRef.current = null;
        connectGlobal();
      }, 5000);
    };
  }, [jobId]);

  useEffect(() => {
    if (!jobId) {
      connectGlobal();
    } else {
      if (esRef.current) {
        esRef.current.close();
        esRef.current = null;
      }
      setIsGlobalConnected(false);
    }

    return () => {
      if (retryTimerRef.current) {
        clearTimeout(retryTimerRef.current);
        retryTimerRef.current = null;
      }
      if (esRef.current) {
        esRef.current.close();
        esRef.current = null;
      }
    };
  }, [jobId, connectGlobal]);

  const displayLogs = jobId ? specificLogs : globalLogs;
  const isConnected = jobId ? isSpecificConnected : isGlobalConnected;

  return (
    <div className="h-full flex flex-col bg-gray-900 overflow-hidden">
      {/* Header */}
      <div className="px-4 py-2 border-b border-gray-800 flex justify-end items-center bg-gray-900 sticky top-0 z-10">
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-1.5 px-2 py-0.5 rounded bg-gray-800 border border-gray-700">
            <span className={`inline-block w-2 h-2 rounded-full ${isConnected ? 'bg-green-500 animate-pulse' : 'bg-red-500'}`} />
            <span className={`text-[10px] uppercase tracking-wider font-bold ${isConnected ? 'text-green-400' : 'text-red-400'}`}>
              {isConnected ? 'Connected' : 'Disconnected'}
            </span>
          </div>
        </div>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-hidden h-full">
        <LogViewer logs={displayLogs} isStreaming={isConnected} />
      </div>
    </div>
  );
};
