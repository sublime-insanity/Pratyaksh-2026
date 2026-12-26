import { useEffect, useId, useState, type FormEvent, type ReactNode } from 'react'
import { Link, Navigate, useLocation, useNavigate, useParams } from 'react-router'
import { Icon, type IconName } from '../components/Icon'
import { RoleScene } from '../components/RoleScene'
import { call } from '../lib/api'
import { HOME, useSession, type Me, type Role } from '../lib/session'

export const PARTIES: { role: Role; icon: IconName; name: string; does: string }[] = [
  { role: 'rider', icon: 'person', name: 'Rider or pedestrian', does: 'See road works near you that nobody has proven tonight, and report hazards.' },
  { role: 'contractor', icon: 'cone', name: 'Contractor', does: 'Record each night’s video to show that riders can see your site.' },
  { role: 'engineer', icon: 'list', name: 'Engineer', does: 'Watch every open road work, and act when one fails or goes silent.' },
]
const EXAMPLE_PASSWORD = 'pratyaksh' // these accounts exist only in ./run.sh demo

const CAPTIONS: Record<Role, string> = {
  rider: 'Know about the pit before you reach it.',
  contractor: 'Six seconds of video shows whether riders can see your site.',
  engineer: 'When no proof arrives, you get the alert.',
}

/** The picture beside whatever form is needed, or above it on phones. */
export function SignInFrame({ role, children }: { role?: Role; children: ReactNode }) {
  return (
    <div className="signin">
      <div className="signin-scene">
        <RoleScene role={role} />
        <p>{role ? CAPTIONS[role] : 'Every open pit must prove, every night, that it can be seen.'}</p>
      </div>
      <div className="signin-form">{children}</div>
    </div>
  )
}

export function LoginFields({ isNew }: { isNew: boolean }) {
  const [shown, setShown] = useState(false)
  const password = useId()
  return (
    <>
      <label className="field">
        <span>Username</span>
        <input name="username" required {...(isNew && { minLength: 3, maxLength: 60, pattern: '[A-Za-z0-9._@+\\-]+', title: 'Letters, numbers and . _ @ + - only' })} autoComplete="username" autoCapitalize="none" spellCheck={false} />
      </label>
      <div className="field">
        <label htmlFor={password}>Password{isNew && ', at least 8 characters'}</label>
        <div className="secret">
          <input id={password} name="password" type={shown ? 'text' : 'password'} required minLength={isNew ? 8 : undefined} maxLength={200} autoComplete={isNew ? 'new-password' : 'current-password'} />
          <button type="button" aria-label={shown ? 'Hide password' : 'Show password'} onClick={() => setShown(!shown)}>{shown ? 'Hide' : 'Show'}</button>
        </div>
      </div>
    </>
  )
}

export function SignIn() {
  const role = useParams().role as Role | undefined
  const { me, enter } = useSession()
  const go = useNavigate()
  const from = (useLocation().state as { from?: string } | null)?.from
  const [creating, setCreating] = useState(false)
  const [problem, setProblem] = useState('')
  const [busy, setBusy] = useState(false)
  const [demo, setDemo] = useState(false)

  useEffect(() => {
    call<{ demo: boolean }>('/health').then((h) => setDemo(h.demo), () => {})
  }, [])
  useEffect(() => {
    setCreating(false)
    setProblem('')
  }, [role])

  const party = PARTIES.find((p) => p.role === role)
  if (role && !party) return <Navigate to="/signin" replace />
  if (me?.name) return <Navigate to={from ?? HOME[me.role]} replace />

  async function send(path: string, body: object) {
    setBusy(true)
    setProblem('')
    try {
      const who = await call<Me>(path, body)
      enter(who)
      go(from ?? HOME[who.role], { replace: true })
    } catch (error) {
      setProblem((error as Error).message)
      setBusy(false)
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const typed = Object.fromEntries(new FormData(event.currentTarget))
    send(creating ? `/${role}s` : '/session', creating ? typed : { ...typed, role })
  }

  return (
    <SignInFrame role={role}>
      <h1>{creating ? 'Create an account' : party ? 'Sign in' : 'Who are you?'}</h1>
      <nav className={party ? 'parties' : 'parties choosing'} aria-label="Who are you?">
        {PARTIES.map((p) => (
          <Link key={p.role} to={`/signin/${p.role}`} state={from ? { from } : undefined} replace aria-current={p.role === role ? 'true' : undefined}>
            <Icon name={p.icon} />
            <strong>{p.name}</strong>
            {!party && <span>{p.does}</span>}
          </Link>
        ))}
      </nav>
      {party && (
        <>
          <form className="form" onSubmit={submit} key={`${role}${creating}`}>
            {creating && <label className="field"><span>Your name</span><input name="name" required minLength={2} maxLength={80} autoComplete="name" /></label>}
            <LoginFields isNew={creating} />
            {creating && role === 'engineer' && (
              <label className="field"><span>Engineer code, from your department</span><input name="code" required autoComplete="off" autoCapitalize="none" spellCheck={false} /></label>
            )}
            {problem && <p role="alert" className="problem">{problem}</p>}
            <button type="submit" className="button" disabled={busy}>{busy ? 'Checking…' : creating ? 'Create my account' : 'Sign in'}</button>
          </form>
          {role === 'rider' && !creating && (
            <button type="button" className="button outline" onClick={() => { enter({ role: 'rider', name: null }); go('/map', { replace: true }) }}>Continue without an account</button>
          )}
          {role === 'contractor'
            ? <p className="aside">New here, or lost your password? Ask your engineer for a joining link.</p>
            : <button type="button" className="text-button" onClick={() => { setCreating(!creating); setProblem('') }}>{creating ? 'I already have an account' : 'Create an account'}</button>}
          {demo && !creating && (
            <p className="demo-entry">
              This is a demo, so you can look around without a password.
              <button type="button" className="text-button" disabled={busy} onClick={() => send('/session', { role, username: role, password: EXAMPLE_PASSWORD })}>Open the example {role} account</button>
            </p>
          )}
        </>
      )}
    </SignInFrame>
  )
}
