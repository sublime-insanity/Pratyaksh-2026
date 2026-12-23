import { useEffect, useState } from 'react'

const CHECK_EVERY_MS = 15_000
const GIVE_UP_AFTER_MS = 8_000

/** Tells people when the page may be out of date. Silence must never look like good news. */
export function ServerWarning() {
  const [lost, setLost] = useState(false)

  useEffect(() => {
    let stopped = false
    const check = async () => {
      let ok = false
      try {
        const response = await fetch('/api/health', { signal: AbortSignal.timeout(GIVE_UP_AFTER_MS), cache: 'no-store' })
        ok = response.ok && (await response.json()).status === 'ok'
      } catch {
        ok = false
      }
      if (!stopped) setLost(!ok)
    }
    check()
    const timer = setInterval(check, CHECK_EVERY_MS)
    window.addEventListener('online', check)
    window.addEventListener('offline', check)
    return () => {
      stopped = true
      clearInterval(timer)
      window.removeEventListener('online', check)
      window.removeEventListener('offline', check)
    }
  }, [])

  return (
    <div role="alert">
      {lost && (
        <p className="warning">
          <span className="wrap">Pratyaksh can’t be reached. What you see here may be out of date, so treat every road work as dangerous.</span>
        </p>
      )}
    </div>
  )
}
