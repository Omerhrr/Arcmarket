import { defineEventHandler, getRequestURL, setResponseHeaders } from 'h3'

export default defineEventHandler(async (event) => {
  const url = getRequestURL(event)
  const { apiTarget } = useRuntimeConfig(event)
  // /api/... -> backend /api/...
  const target = apiTarget + url.pathname + url.search

  const headers: Record<string, string> = {}
  for (const [k, v] of Object.entries(event.node.req.headers)) {
    if (typeof v === 'string' && !['host', 'connection', 'content-length', 'accept-encoding'].includes(k)) {
      headers[k] = v
    }
  }

  const method = event.node.req.method || 'GET'
  let body: string | undefined
  if (!['GET', 'HEAD'].includes(method)) {
    body = await new Promise((resolve) => {
      let data = ''
      event.node.req.on('data', (chunk) => (data += chunk))
      event.node.req.on('end', () => resolve(data))
      setTimeout(() => resolve(data || undefined), 5000)
    })
  }

  try {
    const res = await fetch(target, { method, headers, body })
    const text = await res.text()
    setResponseHeaders(event, {
      'content-type': res.headers.get('content-type') || 'application/json',
      'cache-control': 'no-store',
    })
    event.node.res.statusCode = res.status
    return text
  } catch {
    event.node.res.statusCode = 502
    return JSON.stringify({ detail: 'Trading engine unavailable, please try again' })
  }
})
