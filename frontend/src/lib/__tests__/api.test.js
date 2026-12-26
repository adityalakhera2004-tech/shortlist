import { afterEach, describe, expect, it, vi } from 'vitest'
import { readNdjson, toApiError } from '../api.js'

function streamOf(chunks) {
  const encoder = new TextEncoder()
  return new ReadableStream({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(typeof chunk === 'string' ? encoder.encode(chunk) : chunk)
      controller.close()
    },
  })
}

async function collect(chunks) {
  const events = []
  await readNdjson(streamOf(chunks), (e) => events.push(e))
  return events
}

describe('readNdjson', () => {
  afterEach(() => vi.restoreAllMocks())

  it('reassembles events split across chunk boundaries', async () => {
    expect(await collect(['{"event":"st', 'art","total":2}\n{"event":"st', 'age","id":"a"}\n'])).toEqual([
      { event: 'start', total: 2 },
      { event: 'stage', id: 'a' },
    ])
  })

  it('decodes a multi-byte character split between chunks', async () => {
    const bytes = new TextEncoder().encode('{"name":"Zoë — résumé"}\n')
    const cut = bytes.indexOf(0xc3) + 1 // inside the two-byte "ë"
    expect(await collect([bytes.slice(0, cut), bytes.slice(cut)])).toEqual([{ name: 'Zoë — résumé' }])
  })

  it('flushes a final line without a trailing newline and ignores blank lines', async () => {
    expect(await collect(['{"a":1}\n\n\n', '{"b":2}'])).toEqual([{ a: 1 }, { b: 2 }])
  })

  it('skips a malformed line and keeps reading', async () => {
    const spy = vi.spyOn(console, 'error').mockImplementation(() => {})
    expect(await collect(['{"a":1}\n{oops\n{"b":2}\n'])).toEqual([{ a: 1 }, { b: 2 }])
    expect(spy).toHaveBeenCalledOnce()
  })
})

describe('toApiError', () => {
  const response = (status, body, headers = {}) => ({
    status,
    headers: new Headers(headers),
    json: async () => (typeof body === 'string' ? JSON.parse(body) : body),
  })

  it('keeps the server error code, message and request ID', async () => {
    const err = await toApiError(
      response(429, { error: { code: 'server_busy', message: 'Busy' } }, { 'x-request-id': 'abc123' }),
    )
    expect([err.code, err.message, err.status, err.requestId]).toEqual(['server_busy', 'Busy', 429, 'abc123'])
  })

  it('maps proxy gateway errors to an offline hint', async () => {
    const err = await toApiError(response(502, 'not json'))
    expect(err.code).toBe('offline')
  })
})
