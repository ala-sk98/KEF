import { useState, useEffect, useRef, useCallback } from 'react';

interface UseSSEOptions {
  enabled?: boolean;
  /** When true, accumulate messages (capped at maxMessages). Default: false. */
  accumulate?: boolean;
  maxMessages?: number;
}

interface UseSSEReturn {
  /** Number of messages received (always available). */
  messageCount: number;
  /** Most recent message data, or null. */
  lastMessage: string | null;
  /** Accumulated messages (only populated when accumulate=true). */
  messages: string[];
  isConnected: boolean;
  error: Error | null;
}

export function useSSE(url: string, options?: UseSSEOptions): UseSSEReturn {
  const { enabled = true, accumulate = false, maxMessages = 1000 } = options ?? {};
  const [messageCount, setMessageCount] = useState(0);
  const [lastMessage, setLastMessage] = useState<string | null>(null);
  const [messages, setMessages] = useState<string[]>([]);
  const [isConnected, setIsConnected] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const retryCountRef = useRef(0);
  const retryTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const eventSourceRef = useRef<EventSource | null>(null);
  // When true the server indicated the job reached a terminal state and the
  // client should NOT reconnect.
  const terminalRef = useRef(false);

  const connect = useCallback(() => {
    const es = new EventSource(url);
    eventSourceRef.current = es;

    es.onopen = () => {
      setIsConnected(true);
      setError(null);
      retryCountRef.current = 0;
      // Clear accumulated messages on reconnect to avoid duplicates
      if (accumulate) {
        setMessages([]);
        setMessageCount(0);
      }
    };

    es.onmessage = (event: MessageEvent) => {
      setLastMessage(event.data);
      setMessageCount((c) => c + 1);
      if (accumulate) {
        setMessages((prev) => {
          const next = [...prev, event.data];
          return next.length > maxMessages ? next.slice(-maxMessages) : next;
        });
      }
    };

    // Listen for the server's "done" event that signals end-of-stream.
    es.addEventListener('done', (event: MessageEvent) => {
      try {
        const payload = JSON.parse(event.data);
        if (payload.terminal) {
          // Job is finished — stop reconnecting.
          terminalRef.current = true;
          es.close();
          setIsConnected(false);
        }
      } catch {
        // ignore parse errors
      }
    });

    es.onerror = () => {
      es.close();
      setIsConnected(false);

      // Don't reconnect if the server told us the job is done.
      if (terminalRef.current) return;

      setError(new Error('EventSource connection failed'));
      const delay = Math.min(1000 * Math.pow(2, retryCountRef.current), 30000);
      retryCountRef.current += 1;

      retryTimerRef.current = setTimeout(() => {
        connect();
      }, delay);
    };
  }, [url, accumulate, maxMessages]);

  useEffect(() => {
    if (!enabled) return;

    terminalRef.current = false;
    connect();

    return () => {
      if (retryTimerRef.current) {
        clearTimeout(retryTimerRef.current);
        retryTimerRef.current = null;
      }
      if (eventSourceRef.current) {
        eventSourceRef.current.close();
        eventSourceRef.current = null;
      }
    };
  }, [enabled, connect]);

  return { messageCount, lastMessage, messages, isConnected, error };
}
