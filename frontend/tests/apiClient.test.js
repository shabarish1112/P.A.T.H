import { http, HttpResponse } from 'msw';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { api, apiRequest, clearAccessToken, setAccessToken } from '../src/services/api';
import { server } from './testServer';

beforeEach(() => {
  clearAccessToken();
});

describe('API client', () => {
  it.each([
    ['/api/v1/intelligence/risk?year=2025', {}, 60000],
    ['/api/profiles/vendors?limit=50', {}, 60000],
    ['/api/example', {}, 8000],
    ['/api/v1/intelligence/risk', { timeoutMs: 1234 }, 1234],
  ])('uses the bounded request budget for %s', async (path, options, budget) => {
    const timer = vi.spyOn(globalThis, 'setTimeout');
    const fetch = vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ ok: true }), {
        headers: { 'content-type': 'application/json' },
      }),
    );
    try {
      await expect(api.get(path, options)).resolves.toEqual({ ok: true });
      expect(timer).toHaveBeenCalledWith(expect.any(Function), budget);
    } finally {
      fetch.mockRestore();
      timer.mockRestore();
    }
  });

  it('retries a failed GET once', async () => {
    let calls = 0;
    server.use(
      http.get('/api/example', () => {
        calls += 1;
        if (calls === 1) return HttpResponse.error();
        return HttpResponse.json({ ok: true });
      }),
    );
    await expect(api.get('/api/example')).resolves.toEqual({ ok: true });
    expect(calls).toBe(2);
  });

  it('never retries POST', async () => {
    let calls = 0;
    server.use(
      http.post('/api/example', () => {
        calls += 1;
        return HttpResponse.error();
      }),
    );
    await expect(api.post('/api/example', { x: 1 })).rejects.toThrow();
    expect(calls).toBe(1);
  });

  it('refreshes once after a 401 and replays only the original GET', async () => {
    setAccessToken('expired');
    let calls = 0;
    server.use(
      http.get('/api/secure', ({ request }) => {
        calls += 1;
        if (request.headers.get('authorization') === 'Bearer access-refreshed') {
          return HttpResponse.json({ ok: true });
        }
        return new HttpResponse(null, { status: 401 });
      }),
    );
    await expect(api.get('/api/secure')).resolves.toEqual({ ok: true });
    expect(calls).toBe(2);
  });

  it.each(['timeout', 'cancel'])('handles %s while reading the response body', async (mode) => {
    const controller = new AbortController();
    const fetch = vi.spyOn(globalThis, 'fetch').mockImplementation(async (_url, { signal }) => ({
      ok: true,
      status: 200,
      headers: new Headers({ 'content-type': 'application/json' }),
      json: () =>
        new Promise((resolve, reject) => {
          signal.addEventListener('abort', () => reject(signal.reason), { once: true });
          if (mode === 'cancel') controller.abort();
        }),
    }));
    try {
      await expect(
        api.get('/api/example', { signal: controller.signal, timeoutMs: 30 }),
      ).rejects.toMatchObject({ name: mode === 'timeout' ? 'TimeoutError' : 'AbortError' });
      expect(fetch).toHaveBeenCalledTimes(1);
    } finally {
      fetch.mockRestore();
    }
  });

  it('does not duplicate an aborted request', async () => {
    const controller = new AbortController();
    controller.abort();
    await expect(
      apiRequest('/api/example', { method: 'GET', signal: controller.signal }),
    ).rejects.toBeTruthy();
  });
});
