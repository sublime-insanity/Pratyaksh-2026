import { useState, type FormEvent, type ReactNode } from 'react'
import { call, getEngineer, setEngineer, type Engineer } from '../lib/api'

/** Asks for a name and the engineer code once. The name goes on every action. */
export function EngineerGate({ title, children }: { title: string; children: (engineer: Engineer, leave: () => void) => ReactNode }) {
  const [engineer, setKnown] = useState(getEngineer)
  const [problem, setProblem] = useState('')
  const [checking, setChecking] = useState(false)

  async function enter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const who = { name: String(form.get('name')).trim(), code: String(form.get('code')).trim() }
    setChecking(true)
    setProblem('')
    setEngineer(who)
    try {
      await call('/sites')
      setKnown(who)
    } catch (error) {
      setEngineer(null)
      setProblem((error as Error).message)
    }
    setChecking(false)
  }

  if (engineer) return children(engineer, () => { setEngineer(null); setKnown(null) })
  return (
    <div className="page wrap narrow">
      <h1>{title}</h1>
      <p>This page is for engineers. Your name is saved with everything you do here.</p>
      <form className="form" onSubmit={enter}>
        <label className="field"><span>Your name</span><input name="name" required minLength={2} maxLength={80} autoComplete="name" /></label>
        <label className="field"><span>Engineer code</span><input name="code" required autoComplete="off" autoCapitalize="none" spellCheck={false} /></label>
        <p className="aside">The code is printed when the Pratyaksh server starts.</p>
        {problem && <p role="alert" className="problem">{problem}</p>}
        <button type="submit" className="button" disabled={checking}>{checking ? 'Checking…' : 'Open the control room'}</button>
      </form>
    </div>
  )
}
