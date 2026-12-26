import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { WhereIsIt, type Chosen } from '../components/WhereIsIt'
import { call } from '../lib/api'
import { useFresh } from '../lib/useFresh'

export function AddSite() {
  const go = useNavigate()
  const contractors = useFresh<{ id: string; name: string }[]>('/contractors', 60_000)
  const [place, setPlace] = useState<Chosen | null>(null)
  const [crewSends, setCrewSends] = useState(false)
  const [problem, setProblem] = useState('')
  const [saving, setSaving] = useState(false)

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const number = (name: string) => Number(form.get(name))
    if (!crewSends && !place) return setProblem('Say where it is first: paste its location, use yours if you’re there, or let the crew send it.')
    if (place && !place.sure) return setProblem('Tap the exact spot on the map first, so riders are warned in the right place.')
    if (number('max_gap_m') >= number('width_m')) return setProblem('The widest gap must be smaller than the width.')
    setProblem('')
    setSaving(true)
    try {
      await call('/sites', {
        name: form.get('name'), contractor: form.get('contractor'), latitude: place?.latitude, longitude: place?.longitude,
        width_m: number('width_m'), max_gap_m: number('max_gap_m'), depth_m: number('depth_m'), deadline: form.get('deadline'),
        in_lane: form.get('in_lane') === 'yes', lit: form.get('lit') === 'yes',
      })
      go('/control')
    } catch (error) {
      setProblem((error as Error).message)
      setSaving(false)
    }
  }

  return (
    <div className="page wrap">
      <h1>Add a road work</h1>
      <p>From its first night, this site has to prove itself by the deadline.</p>
      <form className="form split" onSubmit={save}>
        {crewSends ? (
          <fieldset>
            <legend>Where is it?</legend>
            <p><strong>The guard’s phone will send the location.</strong> After saving, send the crew their link. When they open it at the site, their location comes to you to confirm.</p>
            <p className="problem">Until then, riders get no warning here.</p>
            <div className="actions"><button type="button" className="button outline" onClick={() => setCrewSends(false)}>Give the location now instead</button></div>
          </fieldset>
        ) : <WhereIsIt chosen={place} onChoose={setPlace} onLeaveToCrew={() => { setPlace(null); setCrewSends(true) }} />}
        <div className="fields">
          <label className="field"><span>Name people will recognise</span><input name="name" required minLength={3} maxLength={120} autoComplete="off" /></label>
          <label className="field"><span>Contractor</span><input name="contractor" list="contractors" required minLength={2} maxLength={120} autoComplete="off" aria-describedby="contractor-hint" /></label>
          <datalist id="contractors">{contractors.data?.map((c) => <option key={c.id} value={c.name} />)}</datalist>
          <p className="aside" id="contractor-hint">Pick one from the list, or type a new name to invite them.</p>
          <div className="pair">
            <label className="field"><span>Width facing riders, in metres</span><input name="width_m" type="number" inputMode="decimal" required min="0.3" max="60" step="0.1" defaultValue="5" /></label>
            <label className="field"><span>Widest gap allowed, in metres</span><input name="max_gap_m" type="number" inputMode="decimal" required min="0.1" max="30" step="0.1" defaultValue="1.5" /></label>
            <label className="field"><span>Depth, in metres</span><input name="depth_m" type="number" inputMode="decimal" required min="0" max="50" step="0.1" defaultValue="1" /></label>
            <label className="field"><span>Proof due by (6 pm to midnight)</span><input name="deadline" type="time" required min="18:00" max="23:59" defaultValue="20:00" /></label>
          </div>
          <YesNo name="in_lane" legend="Is it in the path of riders or walkers?" />
          <YesNo name="lit" legend="Is there a working street light?" />
          {problem && <p role="alert" className="problem">{problem}</p>}
          <div className="actions">
            <button type="submit" className="button" disabled={saving}>{saving ? 'Saving…' : 'Start watching this site'}</button>
            <Link to="/control" className="button outline">Cancel</Link>
          </div>
        </div>
      </form>
    </div>
  )
}

function YesNo({ name, legend }: { name: string; legend: string }) {
  return (
    <fieldset>
      <legend>{legend}</legend>
      <div className="choices">
        <label><input type="radio" name={name} value="yes" required /><span>Yes</span></label>
        <label><input type="radio" name={name} value="no" required /><span>No</span></label>
      </div>
    </fieldset>
  )
}
