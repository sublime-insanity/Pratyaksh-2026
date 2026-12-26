import { useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import type { Place } from '../components/Map'
import { CopyLink, Nights, nameOf } from '../components/SiteParts'
import { CheckPlace, GivePlace } from '../components/SitePlace'
import { Statuses, type Status } from '../components/Statuses'
import { call } from '../lib/api'
import { shrinkPhoto } from '../lib/photo'
import { useSession } from '../lib/session'
import { useFresh } from '../lib/useFresh'

type Level = 'critical' | 'high' | 'watch'
type Points = [number, string][]
type Site = {
  id: string; record_key: string; name: string; contractor: string; contractor_joined: boolean; status: Status; says: string; needs_someone: boolean; handled_by: string | null
  nights: { night: string; status: Status }[]; level: Level; points: Points; picture: string | null; example: boolean
  place: 'missing' | 'sent' | 'confirmed'; latitude: number | null; longitude: number | null; accuracy_m: number | null
  log: { what: string; officer: string; note: string; at: string }[]
}
type Report = {
  id: string; kind: string; place: string; note: string; status: 'reported' | 'confirmed'; seen: string | null; latitude: number | null; longitude: number | null
  received_at: string; photo: string; level: Level; points: Points; example: boolean
}

const REFRESH_MS = 2_000 // engineers share this list, so they need to see each other's actions
const LEVELS = { critical: 'Critical', high: 'High', watch: 'Watch' }
const KINDS: Record<string, string> = { pothole: 'Pothole', open_manhole: 'Open manhole', unsafe_road_work: 'Unsafe road work', not_sure: 'Hazard not named' }
const DONE: Record<string, string> = { added: 'Added by', excused: 'Excused by', handling: 'Being handled by', closed: 'Closed by', located: 'Location sent by', placed: 'Location confirmed by' }
const when = (iso: string) => new Date(iso).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })

export function ControlRoom() {
  const { me } = useSession()
  const sites = useFresh<Site[]>('/sites', REFRESH_MS)
  const reports = useFresh<Report[]>('/reports', REFRESH_MS)
  const alerts = sites.data?.filter((s) => s.needs_someone && !s.handled_by).length ?? 0
  const unplaced = sites.data?.filter((s) => s.place === 'missing').length ?? 0
  const unchecked = sites.data?.filter((s) => s.place === 'sent').length ?? 0
  const waiting = alerts + unplaced + unchecked

  useEffect(() => {
    document.title = `${waiting ? `(${waiting}) ` : ''}Control room | Pratyaksh`
  }, [waiting])

  return (
    <div className="page day">
      <div className="wrap">
        <h1>Tonight’s open road works</h1>
        <div role="status">
          {alerts > 0 && <p className="alarm">{alerts === 1 ? '1 site needs' : `${alerts} sites need`} someone now.{!unplaced && ' The rider map shows a warning.'}</p>}
          {unplaced > 0 && <p className="alarm">{unplaced === 1 ? '1 road work has' : `${unplaced} road works have`} no location yet, so riders aren’t warned there.</p>}
          {unchecked > 0 && <p className="problem">{unchecked === 1 ? '1 location' : `${unchecked} locations`} from a crew to check.</p>}
          {sites.data && waiting === 0 && (
            <p>{sites.data.length ? 'No new alerts. This does not mean the sites are safe.' : 'Nothing is being watched yet.'}</p>)}
        </div>
        <div className="actions">
          <Link to="/control/new" className="button">Add a road work</Link>
        </div>
        <p className="aside">Signed in as {me?.name}. Your name is saved with everything you do here.</p>
        {sites.problem && <p role="alert" className="problem">{sites.problem} This list may be out of date.</p>}
        {sites.data?.length === 0 && (
          <div className="empty">
            <h2>No road works are registered yet</h2>
            <p>Add every open road work here. Each one then has to prove itself every night.</p>
          </div>
        )}
        {!!sites.data?.length && <ul className="cards">{sites.data.map((s) => <SiteCard key={s.id} site={s} reload={sites.load} />)}</ul>}

        <section aria-labelledby="reports-title">
          <h2 id="reports-title">Reports from people</h2>
          {reports.problem && <p role="alert" className="problem">{reports.problem} This list may be out of date.</p>}
          {reports.data && (reports.data.length
            ? <ul className="cards">{reports.data.map((r) => <ReportCard key={r.id} report={r} reload={reports.load} />)}</ul>
            : <p>No open reports.</p>)}
        </section>

        <section aria-labelledby="status-title">
          <h2 id="status-title">What each result means</h2>
          <Statuses />
        </section>
      </div>
    </div>
  )
}

function SiteCard({ site, reload }: { site: Site; reload: () => Promise<void> }) {
  const { problem, busy, act } = useAction(reload)
  const path = `/sites/${site.id}`
  const place = ({ latitude, longitude }: Place) => act(() => call(`${path}/place`, { latitude, longitude }))

  return (
    <li className={`card ${site.level}`}>
      <div className="card-top">
        <h3>{site.name}</h3>
        <Urgency level={site.level} example={site.example} />
      </div>
      <p className="tonight"><span className={`mark ${site.status}`} aria-hidden="true" /><strong>{nameOf(site.status)}</strong></p>
      <p>{site.says}</p>
      <Nights nights={site.nights} />
      {site.handled_by
        ? <p>Being handled by {site.handled_by}.</p>
        : site.needs_someone && <button type="button" className="button" disabled={busy} onClick={() => act(() => call(`${path}/handling`, {}))}>I’m handling this</button>}
      {problem && <p role="alert" className="problem">{problem}</p>}
      {!site.contractor_joined && <p className="aside">{site.contractor} hasn’t joined yet. <Link to="/contractors">Get their joining link</Link></p>}
      {site.place === 'missing' && (
        <>
          <p className="problem">No location yet, so riders aren’t warned here. Send the crew this link: their phone gives the location.</p>
          <CopyLink path={`/record/${site.record_key}`} />
        </>
      )}
      {site.place === 'sent' && site.latitude !== null && site.longitude !== null && (
        <CheckPlace sent={{ latitude: site.latitude, longitude: site.longitude }} accuracy={site.accuracy_m} busy={busy} onPlace={place} />
      )}
      <details>
        <summary>Details and actions</summary>
        <div className="more">
          {site.place === 'missing' && <GivePlace busy={busy} onPlace={place} />}
          <Reasons points={site.points} />
          {site.picture && <figure><img src={site.picture} alt="Torch off, torch on, and what shone back" /><figcaption>Torch off, torch on, and what shone back</figcaption></figure>}
          {site.place !== 'missing' && (
            <div>
              <h4>Link for the crew</h4>
              <p>For a guard at the site who has no account. It opens the recording page for this site only. {site.contractor} can also record after signing in.</p>
              <CopyLink path={`/record/${site.record_key}`} />
            </div>
          )}
          {site.status !== 'excused' && (
            <AskWhy title="Excuse tonight" hint="The night still counts as not proven, and your name stays on it." label="Reason" button="Excuse tonight" busy={busy}
              onSend={(reason) => act(() => call(`${path}/excuse`, { reason }))} />
          )}
          <AskPhoto title="Close this road work" hint="Only when the road is fully restored. Add a photo of the finished road." button="Close it" busy={busy}
            onSend={(form) => act(() => call(`${path}/close`, form))} />
          <div>
            <h4>Record</h4>
            <ul className="log">{site.log.map((l) => <li key={l.at + l.what}>{when(l.at)}: {DONE[l.what] ?? l.what} {l.officer}{l.note && `. ${l.note}`}</li>)}</ul>
          </div>
        </div>
      </details>
    </li>
  )
}

function ReportCard({ report, reload }: { report: Report; reload: () => Promise<void> }) {
  const { problem, busy, act } = useAction(reload)
  const path = `/reports/${report.id}`
  return (
    <li className={`card ${report.level}`}>
      <div className="card-top">
        <h3>{KINDS[report.kind]}</h3>
        <Urgency level={report.level} example={report.example} />
      </div>
      <p><strong>{report.status === 'confirmed' ? 'Confirmed by an engineer' : 'Reported, not confirmed'}</strong> {when(report.received_at)}</p>
      <p>{report.place || 'No description of the place'}</p>
      {report.note && <p>“{report.note}”</p>}
      {report.seen === 'pothole' && <p>The photo check sees a pothole.</p>}
      <details>
        <summary>Photo and actions</summary>
        <div className="more">
          <figure><img src={report.photo} alt="Photo sent with this report" loading="lazy" /></figure>
          {report.latitude !== null && <a className="button outline" target="_blank" rel="noreferrer" href={`https://www.openstreetmap.org/?mlat=${report.latitude}&mlon=${report.longitude}#map=18/${report.latitude}/${report.longitude}`}>Open the place on a map</a>}
          <Reasons points={report.points} />
          {report.status === 'reported' ? (
            <>
              <button type="button" className="button" disabled={busy} onClick={() => act(() => call(`${path}/confirm`, {}))}>Confirm this hazard</button>
              <AskWhy title="Not a hazard?" hint="This takes it off the rider map." label="Reason" button="Dismiss the report" busy={busy} onSend={(reason) => act(() => call(`${path}/dismiss`, { reason }))} />
            </>
          ) : (
            <AskPhoto title="Fixed?" hint="Riders are warned until you add a photo of the repaired road." button="Mark as fixed" busy={busy} onSend={(form) => act(() => call(`${path}/fixed`, form))} />
          )}
          {problem && <p role="alert" className="problem">{problem}</p>}
        </div>
      </details>
    </li>
  )
}

function useAction(reload: () => Promise<void>) {
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')
  async function act(send: () => Promise<unknown>) {
    setBusy(true)
    setProblem('')
    try {
      await send()
    } catch (error) {
      setProblem((error as Error).message)
    }
    await reload()
    setBusy(false)
  }
  return { busy, problem, act }
}

function Urgency({ level, example }: { level: Level; example: boolean }) {
  return <p className="tags">{example && <span className="tag">Example</span>}<span className={`tag ${level}`}>{LEVELS[level]}</span></p>
}

function Reasons({ points }: { points: Points }) {
  return (
    <div>
      <h4>Why it’s ranked here</h4>
      <ul className="log">{points.map(([n, why]) => <li key={why}>{why}: {n} points</li>)}</ul>
    </div>
  )
}

type Asking = { title: string; hint: string; button: string; busy: boolean }

function AskWhy({ title, hint, label, button, busy, onSend }: Asking & { label: string; onSend: (reason: string) => void }) {
  return (
    <form onSubmit={(e: FormEvent<HTMLFormElement>) => { e.preventDefault(); onSend(String(new FormData(e.currentTarget).get('reason'))) }}>
      <h4>{title}</h4>
      <p>{hint}</p>
      <label className="field"><span>{label}</span><input name="reason" required minLength={3} maxLength={300} autoComplete="off" /></label>
      <button type="submit" className="button outline" disabled={busy}>{button}</button>
    </form>
  )
}

function AskPhoto({ title, hint, button, busy, onSend }: Asking & { onSend: (form: FormData) => void }) {
  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    form.set('photo', await shrinkPhoto(form.get('photo') as File), 'finished.jpg')
    onSend(form)
  }
  return (
    <form onSubmit={send}>
      <h4>{title}</h4>
      <p>{hint}</p>
      <label className="field"><span>Photo</span><input type="file" name="photo" accept="image/*" required /></label>
      <button type="submit" className="button outline" disabled={busy}>{button}</button>
    </form>
  )
}
