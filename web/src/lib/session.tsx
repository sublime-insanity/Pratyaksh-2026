import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import { call, SIGNED_OUT } from './api'

export type Role = 'rider' | 'contractor' | 'engineer'
/** Riders may look around without an account, because a warning should never wait for a password. */
export type Me = { role: Role; name: string | null }

export const HOME: Record<Role, string> = { rider: '/map', contractor: '/sites', engineer: '/control' }

const GUEST = 'pratyaksh-guest'
const guest = (): Me | null => (localStorage.getItem(GUEST) ? { role: 'rider', name: null } : null)

type Session = {
  me: Me | null | undefined // undefined while finding out
  problem: string
  enter: (me: Me) => void
  leave: () => Promise<void>
  retry: () => void
}
const Context = createContext<Session | null>(null)

export function SessionProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null | undefined>(undefined)
  const [problem, setProblem] = useState('')

  const find = useCallback(() => {
    setProblem('')
    call<Me | null>('/session').then((found) => setMe(found ?? guest()), (error) => {
      setMe(guest())
      setProblem((error as Error).message)
    })
  }, [])

  useEffect(() => {
    find()
    const signedOut = () => setMe(guest())
    window.addEventListener(SIGNED_OUT, signedOut)
    return () => window.removeEventListener(SIGNED_OUT, signedOut)
  }, [find])

  function enter(who: Me) {
    if (who.name === null) localStorage.setItem(GUEST, 'yes')
    else localStorage.removeItem(GUEST)
    setProblem('')
    setMe(who)
  }

  async function leave() {
    localStorage.removeItem(GUEST)
    if (me?.name) await call('/session/end', {})
    setMe(null)
  }

  return <Context.Provider value={{ me, problem, enter, leave, retry: find }}>{children}</Context.Provider>
}

export const useSession = () => useContext(Context)!
