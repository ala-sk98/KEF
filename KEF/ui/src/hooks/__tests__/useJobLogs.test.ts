import { renderHook, act } from '@testing-library/react';
import { useJobLogs } from '../useJobLogs';

// Mock EventSource
class MockEventSource {
  static instances: MockEventSource[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((event: MessageEvent) => void) | null = null;
  onerror: (() => void) | null = null;
  readyState = 0;
  url: string;
  closed = false;

  constructor(url: string) {
    this.url = url;
    this.readyState = 1; // OPEN
    MockEventSource.instances.push(this);
    // Fire onopen asynchronously like real EventSource
    queueMicrotask(() => {
      if (this.onopen) this.onopen();
    });
  }

  close() {
    this.closed = true;
    this.readyState = 2;
  }

  addEventListener() {}
  removeEventListener() {}

  simulateMessage(data: string) {
    if (this.onmessage) {
      this.onmessage(new MessageEvent('message', { data }));
    }
  }

  simulateError() {
    if (this.onerror) {
      this.onerror();
    }
  }
}

describe('useJobLogs', () => {
  const originalEventSource = globalThis.EventSource;

  beforeEach(() => {
    MockEventSource.instances = [];
    globalThis.EventSource = MockEventSource as unknown as typeof EventSource;
  });

  afterEach(() => {
    globalThis.EventSource = originalEventSource;
  });

  test('does not connect when job is null', () => {
    renderHook(() => useJobLogs(null, false));
    expect(MockEventSource.instances).toHaveLength(0);
  });

  test('does not connect when job is not running', () => {
    renderHook(() => useJobLogs('job-123', false));
    expect(MockEventSource.instances).toHaveLength(0);
  });

  test('connects when job exists and is running', () => {
    renderHook(() => useJobLogs('job-123', true));
    expect(MockEventSource.instances).toHaveLength(1);
    expect(MockEventSource.instances[0].url).toBe('/api/v1/jobs/job-123/logs');
  });

  test('accumulates log lines from messages', () => {
    const { result } = renderHook(() => useJobLogs('job-123', true));
    const es = MockEventSource.instances[0];

    act(() => {
      es.simulateMessage('Starting job...');
    });
    act(() => {
      es.simulateMessage('Processing document 1');
    });

    expect(result.current.logs).toEqual(['Starting job...', 'Processing document 1']);
  });

  test('returns isConnected true when connected', async () => {
    const { result } = renderHook(() => useJobLogs('job-123', true));
    // onopen fires asynchronously
    await act(async () => {
      await new Promise((r) => setTimeout(r, 0));
    });
    expect(result.current.isConnected).toBe(true);
  });

  test('sets isConnected false on error', () => {
    const { result } = renderHook(() => useJobLogs('job-123', true));
    const es = MockEventSource.instances[0];

    act(() => {
      es.simulateError();
    });

    expect(result.current.isConnected).toBe(false);
  });

  test('closes EventSource on unmount', () => {
    const { unmount } = renderHook(() => useJobLogs('job-123', true));
    const es = MockEventSource.instances[0];
    expect(es.closed).toBe(false);
    unmount();
    expect(es.closed).toBe(true);
  });

  test('clears logs and reconnects when job id changes', () => {
    const { rerender } = renderHook(
      ({ id, isRunning }: { id: string | null; isRunning: boolean }) => useJobLogs(id, isRunning),
      { initialProps: { id: 'job-1', isRunning: true } }
    );
    expect(MockEventSource.instances).toHaveLength(1);
    const firstEs = MockEventSource.instances[0];

    rerender({ id: 'job-2', isRunning: true });
    expect(firstEs.closed).toBe(true);
    expect(MockEventSource.instances).toHaveLength(2);
    expect(MockEventSource.instances[1].url).toBe('/api/v1/jobs/job-2/logs');
  });
});
