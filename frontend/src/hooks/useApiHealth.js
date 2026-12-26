import { useEffect, useState } from 'react'
import { getHealth } from '../lib/api'

/** Polls /api/health quickly while the model is loading or the API is down,
 * then backs off once everything is ready. */
export function useApiHealth() {
  const [health, setHealth] = useState({ state: 'checking', data: null })

  useEffect(() => {
    let timer
    let cancelled = false
    const controller = new AbortController()

    const tick = async () => {
      let next = 30000
      try {
        const data = await getHealth(controller.signal)
        if (cancelled) return
        setHealth({ state: 'online', data })
        if (data.engine_status === 'loading') next = 2000
      } catch (err) {
        if (cancelled || err?.name === 'AbortError') return
        setHealth({ state: 'offline', data: null })
        next = 3000
      }
      timer = setTimeout(tick, next)
    }
    tick()
    return () => {
      cancelled = true
      controller.abort()
      clearTimeout(timer)
    }
  }, [])

  return health
}
