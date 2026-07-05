// API client for the FastAPI backend.
// In dev, Vite proxies /api -> http://localhost:8000 (see vite.config.js).
const BASE = '/api'

export async function askAgentic(question) {
  const res = await fetch(`${BASE}/ask-agentic`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question }),
  })
  if (!res.ok) throw new Error(`API error ${res.status}`)
  return res.json()
}

// Streams SSE events from POST /stream.
// onEvent receives parsed objects: {type:'sources'|'token'|'done', ...}
export async function askStream(question, onEvent) {
  const res = await fetch(`${BASE}/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question }),
  })
  if (!res.ok || !res.body) throw new Error(`API error ${res.status}`)

  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })

    const events = buffer.split('\n\n')
    buffer = events.pop() // keep the trailing partial event
    for (const raw of events) {
      const line = raw.trim()
      if (line.startsWith('data: ')) {
        onEvent(JSON.parse(line.slice(6)))
      }
    }
  }
}
