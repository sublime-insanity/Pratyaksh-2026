import { useEffect } from 'react'
import { Link, NavLink, Route, Routes, useLocation } from 'react-router'
import { Icon, type IconName } from './components/Icon'
import { ServerWarning } from './components/ServerWarning'
import { AddSite } from './pages/AddSite'
import { ControlRoom } from './pages/ControlRoom'
import { Home } from './pages/Home'
import { NotFound } from './pages/NotFound'
import { Record } from './pages/Record'
import { Report } from './pages/Report'
import { RiderMap } from './pages/RiderMap'

const PAGES: { to: string; label: string; icon: IconName }[] = [
  { to: '/', label: 'Home', icon: 'home' },
  { to: '/report', label: 'Report', icon: 'camera' },
  { to: '/record', label: 'Night check', icon: 'torch' },
  { to: '/control', label: 'Control room', icon: 'list' },
  { to: '/map', label: 'Rider map', icon: 'pin' },
]

export function App() {
  const { pathname } = useLocation()

  useEffect(() => {
    window.scrollTo(0, 0)
    const page = PAGES.find((p) => p.to === pathname || (p.to !== '/' && pathname.startsWith(`${p.to}/`)))
    document.title = page && page.to !== '/' ? `${page.label} | Pratyaksh` : 'Pratyaksh'
  }, [pathname])

  return (
    <>
      <a className="skip" href="#main">Skip to content</a>
      <header className="top">
        <div className="wrap top-row">
          <Link to="/" className="brand">Pratyaksh</Link>
          {/* One menu: a bar across the top on wide screens, tabs along the bottom on phones. */}
          <nav className="menu" aria-label="Main">
            {PAGES.map((p) => (
              <NavLink key={p.to} to={p.to} end={p.to === '/'}>
                <Icon name={p.icon} />
                <span>{p.label}</span>
              </NavLink>
            ))}
          </nav>
        </div>
      </header>
      <ServerWarning />
      <main id="main" tabIndex={-1}>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/report" element={<Report />} />
          <Route path="/record" element={<Record />} />
          <Route path="/record/:recordKey" element={<Record />} />
          <Route path="/control" element={<ControlRoom />} />
          <Route path="/control/new" element={<AddSite />} />
          <Route path="/map" element={<RiderMap />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </main>
    </>
  )
}
