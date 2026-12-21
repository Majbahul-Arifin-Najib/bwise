import { useCallback, useEffect, useState } from 'react'
import { useStore } from '../store.jsx'

/** Loads a path from the API. `setData` replaces the result after a change. */
export function useLoad(path) {
  const { request } = useStore()
  const [state, setState] = useState({ path, data: null, error: '' })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let current = true
    request('GET', path).then(
      (data) => current && setState({ path, data, error: '' }),
      (error) => current && setState({ path, data: null, error: error.message }),
    )
    return () => {
      current = false
    }
  }, [path, request, attempt])

  const retry = useCallback(() => setAttempt((n) => n + 1), [])
  const setData = useCallback((data) => setState({ path, data, error: '' }), [path])
  // While a new path loads, the old path's result must not be shown.
  const isCurrent = state.path === path
  return {
    data: isCurrent ? state.data : null,
    error: isCurrent ? state.error : '',
    retry,
    setData,
  }
}
