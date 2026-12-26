import { useEffect, useState } from 'react'
import { extractJobProfile } from '../lib/api'
import { useDebouncedValue } from './useDebouncedValue'

const EMPTY = { skills: [], keyphrases: [], requirements: [], word_count: 0 }

/** Live skill extraction for the job description editor. Keeps the previous
 * result while a new one loads so tags don't flicker. */
export function useJobProfile(text) {
  const debounced = useDebouncedValue(text, 350)
  const [state, setState] = useState({ profile: EMPTY, loading: false, error: null })

  useEffect(() => {
    const trimmed = debounced.trim()
    if (!trimmed) {
      setState({ profile: EMPTY, loading: false, error: null })
      return undefined
    }
    const controller = new AbortController()
    setState((s) => ({ ...s, loading: true, error: null }))
    extractJobProfile(trimmed, controller.signal)
      .then((profile) => setState({ profile, loading: false, error: null }))
      .catch((err) => {
        if (err?.name === 'AbortError') return
        setState((s) => ({ ...s, loading: false, error: err.message }))
      })
    return () => controller.abort()
  }, [debounced])

  return { ...state, pending: state.loading || debounced !== text }
}
