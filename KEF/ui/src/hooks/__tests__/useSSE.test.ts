import { renderHook, act } from '@testing-library/react';
import { useSSE } from '../useSSE';

// Mock EventSource
class MockEventSource {
  static instances: MockEventSource[] = [];
  url: string;
  onopen: ((ev: Event) => void) | null = null;
  onmessage: ((ev: MessageEvent) => void) | null = null;
  onerror: ((ev: Event) => void) | null = null;
  readyState: number = 0;
  close = vi.fn();
  listeners: { [type: string]: ((ev: any) => void)[] } = {};

  constructor(url: string) {
    this.url = url;
    MockEventSource.instances.push(this);
  }

  static readonly CONNECTING = 0;
  static readonly OPEN = 1;
  static readonly CLOSED = 2;

  simulateOpen() {
    this.readyState = 1;
    this.onopen?.(new Event('open'));
  }

  addEventListener(type: string, listener: (ev: any) => void) {
    if (!this.listeners[type]) {
      this.listeners[type] = [];
    }
    this.listeners[type].push(listener);
  }

  removeEventListener(type: string, listener: (ev: any) => void) {
    if (this.listeners[type]) {
      this.listeners[type] = this.listeners[type].filter((l) => l !== listener);
    }
  }

  simulateEvent(type: string, data: string) {
    const ev = new MessageEvent(type, { data });
    if (this.listeners[type]) {
      this.listeners[type].forEach((l) => l(ev));
    }
  }

  simulateMessage(data: string, event?: string) {
    if (event) {
      this.simulateEvent(event, data);
    } else {
      const messageEvent = new MessageEvent('message', { data });
      this.onmessage?.(messageEvent);
    }
  }

  simulateError() {
    this.readyState = 2;
    this.onerror?.(new Event('error'));
  }
}

// Replace global EventSource
const originalEventSource = globalThis.EventSource;

beforeEach(() => {
  MockEventSource.instances = [];
  (globalThis as unknown as Record<string, unknown>).EventSource = MockEventSource as unknown as typeof EventSource;
  vi.useFakeTimers();
});

afterEach(() => {
  vi.useRealTimers();
  (globalThis as unknown as Record<string, unknown>).EventSource = originalEventSource;
});

describe('useSSE', () => {
  test('creates EventSource connection on mount', () => {
    renderHook(() => useSSE('/api/events'));
    expect(MockEventSource.instances).toHaveLength(1);
    expect(MockEventSource.instances[0].url).toBe('/api/events');
  });

  test('sets isConnected to true on open', () => {
    const { result } = renderHook(() => useSSE('/api/events'));
    expect(result.current.isConnected).toBe(false);

    act(() => {
      MockEventSource.instances[0].simulateOpen();
    });

    expect(result.current.isConnected).toBe(true);
  });

  test('tracks messageCount and lastMessage', () => {
    const { result } = renderHook(() => useSSE('/api/events'));

    act(() => {
      MockEventSource.instances[0].simulateOpen();
      MockEventSource.instances[0].simulateMessage('hello');
      MockEventSource.instances[0].simulateMessage('world');
    });

    expect(result.current.messageCount).toBe(2);
    expect(result.current.lastMessage).toBe('world');
    // messages array is empty by default (accumulate=false)
    expect(result.current.messages).toHaveLength(0);
  });

  test('accumulates messages when accumulate=true', () => {
    const { result } = renderHook(() => useSSE('/api/events', { accumulate: true }));

    act(() => {
      MockEventSource.instances[0].simulateOpen();
      MockEventSource.instances[0].simulateMessage('hello');
      MockEventSource.instances[0].simulateMessage('world');
    });

    expect(result.current.messages).toHaveLength(2);
    expect(result.current.messages[0]).toBe('hello');
    expect(result.current.messages[1]).toBe('world');
  });

  test('sets error on connection failure', () => {
    const { result } = renderHook(() => useSSE('/api/events'));

    act(() => {
      MockEventSource.instances[0].simulateError();
    });

    expect(result.current.error).toBeInstanceOf(Error);
    expect(result.current.isConnected).toBe(false);
  });

  test('does not connect when enabled is false', () => {
    renderHook(() => useSSE('/api/events', { enabled: false }));
    expect(MockEventSource.instances).toHaveLength(0);
  });

  test('closes EventSource on unmount', () => {
    const { unmount } = renderHook(() => useSSE('/api/events'));
    const instance = MockEventSource.instances[0];

    unmount();

    expect(instance.close).toHaveBeenCalled();
  });

  test('attempts reconnection with exponential backoff on error', () => {
    renderHook(() => useSSE('/api/events'));

    // First error triggers reconnection after 1s
    act(() => {
      MockEventSource.instances[0].simulateError();
    });
    expect(MockEventSource.instances).toHaveLength(1);

    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(MockEventSource.instances).toHaveLength(2);

    // Second error triggers reconnection after 2s
    act(() => {
      MockEventSource.instances[1].simulateError();
    });

    act(() => {
      vi.advanceTimersByTime(1000);
    });
    // Should NOT have reconnected yet (needs 2s)
    expect(MockEventSource.instances).toHaveLength(2);

    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(MockEventSource.instances).toHaveLength(3);
  });

  test('resets backoff after successful connection', () => {
    renderHook(() => useSSE('/api/events'));

    // Fail once
    act(() => {
      MockEventSource.instances[0].simulateError();
    });
    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(MockEventSource.instances).toHaveLength(2);

    // Succeed, then fail again
    act(() => {
      MockEventSource.instances[1].simulateOpen();
    });
    act(() => {
      MockEventSource.instances[1].simulateError();
    });

    // Should reconnect after 1s again (reset backoff)
    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(MockEventSource.instances).toHaveLength(3);
  });

  test('caps backoff at 30 seconds', () => {
    renderHook(() => useSSE('/api/events'));

    // Fail many times to exceed 30s cap: 1, 2, 4, 8, 16, 32 -> capped at 30
    for (let i = 0; i < 5; i++) {
      act(() => {
        MockEventSource.instances[MockEventSource.instances.length - 1].simulateError();
      });
      act(() => {
        vi.advanceTimersByTime(Math.min(1000 * Math.pow(2, i), 30000));
      });
    }

    const countBefore = MockEventSource.instances.length;
    // Next error - backoff should be capped at 30s
    act(() => {
      MockEventSource.instances[MockEventSource.instances.length - 1].simulateError();
    });

    // Advance 29s - should not reconnect
    act(() => {
      vi.advanceTimersByTime(29000);
    });
    expect(MockEventSource.instances).toHaveLength(countBefore);

    // Advance 1 more second (total 30s) - should reconnect
    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(MockEventSource.instances).toHaveLength(countBefore + 1);
  });

  test('cleans up reconnection timer on unmount', () => {
    const { unmount } = renderHook(() => useSSE('/api/events'));

    act(() => {
      MockEventSource.instances[0].simulateError();
    });

    const countBefore = MockEventSource.instances.length;
    unmount();

    // Advancing time should not create new connections
    act(() => {
      vi.advanceTimersByTime(5000);
    });
    expect(MockEventSource.instances).toHaveLength(countBefore);
  });
});
