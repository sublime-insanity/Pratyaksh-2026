import { useEffect, useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router'
import { Camera, type Check } from '../components/Camera'
import { CheckAnswer, type Answer } from '../components/CheckAnswer'
import { STATUSES, type Status } from '../components/Statuses'
import { call, NoAnswer } from '../lib/api'
import { findSpot } from '../lib/place'
import { useSession } from '../lib/session'
import { fetchVoice, say, stopVoice, unlockVoice, type Line } from '../lib/voice'

const STEPS = [
  { title: 'Wait until dark', text: 'A daytime video can’t show what riders see at night.' },
  { title: 'Stand where riders approach', text: 'Face the barriers from the road, not from inside the site.' },
  { title: 'Hold still while the torch blinks', text: 'The pattern changes every time, so an old video won’t pass.' },
]

type Assigned = { name: string; width_m: number; max_gap_m: number; status: Status; says: string; example: boolean; place: 'missing' | 'sent' | 'confirmed' }

const SPOKEN: Record<Answer['outcome'], Line> = { pass: 'passed', fail: 'failed', unknown: 'unclear' }

export function Record() {
  const { recordKey } = useParams()
  const { me } = useSession()
  const [site, setSite] = useState<Assigned | null>(null)
  const [linkProblem, setLinkProblem] = useState<Error | null>(null)
  const [tries, setTries] = useState(0)
  const [width, setWidth] = useState('3')
  const [gap, setGap] = useState('1')
  const [problem, setProblem] = useState('')
  const [filming, setFilming] = useState(false)
  const [answer, setAnswer] = useState<Answer | null>(null)
  const plan = { width_m: Number(width), max_gap_m: Number(gap) }

  useEffect(() => {
    setSite(null)
    setLinkProblem(null)
    if (!recordKey) return
    let left = false
    call<Assigned>(`/night-checks/for/${recordKey}`).then((s) => !left && setSite(s), (e) => !left && setLinkProblem(e))
    return () => { left = true }
  }, [recordKey, answer, tries])

  useEffect(() => stopVoice, [])

  /** Always from a tap, so the phone lets the voice speak later. */
  function film() {
    unlockVoice()
    fetchVoice()
    setAnswer(null)
    setFilming(true)
  }

  function start(event: FormEvent) {
    event.preventDefault()
    if (plan.max_gap_m >= plan.width_m) return setProblem('The widest gap must be smaller than the width.')
    setProblem('')
    film()
  }

  return (
    <div className="page night">
      <div className="wrap split">
        <div>
          <h1>{recordKey ? 'Record tonight’s proof' : 'Practise a night check'}</h1>
          {answer ? (
            <CheckAnswer answer={answer} onAgain={film} />
          ) : recordKey ? (
            linkProblem ? (
              <>
                <p role="alert" className="problem">{linkProblem.message}</p>
                {linkProblem instanceof NoAnswer && <button type="button" className="button" onClick={() => setTries(tries + 1)}>Try again</button>}
              </>
            ) : site ? (
              <section className="assigned" aria-labelledby="site-title">
                <h2 id="site-title">{site.name}</h2>
                {site.example && <p className="tag">Example</p>}
                <p className="tonight"><span className={`mark ${site.status}`} aria-hidden="true" /><strong>{STATUSES.find((s) => s.mark === site.status)!.name}</strong></p>
                <p>{site.says}</p>
                {site.place !== 'confirmed' && <SendPlace recordKey={recordKey} sent={site.place === 'sent'} onSent={setSite} />}
                {site.place !== 'missing' && (
                  <>
                    <p>Fit about {site.width_m} m of barriers in the picture. No gap may be wider than {site.max_gap_m} m.</p>
                    <button type="button" className="button" onClick={film}>Open the camera</button>
                  </>
                )}
              </section>
            ) : <p>Finding your road work…</p>
          ) : (
            <>
              <p>Recording for a real road work? Open it from My sites. Here you can practise on anything reflective, such as number plates or safety vests in a dark place.</p>
              <form className="form" onSubmit={start}>
                <div className="pair">
                  <label className="field">
                    <span>Width of the row, in metres</span>
                    <input type="number" inputMode="decimal" required min="0.3" max="60" step="0.1" value={width} onChange={(e) => setWidth(e.target.value)} />
                  </label>
                  <label className="field">
                    <span>Widest gap allowed, in metres</span>
                    <input type="number" inputMode="decimal" required min="0.1" max="30" step="0.1" value={gap} onChange={(e) => setGap(e.target.value)} />
                  </label>
                </div>
                {problem && <p role="alert" className="problem">{problem}</p>}
                <button type="submit" className="button">Open the camera</button>
                <p className="aside">Practice videos are kept on the Pratyaksh server so the checker can be improved.</p>
              </form>
            </>
          )}
          {recordKey && me?.role === 'contractor' && <p className="back"><Link to="/sites">Back to my sites</Link></p>}
        </div>
        <section aria-labelledby="steps-title">
          <h2 id="steps-title">How to record</h2>
          <ol className="steps">
            {STEPS.map((s) => (
              <li key={s.title}>
                <strong>{s.title}</strong>
                <span>{s.text}</span>
              </li>
            ))}
          </ol>
        </section>
      </div>
      {filming && <Camera ask={() => (recordKey ? call<Check>(`/night-checks/for/${recordKey}`, {}) : call<Check>('/night-checks/practice', plan))} onAnswer={(a) => { setAnswer(a); setFilming(false); say(SPOKEN[a.outcome]) }} onClose={() => { stopVoice(); setFilming(false) }} />}
    </div>
  )
}

/** The guard is standing at the road work, so their phone knows where it is better than anyone in the office. */
function SendPlace({ recordKey, sent, onSent }: { recordKey: string; sent: boolean; onSent: (site: Assigned) => void }) {
  const [sending, setSending] = useState(false)
  const [problem, setProblem] = useState('')

  async function send() {
    setSending(true)
    setProblem('')
    try {
      const { latitude, longitude, accuracy } = await findSpot('ask the engineer to add the location')
      onSent(await call<Assigned>(`/night-checks/for/${recordKey}/place`, { latitude, longitude, accuracy_m: accuracy }))
    } catch (error) {
      setProblem((error as Error).message)
    }
    setSending(false)
  }

  return (
    <div className="send-place">
      {sent
        ? <p role="status"><strong>Location sent.</strong> Riders are now warned here. The engineer will check the pin.</p>
        : <p><strong>First, show where this road work is.</strong> Stand right beside it, then send your phone’s location. It is sent once, only when you tap.</p>}
      <button type="button" className={sent ? 'button quiet' : 'button'} disabled={sending} onClick={send}>{sending ? 'Finding you…' : sent ? 'Send it again' : 'Send this location'}</button>
      {problem && <p role="alert" className="problem">{problem}</p>}
    </div>
  )
}
