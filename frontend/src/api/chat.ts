import client from './client'

export async function sendMessageApi(message: string, history: { role: string; content: string }[], token: string) {
  const res = await client.post('/v1/chat', { message, history })
  return res.data
}

export async function* streamMessageApi(
  message: string,
  history: { role: string; content: string }[],
  token: string
) {
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), 300000) // 5分钟超时

  try {
    const res = await fetch('/api/v1/chat/stream', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ message, history }),
      signal: controller.signal,
    })

    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`)
    }

    const reader = res.body!.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          try {
            yield JSON.parse(line.slice(6))
          } catch {}
        }
      }
    }
  } finally {
    clearTimeout(timeout)
  }
}
