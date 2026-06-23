import '@testing-library/jest-dom/vitest';
import { server } from './mocks/server';

// Polyfill ResizeObserver for jsdom (recharts' ResponsiveContainer reads the
// target's contentRect from the observer callback). Immediately emit a non-zero
// size on observe() so Legend labels and Lines render in the test DOM.
globalThis.ResizeObserver = class ResizeObserver {
  private callback: ResizeObserverCallback;
  constructor(callback: ResizeObserverCallback) {
    this.callback = callback;
  }
  observe(target: Element) {
    const entry = {
      target,
      contentRect: { width: 500, height: 300, top: 0, left: 0, bottom: 300, right: 500, x: 0, y: 0, toJSON: () => ({}) },
      borderBoxSize: [{ inlineSize: 500, blockSize: 300 }],
      contentBoxSize: [{ inlineSize: 500, blockSize: 300 }],
      devicePixelContentBoxSize: [{ inlineSize: 500, blockSize: 300 }],
    } as unknown as ResizeObserverEntry;
    this.callback([entry], this);
  }
  unobserve() {}
  disconnect() {}
};

// Recharts also falls back to clientWidth/clientHeight in some paths; stub
// non-zero defaults so charts never collapse to 0×0 in jsdom.
Object.defineProperty(HTMLElement.prototype, 'clientWidth', {
  configurable: true,
  get() { return 500; },
});
Object.defineProperty(HTMLElement.prototype, 'clientHeight', {
  configurable: true,
  get() { return 300; },
});

// Polyfill EventSource for jsdom (needed by useJobLogs)
globalThis.EventSource = class EventSource {
  static readonly CONNECTING = 0;
  static readonly OPEN = 1;
  static readonly CLOSED = 2;
  readonly CONNECTING = 0;
  readonly OPEN = 1;
  readonly CLOSED = 2;
  readyState = 0;
  url: string;
  onmessage: ((event: MessageEvent) => void) | null = null;
  onerror: ((event: Event) => void) | null = null;
  onopen: ((event: Event) => void) | null = null;
  constructor(url: string) {
    this.url = url;
  }
  close() {}
  addEventListener() {}
  removeEventListener() {}
  dispatchEvent() { return false; }
  withCredentials = false;
} as unknown as typeof EventSource;

beforeAll(() => server.listen({ onUnhandledRequest: 'error' }));
afterEach(() => server.resetHandlers());
afterAll(() => server.close());
