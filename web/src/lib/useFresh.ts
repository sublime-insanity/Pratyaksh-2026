import { useCallback, useEffect, useRef, useState } from 'react'
import { call } from './api'

/** Loads something now and again every few seconds. Old data stays on screen, with a problem to show beside it. */
export function useFresh<T>(path: string, everyMs: number) {
  const [data, setData] = useState<T | null>(null)
  const [problem, setProblem] = useState('')

  const asked = useRef(0)
  const shown = useRef(0)

  const load = useCallback(async () => {
    const mine = ++asked.current
    /** An answer that arrives late never replaces a newer one. */
    const newest = () => mine > shown.current && !!(shown.current = mine)
    try {
      const fresh = await call<T>(path)
      if (!newest()) return
      setData(fresh)
      setProblem('')
    } catch (error) {
      if (newest()) setProblem((error as Error).message)
    }
  }, [path])

  useEffect(() => {
    let waiting = false // a slow connection gets one question at a time
    const ask = async () => {
      if (waiting) return
      waiting = true
      await load()
      waiting = false
    }
    const back = () => { if (!document.hidden) ask() } // browsers slow the timer down on hidden pages
    ask()
    const timer = setInterval(ask, everyMs)
    document.addEventListener('visibilitychange', back)
    return () => {
      clearInterval(timer)
      document.removeEventListener('visibilitychange', back)
    }
  }, [load, everyMs])

  return { data, problem, load }
}
