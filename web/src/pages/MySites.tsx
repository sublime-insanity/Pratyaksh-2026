import { Link } from 'react-router'
import { CopyLink, nameOf, Nights, type Night } from '../components/SiteParts'
import type { Status } from '../components/Statuses'
import { useSession } from '../lib/session'
import { useFresh } from '../lib/useFresh'

type Site = {
  id: string; record_key: string; name: string; width_m: number; max_gap_m: number; status: Status; says: string; needs_someone: boolean
  nights: Night[]; picture: string | null; place: 'missing' | 'sent' | 'confirmed'; example: boolean
}

/** A contractor's own road works, and nobody else's. */
export function MySites() {
  const { me } = useSession()
  const { data, problem } = useFresh<Site[]>('/my-sites', 15_000)
  const late = data?.filter((s) => s.needs_someone).length ?? 0

  return (
    <div className="page day">
      <div className="wrap">
        <h1>My sites tonight</h1>
        <p>{me?.name}. Each site needs a new video every night, before its deadline.</p>
        <div role="status">
          {late > 0 && <p className="alarm">{late === 1 ? '1 site has' : `${late} sites have`} no good proof tonight. The engineer has been alerted.</p>}
        </div>
        {problem && <p role="alert" className="problem">{problem} This list may be out of date.</p>}
        {data?.length === 0 && (
          <div className="empty">
            <h2>You have no open sites</h2>
            <p>When an engineer registers a road work for you, it appears here.</p>
          </div>
        )}
        {!!data?.length && (
          <ul className="cards">
            {data.map((s) => (
              <li key={s.id} className={`card ${s.needs_someone ? 'high' : ''}`}>
                <div className="card-top">
                  <h2 className="card-title">{s.name}</h2>
                  {s.example && <p className="tags"><span className="tag">Example</span></p>}
                </div>
                <p className="tonight"><span className={`mark ${s.status}`} aria-hidden="true" /><strong>{nameOf(s.status)}</strong></p>
                <p>{s.says}</p>
                {s.place === 'missing' && <p className="problem">First, send this site’s location from your phone.</p>}
                <Nights nights={s.nights} />
                <Link to={`/record/${s.record_key}`} className={s.status === 'proven' ? 'button outline' : 'button'}>{s.place === 'missing' ? 'Send the location' : s.status === 'proven' ? 'Record again' : 'Record tonight’s proof'}</Link>
                <details>
                  <summary>Send it to a guard</summary>
                  <div className="more">
                    <div>
                      <p>The guard needs no account. This link opens the recording page for this site only.</p>
                      <CopyLink path={`/record/${s.record_key}`} />
                    </div>
                  </div>
                </details>
                {s.picture && (
                  <details>
                    <summary>What the last video showed</summary>
                    <div className="more"><figure><img src={s.picture} alt="Torch off, torch on, and what shone back" /><figcaption>Torch off, torch on, and what shone back</figcaption></figure></div>
                  </details>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}
