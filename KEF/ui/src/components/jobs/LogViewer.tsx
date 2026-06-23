import { useEffect, useRef, useCallback } from 'react';

interface LogViewerProps {
  logs: string[];
  isStreaming: boolean;
}

export function LogViewer({ logs, isStreaming }: LogViewerProps) {
  const preRef = useRef<HTMLPreElement>(null);
  const autoScrollRef = useRef(true);

  const handleScroll = useCallback(() => {
    const el = preRef.current;
    if (!el) return;
    const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 30;
    autoScrollRef.current = atBottom;
  }, []);

  useEffect(() => {
    const el = preRef.current;
    if (el && autoScrollRef.current) {
      el.scrollTop = el.scrollHeight;
    }
  }, [logs]);

  if (logs.length === 0 && !isStreaming) {
    return (
      <div className="text-gray-500 text-sm italic p-4">No logs available</div>
    );
  }

  return (
    <div className="relative h-full flex flex-col">
      <pre
        ref={preRef}
        onScroll={handleScroll}
        className="flex-1 bg-gray-900 text-green-400 font-mono text-sm p-4 overflow-auto scrollbar-dark"
      >
        {logs.map((line, i) => (
          <div key={i}>{line}</div>
        ))}
      </pre>
      {isStreaming && (
        <div className="absolute bottom-2 right-2 flex items-center gap-1 text-green-400 text-xs">
          <span className="inline-block w-2 h-2 rounded-full bg-green-400 animate-pulse" />
          Streaming...
        </div>
      )}
    </div>
  );
}
