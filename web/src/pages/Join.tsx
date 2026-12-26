import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { call } from '../lib/api'
import { HOME, useSession, type Me } from '../lib/session'
import { LoginFields, SignInFrame } from './SignIn'

/** A contractor opens the link their engineer sent, and picks a username and password. */
export function Join() {
  const { key } = useParams()
  const { enter } = useSession()
  const go = useNavigate()
  const [company, setCompany] = useState('')
  const [dead, setDead] = useState('')
  const [problem, setProblem] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    call<{ name: string }>(`/join/${key}`).then((found) => setCompany(found.name), (error) => setDead((error as Error).message))
  }, [key])

  async function join(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setProblem('')
    try {
      enter(await call<Me>(`/join/${key}`, Object.fromEntries(new FormData(event.currentTarget))))
      go(HOME.contractor, { replace: true })
    } catch (error) {
      setProblem((error as Error).message)
      setBusy(false)
    }
  }

  return (
    <SignInFrame role="contractor">
      <h1>{company ? `Join as ${company}` : 'Join Pratyaksh'}</h1>
      {dead ? (
        <>
          <p role="alert" className="problem">{dead}</p>
          <Link className="button" to="/signin/contractor">Sign in</Link>
        </>
      ) : company ? (
        <>
          <p>Choose a username and password. You’ll see only your own road works.</p>
          <form className="form" onSubmit={join}>
            <LoginFields isNew />
            {problem && <p role="alert" className="problem">{problem}</p>}
            <button type="submit" className="button" disabled={busy}>{busy ? 'Joining…' : 'Join'}</button>
          </form>
        </>
      ) : <p>Checking your link…</p>}
    </SignInFrame>
  )
}
