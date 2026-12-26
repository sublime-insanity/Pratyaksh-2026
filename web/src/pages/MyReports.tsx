import { Link } from 'react-router'
import { useSession } from '../lib/session'
import { useFresh } from '../lib/useFresh'

type Mine = { id: string; kind: string; place: string; status: 'reported' | 'confirmed' | 'fixed' | 'dismissed'; received_at: string }

const KINDS: Record<string, string> = { pothole: 'Pothole', open_manhole: 'Open manhole', unsafe_road_work: 'Unsafe road work', not_sure: 'Hazard' }
const STEPS = {
  reported: { mark: 'reported', says: 'Waiting for an engineer to check it.' },
  confirmed: { mark: 'failed', says: 'Confirmed by an engineer, not fixed yet.' },
  fixed: { mark: 'proven', says: 'An engineer says it is fixed.' },
  dismissed: { mark: 'checked', says: 'An engineer looked and closed it.' },
}

export function MyReports() {
  const { me } = useSession()
  return (
    <div className="page day">
      <div className="wrap narrow">
        <h1>My reports</h1>
        {me?.name ? <List /> : (
          <div className="empty">
            <h2>Create an account to follow your reports</h2>
            <p>You can report hazards without one. With an account, you can see what became of them.</p>
            <Link className="button" to="/signin/rider">Sign in or create one</Link>
          </div>
        )}
      </div>
    </div>
  )
}

function List() {
  const { data, problem } = useFresh<Mine[]>('/reports/mine', 30_000)
  return (
    <>
      {problem && <p role="alert" className="problem">{problem}</p>}
      {data?.length === 0 && (
        <div className="empty">
          <h2>Nothing reported yet</h2>
          <p>Hazards you report while signed in appear here.</p>
          <Link className="button" to="/report">Report a hazard</Link>
        </div>
      )}
      <ul className="lines">
        {data?.map((r) => (
          <li key={r.id}>
            <span className={`mark ${STEPS[r.status].mark}`} aria-hidden="true" />
            <div>
              <strong>{KINDS[r.kind]}</strong>
              <p>{STEPS[r.status].says}</p>
              <p className="aside">{r.place && `${r.place}. `}Sent {new Date(r.received_at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })}</p>
            </div>
          </li>
        ))}
      </ul>
    </>
  )
}
