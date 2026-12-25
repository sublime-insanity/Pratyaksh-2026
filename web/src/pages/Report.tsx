import { useEffect, useState, type FormEvent } from 'react'
import { Icon } from '../components/Icon'
import { call } from '../lib/api'
import { shrinkPhoto } from '../lib/photo'

const KINDS = [
  { value: 'pothole', label: 'Pothole' },
  { value: 'open_manhole', label: 'Open manhole' },
  { value: 'unsafe_road_work', label: 'Unsafe road work' },
  { value: 'not_sure', label: 'Something else, or not sure' },
]

const SEEN = {
  pothole: 'a pothole',
  not_sure: '',
}

type Seen = keyof typeof SEEN

function photoCheck(kind: string, seen: Seen) {
  if (seen === 'not_sure') return 'The photo check isn’t sure what your picture shows. It only knows potholes so far, so an engineer needs to look.'
  if (seen === kind) return `The photo check also sees ${SEEN[seen]} in your picture.`
  return `The photo check sees ${SEEN[seen]} in your picture. Your own answer is kept as well.`
}

type Spot = { latitude: number; longitude: number; accuracy: number }

function findSpot(): Promise<Spot> {
  return new Promise((done, failed) => {
    if (!window.isSecureContext || !navigator.geolocation) return failed(new Error('This browser can’t share your location here. Describe the place instead.'))
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => done({ latitude: coords.latitude, longitude: coords.longitude, accuracy: coords.accuracy }),
      (error) => failed(new Error(error.code === error.PERMISSION_DENIED
        ? 'Location is switched off for this page. Allow it in your browser, or describe the place instead.'
        : 'Your location couldn’t be found. Try again outdoors, or describe the place instead.')),
      { enableHighAccuracy: true, timeout: 15_000, maximumAge: 0 },
    )
  })
}

export function Report() {
  const [photo, setPhoto] = useState<File | null>(null)
  const [preview, setPreview] = useState('')
  const [spot, setSpot] = useState<Spot | null>(null)
  const [finding, setFinding] = useState(false)
  const [spotProblem, setSpotProblem] = useState('')
  const [problem, setProblem] = useState('')
  const [sending, setSending] = useState(false)
  const [sent, setSent] = useState<{ kind: string; seen: Seen } | null>(null)

  useEffect(() => {
    if (!photo) return setPreview('')
    const address = URL.createObjectURL(photo)
    setPreview(address)
    return () => URL.revokeObjectURL(address)
  }, [photo])

  async function locate() {
    setFinding(true)
    setSpotProblem('')
    try {
      setSpot(await findSpot())
    } catch (error) {
      setSpot(null)
      setSpotProblem((error as Error).message)
    }
    setFinding(false)
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    if (!photo) return setProblem('Add a photo of the hazard first.')
    if (!spot && !String(form.get('place')).trim()) return setProblem('Say where it is: use your location or describe the place.')
    setProblem('')
    setSending(true)
    try {
      form.set('photo', await shrinkPhoto(photo), 'hazard.jpg')
      if (spot) {
        form.set('latitude', String(spot.latitude))
        form.set('longitude', String(spot.longitude))
        form.set('accuracy_m', String(spot.accuracy))
      }
      const { seen } = await call<{ seen: Seen }>('/reports', form)
      setSent({ kind: String(form.get('kind')), seen })
      window.scrollTo(0, 0)
    } catch (error) {
      setProblem((error as Error).message)
    }
    setSending(false)
  }

  if (sent) {
    return (
      <div className="page wrap narrow">
        <h1>Thank you. It’s reported.</h1>
        <p>It is saved as “reported, not confirmed”. No engineer has checked it yet, so please don’t rely on it being fixed. If someone is in danger right now, call 112.</p>
        <p>{photoCheck(sent.kind, sent.seen)}</p>
        <button type="button" className="button" onClick={() => { setPhoto(null); setSpot(null); setSent(null) }}>Report another hazard</button>
      </div>
    )
  }

  return (
    <div className="page wrap">
      <h1>Report a hazard</h1>
      <p>Stop somewhere safe first. Don’t step into traffic for a photo.</p>
      <form className="form split" onSubmit={submit}>
        <div>
          <label className="photo">
            <input type="file" name="photo" accept="image/*" capture="environment" onChange={(e) => setPhoto(e.target.files?.[0] ?? null)} />
            {preview ? <img src={preview} alt="The photo you added" /> : <Icon name="camera" />}
            <strong>{photo ? 'Change the photo' : 'Add a photo'}</strong>
          </label>
          <p className="aside">Try not to include people’s faces or number plates.</p>
        </div>
        <div className="fields">
          <fieldset>
            <legend>What is it?</legend>
            <div className="choices">
              {KINDS.map((k) => (
                <label key={k.value}>
                  <input type="radio" name="kind" value={k.value} required />
                  <span>{k.label}</span>
                </label>
              ))}
            </div>
          </fieldset>
          <fieldset>
            <legend>Where is it?</legend>
            <button type="button" className="button outline" onClick={locate} disabled={finding}>
              <Icon name="pin" />{finding ? 'Finding you…' : spot ? 'Find my location again' : 'Use my location'}
            </button>
            <p className="aside" aria-live="polite">
              {spot ? `Location found, to within about ${Math.max(1, Math.round(spot.accuracy))} m.` : spotProblem}
            </p>
            <label className="field">
              <span>{spot ? 'Nearby landmark (optional)' : 'Or describe the place'}</span>
              <input type="text" name="place" maxLength={200} autoComplete="off" />
            </label>
          </fieldset>
          <label className="field">
            <span>Anything else? (optional)</span>
            <textarea name="note" rows={2} maxLength={500} />
          </label>
          {problem && <p role="alert" className="problem">{problem}</p>}
          <button type="submit" className="button" disabled={sending}>{sending ? 'Sending…' : 'Send the report'}</button>
        </div>
      </form>
    </div>
  )
}
