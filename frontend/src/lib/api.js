const BASE = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '')

export class ApiError extends Error {
  constructor(code, message, status, requestId = null) {
    super(message)
    this.code = code
    this.status = status
    this.requestId = requestId // echo of the server's X-Request-ID, for matching logs
  }
}

const OFFLINE_MESSAGE =
  "Can't reach the screening API. Start the backend (uvicorn app.main:app --port 8000) and try again."

export async function toApiError(res) {
  const requestId = res.headers?.get?.('x-request-id') ?? null
  try {
    const body = await res.json()
    if (body?.error) return new ApiError(body.error.code, body.error.message, res.status, requestId)
  } catch {
    /* non-JSON error body */
  }
  if (res.status === 502 || res.status === 503 || res.status === 504) {
    return new ApiError('offline', OFFLINE_MESSAGE, res.status, requestId)
  }
  return new ApiError('http_error', `Request failed with status ${res.status}.`, res.status, requestId)
}

async function request(path, options = {}) {
  let res
  try {
    res = await fetch(`${BASE}${path}`, options)
  } catch (err) {
    if (err?.name === 'AbortError') throw err
    throw new ApiError('offline', OFFLINE_MESSAGE, 0)
  }
  if (!res.ok) throw await toApiError(res)
  return res
}

export async function getHealth(signal) {
  const res = await request('/api/health', { signal })
  return res.json()
}

export async function getTemplates() {
  const res = await request('/api/jobs/templates')
  return res.json()
}

export async function extractJobProfile(text, signal) {
  const res = await request('/api/jobs/extract', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text }),
    signal,
  })
  return res.json()
}

export async function getSampleResumes() {
  const res = await request('/api/samples/resumes')
  return res.json()
}

export async function fetchSampleResumeFile(sample) {
  const res = await request(`/api/samples/resumes/${encodeURIComponent(sample.id)}.pdf`)
  const blob = await res.blob()
  return new File([blob], sample.file_name, { type: 'application/pdf', lastModified: Date.now() })
}

/**
 * Upload a batch and consume the NDJSON progress stream.
 * onEvent is called once per server event, in order.
 */
export async function screenResumes({ jobDescription, items, onEvent, signal }) {
  const form = new FormData()
  form.append('job_description', jobDescription)
  form.append('client_ids', JSON.stringify(items.map((i) => i.id)))
  for (const item of items) form.append('files', item.file, item.file.name)

  const res = await request('/api/screen', { method: 'POST', body: form, signal })
  if (!res.body) throw new ApiError('stream_unsupported', 'This browser cannot read streaming responses.', 0)

  await readNdjson(res.body, onEvent)
}

/**
 * Read a newline-delimited JSON stream, calling onEvent once per complete line.
 * Handles lines split across chunks, multi-byte UTF-8 split across chunks, and
 * a final line without a trailing newline. Malformed lines are logged and skipped
 * so one bad event can't abort the rest of a batch.
 */
export async function readNdjson(stream, onEvent) {
  const reader = stream.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  const flush = (line) => {
    const trimmed = line.trim()
    if (!trimmed) return
    let event
    try {
      event = JSON.parse(trimmed)
    } catch (err) {
      console.error('Skipping malformed event line', trimmed, err)
      return
    }
    onEvent(event)
  }
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    let idx
    while ((idx = buffer.indexOf('\n')) >= 0) {
      flush(buffer.slice(0, idx))
      buffer = buffer.slice(idx + 1)
    }
  }
  flush(buffer + decoder.decode())
}
