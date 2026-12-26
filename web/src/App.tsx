import { useEffect, type ReactNode } from 'react'
import { Link, Navigate, NavLink, Route, Routes, useLocation } from 'react-router'
import { Icon, type IconName } from './components/Icon'
import { ServerWarning } from './components/ServerWarning'
import { HOME, useSession, type Role } from './lib/session'
import { AddSite } from './pages/AddSite'
import { Contractors } from './pages/Contractors'
import { ControlRoom } from './pages/ControlRoom'
import { Home } from './pages/Home'
import { Join } from './pages/Join'
import { MyReports } from './pages/MyReports'
import { MySites } from './pages/MySites'
import { NotFound } from './pages/NotFound'
import { Record } from './pages/Record'
import { Report } from './pages/Report'
import { RiderMap } from './pages/RiderMap'
import { SignIn } from './pages/SignIn'

type Page = { to: string; label: string; icon: IconName }
const REPORT: Page = { to: '/report', label: 'Report', icon: 'camera' }

/** Each kind of account has its own pages. The server checks this again for everything private. */
const MENUS: Record<Role, Page[]> = {
  rider: [{ to: '/map', label: 'Rider map', icon: 'pin' }, REPORT, { to: '/my-reports', label: 'My reports', icon: 'list' }],
  contractor: [{ to: '/sites', label: 'My sites', icon: 'cone' }, { to: '/record', label: 'Practice', icon: 'torch' }, REPORT],
  engineer: [{ to: '/control', label: 'Control room', icon: 'list' }, { to: '/control/new', label: 'Add a road work', icon: 'plus' }, { to: '/contractors', label: 'Contractors', icon: 'cone' }],
}
const ROLE_NAMES: Record<Role, string> = { rider: 'Rider', contractor: 'Contractor', engineer: 'Engineer' }
const TITLES: Record<string, string> = Object.fromEntries([...Object.values(MENUS).flat().map((p) => [p.to, p.label]), ['/signin', 'Sign in'], ['/join', 'Join']])

export function App() {
  const { pathname } = useLocation()
  const { me, leave } = useSession()

  useEffect(() => {
    window.scrollTo(0, 0)
    const title = TITLES[pathname] ?? (pathname.startsWith('/record/') ? 'Night check' : TITLES[`/${pathname.split('/')[1]}`])
    document.title = title ? `${title} | Pratyaksh` : 'Pratyaksh'
  }, [pathname])

  return (
    <>
      <a className="skip" href="#main">Skip to content</a>
      <header className="top">
        <div className="wrap top-row">
          <Link to={me ? HOME[me.role] : '/'} className="brand">Pratyaksh{me && <span className="role">{ROLE_NAMES[me.role]}</span>}</Link>
          {/* One menu: a bar across the top on wide screens, tabs along the bottom on phones. */}
          {me && (
            <nav className="menu" aria-label="Main">
              {MENUS[me.role].map((p) => (
                <NavLink key={p.to} to={p.to} end>
                  <Icon name={p.icon} />
                  <span>{p.label}</span>
                </NavLink>
              ))}
            </nav>
          )}
          {me?.name
            ? <button type="button" className="account" onClick={() => leave().catch(() => {})}>Sign out</button>
            : me !== undefined && !/^\/(signin|record|join)/.test(pathname) && <Link className="account" to="/signin">Sign in</Link>}
        </div>
      </header>
      <ServerWarning />
      <main id="main" tabIndex={-1}>
        <Routes>
          <Route path="/" element={me ? <Navigate to={HOME[me.role]} replace /> : <Home />} />
          <Route path="/signin/:role?" element={<SignIn />} />
          <Route path="/join/:key" element={<Join />} />
          <Route path="/record/:recordKey" element={<Record />} />
          <Route path="/map" element={<For roles={['rider']}><RiderMap /></For>} />
          <Route path="/my-reports" element={<For roles={['rider']}><MyReports /></For>} />
          <Route path="/report" element={<For roles={['rider', 'contractor']}><Report /></For>} />
          <Route path="/sites" element={<For roles={['contractor']}><MySites /></For>} />
          <Route path="/record" element={<For roles={['contractor']}><Record /></For>} />
          <Route path="/control" element={<For roles={['engineer']}><ControlRoom /></For>} />
          <Route path="/control/new" element={<For roles={['engineer']}><AddSite /></For>} />
          <Route path="/contractors" element={<For roles={['engineer']}><Contractors /></For>} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </main>
    </>
  )
}

/** Opens a page only for the accounts it belongs to. Everyone else goes to their own first page, or to sign in. */
function For({ roles, children }: { roles: Role[]; children: ReactNode }) {
  const { me, problem, retry } = useSession()
  const { pathname } = useLocation()
  if (me === undefined) return <div className="page wrap"><p>Opening…</p></div>
  if (me && roles.includes(me.role)) return children
  if (me) return <Navigate to={HOME[me.role]} replace />
  if (problem) {
    return (
      <div className="page wrap narrow">
        <h1>This page can’t open yet</h1>
        <p role="alert">{problem}</p>
        <button type="button" className="button" onClick={retry}>Try again</button>
      </div>
    )
  }
  return <Navigate to={`/signin/${roles[0]}`} state={{ from: pathname }} replace />
}
