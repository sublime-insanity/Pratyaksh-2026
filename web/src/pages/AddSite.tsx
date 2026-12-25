import { useMemo, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { EngineerGate } from '../components/EngineerGate'
import { Icon } from '../components/Icon'
import { StreetMap, type Place } from '../components/Map'
import { call, type Engineer } from '../lib/api'
import { findSpot } from '../lib/place'

export function AddSite() {
  return <EngineerGate title="Add a road work">{(engineer) => <Form engineer={engineer} />}</EngineerGate>
}

function Form({ engineer }: { engineer: Engineer }) {
  const go = useNavigate()
  const [place, setPlace] = useState<Place | null>(null)
  const [placeProblem, setPlaceProblem] = useState('')
  const [problem, setProblem] = useState('')
  const [saving, setSaving] = useState(false)
  const pins = useMemo(() => (place ? [{ ...place, mark: 'silent', sign: '!', title: 'The road work is here' }] : []), [place])

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const number = (name: string) => Number(form.get(name))
    if (!place) return setProblem('Show where it is: tap the map or use your location.')
    if (number('max_gap_m') >= number('width_m')) return setProblem('The widest gap must be smaller than the width.')
    setProblem('')
    setSaving(true)
    try {
      await call('/sites', {
        officer: engineer.name, name: form.get('name'), contractor: form.get('contractor'), latitude: place.latitude, longitude: place.longitude,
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
      <p>From its first night, this site has to prove itself by the deadline. Until it does, riders are warned.</p>
      <form className="form split" onSubmit={save}>
        <fieldset>
          <legend>Where is it?</legend>
          <StreetMap label="Tap the map to place the road work" pins={pins} onPick={setPlace} />
          <button type="button" className="button outline" onClick={() => { setPlaceProblem(''); findSpot().then(setPlace, (e) => setPlaceProblem(e.message)) }}><Icon name="pin" />Use my location</button>
          <p className="aside" aria-live="polite">{placeProblem || (place ? `Placed at ${place.latitude.toFixed(5)}, ${place.longitude.toFixed(5)}.` : 'Zoom in and tap the exact spot.')}</p>
        </fieldset>
        <div className="fields">
          <label className="field"><span>Name people will recognise</span><input name="name" required minLength={3} maxLength={120} autoComplete="off" /></label>
          <label className="field"><span>Contractor</span><input name="contractor" required minLength={2} maxLength={120} autoComplete="off" /></label>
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
