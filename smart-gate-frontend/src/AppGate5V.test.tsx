import React, { act } from 'react';
import { createRoot } from 'react-dom/client';
import { expect, jest, test } from '@jest/globals';
import App from './App';

test('панель использует явный стоп и показывает только состояние выходов', async () => {
  const calls: { path: string; body: string | null }[] = [];
  let socket: FakeSocket | undefined;
  class FakeSocket {
    onopen?: () => void;
    onmessage?: (ev: { data: string }) => void;
    constructor() { socket = this; }
    close() {}
  }
  const oldSocket = window.WebSocket;
  const oldFetch = window.fetch;
  const oldFlag = (globalThis as any).IS_REACT_ACT_ENVIRONMENT;
  (globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;
  Object.defineProperty(window, 'WebSocket', { configurable: true, writable: true, value: FakeSocket });
  const status = { phase: 'stopped', ready: true, light: false, position: null };
  window.fetch = jest.fn(async (url: any, init: any) => {
    const path = new URL(url).pathname;
    calls.push({ path, body: init?.body });
    const data = path === '/api/gate/status' ? status : path === '/api/keys' ? [] : {};
    return { ok: true, json: async () => data } as Response;
  }) as typeof fetch;
  const host = document.createElement('div');
  const root = createRoot(host);
  const button = (label: string) => Array.from(host.querySelectorAll('button'))
    .find(el => el.textContent === label) as HTMLButtonElement;
  try {
    await act(async () => { root.render(<App />); });
    expect(button('Вверх').disabled).toBe(true);
    await act(async () => { socket!.onopen!(); });
    expect(button('Вверх').disabled).toBe(false);
    expect(host.textContent).toContain('нет датчика');
    await act(async () => { button('Вниз').click(); });
    await act(async () => {
      socket!.onmessage!({ data: JSON.stringify({ event: 'gate_status', data: { ...status, phase: 'closing', light: true } }) });
    });
    expect(button('Вверх').disabled).toBe(true);
    expect(button('Стоп').disabled).toBe(false);
    expect(host.textContent).toContain('включён');
    await act(async () => { button('Стоп').click(); });
    expect(calls.filter(r => r.path === '/api/gate/trigger').map(r => JSON.parse(r.body!)))
      .toEqual([{ command: 'down' }, { command: 'stop' }]);
    expect(calls.some(r => r.path.includes('phones'))).toBe(false);
  } finally {
    await act(async () => { root.unmount(); });
    window.WebSocket = oldSocket;
    window.fetch = oldFetch;
    (globalThis as any).IS_REACT_ACT_ENVIRONMENT = oldFlag;
  }
});
