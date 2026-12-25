import { useEffect, useMemo, useRef, useState } from 'react'
import { StreetMap, type Place } from '../components/Map'
import { metresBetween, sayDistance } from '../lib/place'
import { useFresh } from '../lib/useFresh'

type Hazard = Place & { what: string; state: 'not_proven' | 'proven' | 'reported' | 'confirmed'; example: boolean }

const REFRESH_MS = 30_000
const WARN_WITHIN_M = 300 // about 27 seconds away at 40 km/h
const WARN_AGAIN_BEYOND_M = 600

const STATES = {
  not_proven: { mark: 'failed', sign: '!', says: 'Road work with no proof tonight. Slow down.', warn: true },
  confirmed: { mark: 'failed', sign: '!', says: 'Confirmed by an engineer, not fixed yet.', warn: true },
  reported: { mark: 'reported', sign: '?', says: 'Reported, not confirmed.', warn: true },
  proven: { mark: 'checked', sign: '•', says: 'Road work. Its reflectors were checked tonight. Still take care.', warn: false },
}

export function RiderMap() {
  const { data, problem } = useFresh<Hazard[]>('/map', REFRESH_MS)
  const [me, setMe] = useState<Place | null>(null)
  const [riding, setRiding] = useState(false)
  const [placeProblem, setPlaceProblem] = useState('')
  const warned = useRef(new Set<string>())

  const hazards = useMemo(
    () => (data ?? []).map((h) => ({ ...h, id: `${h.latitude},${h.longitude},${h.what}`, away: me ? metresBetween(me, h) : null })).sort((a, b) => (a.away ?? 0) - (b.away ?? 0)),
    [data, me],
  )
  const pins = useMemo(() => (data ?? []).map((h) => ({ latitude: h.latitude, longitude: h.longitude, mark: STATES[h.state].mark, sign: STATES[h.state].sign, title: `${h.what}. ${STATES[h.state].says}` })), [data])
  const near = riding ? hazards.find((h) => STATES[h.state].warn && h.away !== null && h.away <= WARN_WITHIN_M) : undefined

  useEffect(() => {
    if (!riding) return
    if (!window.isSecureContext || !navigator.geolocation) {
      setPlaceProblem('This browser can’t share your location here, so it can’t warn you.')
      return setRiding(false)
    }
    setPlaceProblem('')
    const watch = navigator.geolocation.watchPosition(
      ({ coords }) => { setPlaceProblem(''); setMe({ latitude: coords.latitude, longitude: coords.longitude }) },
      (error) => {
        setMe(null) // an old position could hide a hazard that is near now
        setPlaceProblem(error.code === error.PERMISSION_DENIED ? 'Location is switched off for this page, so it can’t warn you.' : 'Your location is lost, so warnings have stopped. Watch the road.')
        if (error.code === error.PERMISSION_DENIED) setRiding(false)
      },
      { enableHighAccuracy: true, maximumAge: 5_000, timeout: 20_000 },
    )
    return () => navigator.geolocation.clearWatch(watch)
  }, [riding])

  useEffect(() => {
    if (!riding) return
    for (const h of hazards) {
      if (h.away === null || !STATES[h.state].warn) continue
      if (h.away > WARN_AGAIN_BEYOND_M) warned.current.delete(h.id)
      else if (h.away <= WARN_WITHIN_M && !warned.current.has(h.id)) {
        warned.current.add(h.id)
        window.speechSynthesis?.speak(new SpeechSynthesisUtterance(`Slow down. ${h.what}, ${Math.max(10, Math.round(h.away / 10) * 10)} metres away.`))
      }
    }
  }, [hazards, riding])

  function startRiding() {
    // Phones only allow speech after a tap, so say something now.
    window.speechSynthesis?.speak(new SpeechSynthesisUtterance('Warnings are on.'))
    setRiding(true)
  }

  return (
    <div className="page night">
      <div className="wrap">
        <h1>Road works near you</h1>
        <p><strong>A clear map does not mean a clear road.</strong> Pratyaksh only knows about road works that were registered or reported, so keep watching the road.</p>
        <div role="alert">
          {near && <p className="alarm">Slow down. {near.what}, {sayDistance(near.away!)} away.</p>}
          {placeProblem && <p className="problem">{placeProblem}</p>}
          {problem && <p className="problem">{problem} {data ? 'This map may be out of date.' : 'The map can’t be shown.'}</p>}
        </div>
        <div className="actions">
          {riding
            ? <button type="button" className="button quiet" onClick={() => { setRiding(false); setMe(null); warned.current.clear() }}>Stop the warnings</button>
            : <button type="button" className="button" onClick={startRiding}>Warn me as I ride</button>}
        </div>
        <p className="aside">{riding ? 'Listening for hazards within 300 m. Keep this page open and don’t look at the phone while you ride.' : 'Start before you set off. It speaks when a hazard is within 300 m, while this page stays open.'}</p>
        <div className="map-split">
          <StreetMap label="Map of road works and hazards" pins={pins} me={me} />
          <section aria-labelledby="list-title">
            <h2 id="list-title">{me ? 'Nearest first' : 'All known hazards'}</h2>
            {data?.length === 0 && <p>None are registered or reported yet.</p>}
            <ul className="hazards">
              {hazards.map((h, i) => (
                <li key={h.id + i}>
                  <span className={`mark ${STATES[h.state].mark}`} aria-hidden="true">{STATES[h.state].sign}</span>
                  <div>
                    <strong>{h.what}</strong>
                    <p>{h.away !== null && `${sayDistance(h.away)} away. `}{STATES[h.state].says}</p>
                    {h.example && <span className="tag">Example</span>}
                  </div>
                </li>
              ))}
            </ul>
          </section>
        </div>
      </div>
    </div>
  )
}
