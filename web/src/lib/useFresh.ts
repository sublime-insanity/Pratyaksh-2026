import { useCallback, useEffect, useState } from 'react'
import { call, NotAllowed } from './api'

/** Loads something now and again every few seconds. Old data stays on screen, with a problem to show beside it. */
export function useFresh<T>(path: string, everyMs: number, onNotAllowed?: () => void) {
  const [data, setData] = useState<T | null>(null)
  const [problem, setProblem] = useState('')

  const load = useCallback(async () => {
    try {
      setData(await call<T>(path))
      setProblem('')
    } catch (error) {
      if (error instanceof NotAllowed) onNotAllowed?.()
      setProblem((error as Error).message)
    }
  }, [path])

  useEffect(() => {
    load()
    const timer = setInterval(load, everyMs)
    return () => clearInterval(timer)
  }, [load, everyMs])

  return { data, problem, load }
}
