import { useId, useMemo, useRef, useState } from 'react'
import { call } from '../lib/api'
import { findSpot } from '../lib/place'
import { Icon } from './Icon'
import { STREET_VIEW, StreetMap, type Place } from './Map'

/** `sure` is false while the spot is only roughly known. The person then has to tap the exact spot. */
export type Chosen = Place & { sure: boolean }

const GOOD_ENOUGH_M = 50
/** A rough spot is left out, or finding it again from the box would make it look exact. */
const written = (p: Chosen) => (p.sure ? `${p.latitude.toFixed(6)}, ${p.longitude.toFixed(6)}` : '')

/** Finds a road work from a location someone already has. The map is for checking it, not for searching. */
export function WhereIsIt({ chosen, onChoose, onLeaveToCrew }: { chosen: Chosen | null; onChoose: (place: Chosen | null) => void; onLeaveToCrew?: () => void }) {
  const hint = useId()
  const [text, setText] = useState('')
  const [says, setSays] = useState('')
  const [problem, setProblem] = useState('')
  const [looking, setLooking] = useState(false)
  const [byHand, setByHand] = useState(false)
  const latest = useRef(0)
  const pins = useMemo(() => (chosen ? [{ ...chosen, mark: 'silent', sign: '!', title: 'The road work is here' }] : []), [chosen])

  /** An old spot never stays on the map after a new one was asked for, and a slow answer never replaces a newer one. */
  async function look(find: () => Promise<{ place: Chosen; says: string }>) {
    const mine = ++latest.current
    onChoose(null)
    setSays('')
    setProblem('')
    setLooking(true)
    try {
      const found = await find()
      if (mine !== latest.current) return
      onChoose(found.place)
      setText(written(found.place))
      setSays(found.says)
    } catch (error) {
      if (mine !== latest.current) return
      setProblem((error as Error).message)
    }
    setLooking(false)
  }

  const read = (pasted: string) => look(async () => {
    if (!pasted.trim()) throw new Error('Paste a location first.')
    const { exact, ...place } = await call<Place & { exact: boolean }>('/places/find', { text: pasted })
    return {
      place: { ...place, sure: exact },
      says: exact ? 'Found it. Check the pin, and tap the map if it should move.' : 'This link only shows the area. Tap the exact spot on the map.',
    }
  })

  const useMine = () => look(async () => {
    const { accuracy, ...place } = await findSpot('paste a location instead')
    const sure = accuracy <= GOOD_ENOUGH_M
    const metres = Math.max(1, Math.round(accuracy))
    return {
      place: { ...place, sure },
      says: sure ? `Found you, to within about ${metres} m. Tap the map if the pin should move.` : `This device only knows your location to within about ${metres} m. Tap the exact spot on the map, or paste a location.`,
    }
  })

  function tapped(place: Place, zoom: number) {
    latest.current++
    setLooking(false)
    setProblem('')
    const sure = zoom >= STREET_VIEW - 1
    onChoose({ ...place, sure })
    setText(written({ ...place, sure }))
    setSays(sure ? 'Pin placed. Tap again to move it.' : 'Now tap the exact spot on this closer map.')
  }

  function typed(value: string) {
    latest.current++
    setText(value)
    setLooking(false)
    setProblem('')
    setSays('')
    onChoose(null)
  }

  return (
    <fieldset>
      <legend>Where is it?</legend>
      <label className="field">
        <span>Paste its location</span>
        <input
          type="text" value={text} maxLength={2000} autoComplete="off" autoCapitalize="none" spellCheck={false} aria-describedby={hint}
          onChange={(e) => {
            typed(e.target.value)
            if ((e.nativeEvent as InputEvent).inputType === 'insertFromPaste') read(e.target.value)
          }}
          onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); read(text) } }}
        />
      </label>
      <p className="aside" id={hint}>A WhatsApp location, Google Maps link, DIGIPIN or coordinates.</p>
      <div className="actions">
        <button type="button" className="button outline" onClick={() => read(text)}>Find it</button>
        <button type="button" className="button outline" onClick={useMine}><Icon name="pin" />I’m at the site now</button>
        {onLeaveToCrew && <button type="button" className="button outline" onClick={onLeaveToCrew}>Let the crew send it</button>}
      </div>
      <div aria-live="polite">
        {looking && <p className="aside">Finding it…</p>}
        {says && <p className={chosen?.sure ? 'aside' : 'problem'}>{says}</p>}
      </div>
      {problem && <p role="alert" className="problem">{problem}</p>}
      {chosen || byHand
        ? <StreetMap label="Map of the road work. Tap to move the pin" pins={pins} onPick={tapped} />
        : (
          <details>
            <summary>How do I get the location?</summary>
            <ul className="ways">
              <li><strong>Someone is at the site:</strong> ask them to send their current location on WhatsApp. Open it, then copy the map link.</li>
              <li><strong>In Google Maps:</strong> press and hold on the spot, then share the pin or copy its coordinates.</li>
              <li><strong>DIGIPIN:</strong> India Post’s free code for any spot of about 4 m by 4 m.</li>
            </ul>
            <button type="button" className="button outline" onClick={() => setByHand(true)}>Find it on the map by hand</button>
          </details>
        )}
    </fieldset>
  )
}
