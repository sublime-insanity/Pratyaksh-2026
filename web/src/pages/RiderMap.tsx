import { useEffect, useMemo, useRef, useState } from 'react'
import { StreetMap, type Pin, type Place } from '../components/Map'
import { FARTHEST_M, metresBetween, NEARBY_M, sayDistance, type Spot } from '../lib/place'
import { useFresh } from '../lib/useFresh'
import { distanceLine, fetchVoice, say, stopVoice, type Line } from '../lib/voice'

type Kind = 'road_work' | 'pothole' | 'open_manhole' | 'unsafe_road_work' | 'not_sure'
type Hazard = Place & { what: string; kind: Kind; state: 'not_proven' | 'proven' | 'reported' | 'confirmed'; example: boolean }

const REFRESH_MS = 30_000
const WARN_WITHIN_M = 300 // about 27 seconds away at 40 km/h
const WARN_AGAIN_BEYOND_M = 600
const LOST_AFTER_MS = 5_000 // signals drop for a moment all the time
const ROUGH_M = 200 // beyond this, distances could mislead

/** Names are typed by people, so the recorded voice says what kind of hazard it is. The name is on the screen. */
const SPOKEN: Record<Kind, Line> = { road_work: 'road-work', pothole: 'pothole', open_manhole: 'open-manhole', unsafe_road_work: 'unsafe-road-work', not_sure: 'road-hazard' }

const STATES = {
  not_proven: { mark: 'failed', sign: '!', says: 'Road work with no proof tonight. Slow down.', warn: true },
  confirmed: { mark: 'failed', sign: '!', says: 'Confirmed by an engineer, not fixed yet.', warn: true },
  reported: { mark: 'reported', sign: '?', says: 'Reported, not confirmed.', warn: true },
  proven: { mark: 'checked', sign: '•', says: 'Road work. Its reflectors were checked tonight. Still take care.', warn: false },
}

export function RiderMap() {
  const { data, problem } = useFresh<Hazard[]>('/map', REFRESH_MS)
  const [me, setMe] = useState<Spot | null>(null)
  const [area, setArea] = useState<Spot | null>(null) // where they last were, so a lost signal doesn't empty the map
  const [everywhere, setEverywhere] = useState(false) // for people who can't share their location
  const [locating, setLocating] = useState(false)
  const [riding, setRiding] = useState(false)
  const [placeProblem, setPlaceProblem] = useState('')
  const [talking, setTalking] = useState(0) // lines being said or waiting
  const warned = useRef(new Set<string>())
  const lost = useRef(false) // said out loud, so its return is too
  const losing = useRef<number | undefined>(undefined)

  const hazards = useMemo(
    () => (data ?? []).map((h) => ({ ...h, id: `${h.latitude},${h.longitude},${h.what}`, away: me ? metresBetween(me, h) : null })).sort((a, b) => (a.away ?? 0) - (b.away ?? 0)),
    [data, me],
  )
  // Only what is shown is limited. Warnings look at every hazard. A rough position widens the limit, so it can't hide something near.
  const shown = area ? hazards.filter((h) => metresBetween(area, h) <= FARTHEST_M + area.accuracy) : everywhere ? hazards : []
  const pinned = JSON.stringify(shown.map((h) => ({ latitude: h.latitude, longitude: h.longitude, mark: STATES[h.state].mark, sign: STATES[h.state].sign, title: `${h.what}. ${STATES[h.state].says}` }))
    .sort((a, b) => a.latitude - b.latitude || a.longitude - b.longitude || a.title.localeCompare(b.title)))
  const pins = useMemo<Pin[]>(() => JSON.parse(pinned), [pinned]) // redrawn only when a pin changes, not at every step
  const near = riding ? hazards.find((h) => STATES[h.state].warn && h.away !== null && h.away <= WARN_WITHIN_M) : undefined

  const nearby = shown.filter((h) => h.away !== null && h.away <= NEARBY_M)
  const farther = shown.filter((h) => !nearby.includes(h))

  useEffect(() => {
    // Someone who allowed it before sees where they are at once. Nobody is asked before they tap.
    let left = false
    navigator.permissions?.query({ name: 'geolocation' }).then((p) => { if (!left && p.state === 'granted') setLocating(true) }, () => {})
    return () => { left = true }
  }, [])

  /** One after another, so nothing ever cuts off a warning. */
  const waiting = useRef(Promise.resolve())
  const round = useRef(0)
  function tell(...lines: Line[]) {
    const mine = round.current
    setTalking((n) => n + 1)
    waiting.current = waiting.current.then(async () => {
      if (mine === round.current) await say(...lines)
      setTalking((n) => n - 1)
    })
  }
  function hush() {
    round.current++
    stopVoice()
  }

  const isRiding = useRef(false)
  isRiding.current = riding
  useEffect(() => hush, [])

  useEffect(() => {
    if (!riding) return
    // A phone that locks its screen would stop the warnings without a word.
    let lock: WakeLockSentinel | undefined
    let over = false
    const keepAwake = () => {
      if (document.hidden) return
      navigator.wakeLock?.request('screen').then((got) => { if (over) got.release(); else lock = got }, () => {})
    }
    keepAwake()
    document.addEventListener('visibilitychange', keepAwake) // the phone drops it when the page is hidden
    return () => {
      over = true
      document.removeEventListener('visibilitychange', keepAwake)
      lock?.release()
    }
  }, [riding])

  function stopLocating() {
    setLocating(false)
    setRiding(false)
    setMe(null)
    setArea(null)
    warned.current.clear()
  }

  useEffect(() => {
    if (!locating) return
    if (!window.isSecureContext || !navigator.geolocation) {
      setPlaceProblem('This browser can’t share your location here, so it can’t show where you are or warn you.')
      return stopLocating()
    }
    setPlaceProblem('')
    const watch = navigator.geolocation.watchPosition(
      ({ coords }) => {
        if (lost.current && isRiding.current) tell('warnings-on')
        lost.current = false
        clearTimeout(losing.current)
        losing.current = undefined
        const here = { latitude: coords.latitude, longitude: coords.longitude, accuracy: coords.accuracy }
        setPlaceProblem('')
        setMe(here)
        setArea(here)
      },
      (error) => {
        setMe(null) // an old position could hide a hazard that is near now
        const denied = error.code === error.PERMISSION_DENIED
        setPlaceProblem(denied
          ? 'Location is switched off for this page, so it can’t show where you are or warn you. Allow it in your browser’s site settings.'
          : 'Your location is lost, so distances and warnings have stopped. Watch the road.')
        const announce = () => {
          if (!lost.current && isRiding.current) tell('location-lost')
          lost.current = isRiding.current
        }
        if (denied) {
          announce()
          stopLocating()
        } else losing.current ??= window.setTimeout(announce, LOST_AFTER_MS)
      },
      { enableHighAccuracy: true, maximumAge: 5_000, timeout: 20_000 },
    )
    return () => {
      navigator.geolocation.clearWatch(watch)
      clearTimeout(losing.current)
      losing.current = undefined
    }
  }, [locating])

  useEffect(() => {
    if (!riding || talking) return
    for (const h of hazards) {
      if (h.away === null || !STATES[h.state].warn) continue
      if (h.away > WARN_AGAIN_BEYOND_M) warned.current.delete(h.id)
      else if (h.away <= WARN_WITHIN_M && !warned.current.has(h.id)) {
        warned.current.add(h.id)
        return tell(SPOKEN[h.kind] ?? 'road-hazard', distanceLine(h.away)) // the nearest first, then the next with its distance by then
      }
    }
  }, [hazards, riding, talking])

  useEffect(() => {
    if (riding && problem) tell('out-of-date')
  }, [riding, !problem])

  function startRiding() {
    tell('warnings-on') // phones only allow sound that starts with a tap
    fetchVoice()
    lost.current = false
    setLocating(true)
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
            ? <button type="button" className="button quiet" onClick={() => { setRiding(false); warned.current.clear(); hush(); tell('warnings-off') }}>Stop the warnings</button>
            : <button type="button" className="button" onClick={startRiding}>Warn me as I ride</button>}
          {!riding && (locating
            ? <button type="button" className="button quiet" onClick={() => { stopLocating(); setPlaceProblem('') }}>Hide my location</button>
            : <button type="button" className="button quiet" onClick={() => setLocating(true)}>Show where I am</button>)}
        </div>
        <p className="aside">{riding ? 'Listening for hazards within 300 m. The screen stays on. Keep this page open and don’t look at the phone while you ride.' : 'Start before you set off. It speaks when a hazard is within 300 m, while this page stays open.'} Your location is never sent to Pratyaksh.</p>
        {area || everywhere ? (
          <div className="map-split">
            <StreetMap label="Map of road works and hazards" pins={pins} me={me} />
            <section aria-labelledby="list-title">
              <h2 id="list-title">{me ? `Within ${NEARBY_M / 1000} km of you` : area ? 'Near where you last were' : 'All known hazards'}</h2>
              {me && me.accuracy > ROUGH_M && <p className="problem">Your position is only known to within about {sayDistance(me.accuracy)}, so these distances may be wrong.</p>}
              {data?.length === 0 && <p>None are registered or reported yet.</p>}
              {me && !!data?.length && !nearby.length && <p>None are known here. That doesn’t mean the road is clear.</p>}
              <HazardList hazards={me ? nearby : shown} />
              {me && farther.length > 0 && (
                <>
                  <h3>Farther away</h3>
                  <HazardList hazards={farther} />
                </>
              )}
              {area && <p className="aside">Only hazards within about {FARTHEST_M / 1000} km are shown. The list changes as you move.</p>}
            </section>
          </div>
        ) : locating ? <p role="status">Finding where you are…</p> : (
          <section className="ask-place" aria-labelledby="ask-title">
            <h2 id="ask-title">See what’s near you</h2>
            <p>Press “Show where I am” to see hazards within about {FARTHEST_M / 1000} km.</p>
            <button type="button" className="text-button" onClick={() => setEverywhere(true)}>Can’t share your location? See every known hazard</button>
          </section>
        )}
      </div>
    </div>
  )
}

function HazardList({ hazards }: { hazards: (Hazard & { id: string; away: number | null })[] }) {
  return (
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
  )
}
