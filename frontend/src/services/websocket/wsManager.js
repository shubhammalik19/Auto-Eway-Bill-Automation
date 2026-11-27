export function createWsConnection(path, { onMessage, onOpen, onClose, onError } = {}) {
  try {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const ws = new WebSocket(`${protocol}//${window.location.host}/api${path}`)

    ws.onopen = () => {
      if (onOpen) onOpen(ws)
    }

    ws.onmessage = (event) => {
      try {
        const parsed = JSON.parse(event.data)
        if (onMessage) onMessage(parsed)
      } catch {
        // Ignore malformed WS payloads
      }
    }

    ws.onerror = (err) => {
      if (onError) onError(err)
    }

    ws.onclose = () => {
      if (onClose) onClose()
    }

    return {
      close: () => {
        try {
          ws.close()
        } catch {
          // Ignore close errors
        }
      },
      raw: ws,
    }
  } catch {
    return null
  }
}

