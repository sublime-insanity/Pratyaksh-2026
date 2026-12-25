import { useEffect, useState } from 'react'

const CHECK_EVERY_MS = 15_000
const GIVE_UP_AFTER_MS = 8_000

/** Tells people when the page may be out of date. Silence must never look like good news. */
export function ServerWarning() {
  const [lost, setLost] = useState(false)
  const [demo, setDemo] = useState(false)

  useEffect(() => {
    let stopped = false
    const check = async () => {
      let ok = false
      try {
        const response = await fetch('/api/health', { signal: AbortSignal.timeout(GIVE_UP_AFTER_MS), cache: 'no-store' })
        const answer = await response.json()
        ok = response.ok && answer.status === 'ok'
        if (!stopped) setDemo(answer.demo === true)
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
    <>
    {demo && <p className="demo"><span className="wrap">Demo with example data. The clock started at 9:30 pm.</span></p>}
    <div role="alert">
      {lost && (
        <p className="warning">
          <span className="wrap">Pratyaksh can’t be reached. What you see here may be out of date, so treat every road work as dangerous.</span>
        </p>
      )}
    </div>
    </>
  )
}
