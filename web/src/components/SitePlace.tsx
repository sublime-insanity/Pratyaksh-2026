import { useMemo, useState } from 'react'
import { STREET_VIEW, StreetMap, type Place } from './Map'
import { WhereIsIt, type Chosen } from './WhereIsIt'

type Props = { busy: boolean; onPlace: (place: Place) => void }

/** The crew's phone sent a spot. The engineer confirms exactly the pin on this screen, moved or not. */
export function CheckPlace({ sent, accuracy, busy, onPlace }: Props & { sent: Place; accuracy: number | null }) {
  const [moved, setMoved] = useState<Chosen | null>(null)
  const latitude = moved?.latitude ?? sent.latitude
  const longitude = moved?.longitude ?? sent.longitude
  const pins = useMemo(() => [{ latitude, longitude, mark: 'silent', sign: '!', title: 'The road work is here' }], [latitude, longitude])
  const rough = moved?.sure === false
  return (
    <div className="check-place">
      <p className="problem">The crew sent this location{accuracy !== null && `, to within about ${Math.max(1, Math.round(accuracy))} m`}. Is the pin on the road work?</p>
      <StreetMap label="The location the crew sent. Tap to move the pin" pins={pins} onPick={(place, zoom) => setMoved({ ...place, sure: zoom >= STREET_VIEW - 1 })} />
      <p className="aside" aria-live="polite">{rough ? 'Now tap the exact spot on this closer map.' : moved ? 'You moved the pin.' : 'Tap the map if the pin should move.'}</p>
      <div className="actions">
        <button type="button" className="button" disabled={busy || rough} onClick={() => onPlace({ latitude, longitude })}>Confirm this spot</button>
        {moved && <button type="button" className="button outline" onClick={() => setMoved(null)}>Put the pin back</button>}
      </div>
    </div>
  )
}

/** For when the crew can't send a location. */
export function GivePlace({ busy, onPlace }: Props) {
  const [place, setPlace] = useState<Chosen | null>(null)
  return (
    <div>
      <h4>Or give the location yourself</h4>
      <WhereIsIt chosen={place} onChoose={setPlace} />
      <button type="button" className="button outline" disabled={busy || !place?.sure} onClick={() => place && onPlace({ latitude: place.latitude, longitude: place.longitude })}>Save this location</button>
    </div>
  )
}
