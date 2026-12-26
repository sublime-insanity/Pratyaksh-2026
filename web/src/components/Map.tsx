import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { useEffect, useRef } from 'react'
import { metresBetween, NEARBY_M, type Spot } from '../lib/place'

export type Place = { latitude: number; longitude: number }
export type Pin = Place & { mark: string; sign: string; title: string }

const START: L.LatLngTuple = [20.6, 85.0] // Odisha
// Street maps are for finding a spot. Country borders on this map aren't official, so it never zooms out that far.
const WIDEST_VIEW = 7
/** Close enough to tell one side of a road from the other. */
export const STREET_VIEW = 17

/** A street map with pins. The same facts are always listed beside it, for when the map can't load. */
export function StreetMap({ label, pins, me, onPick }: { label: string; pins: Pin[]; me?: Spot | null; onPick?: (place: Place, zoom: number) => void }) {
  const box = useRef<HTMLDivElement>(null)
  const map = useRef<L.Map | null>(null)
  const layer = useRef<L.LayerGroup | null>(null)
  const meLayer = useRef<L.LayerGroup | null>(null)
  const follow = useRef(true) // until the person moves the map themselves
  const picked = useRef(onPick)
  const shown = useRef('')
  picked.current = onPick

  useEffect(() => {
    const made = L.map(box.current!, { attributionControl: false, scrollWheelZoom: false, minZoom: WIDEST_VIEW }).setView(START, 8)
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19 }).addTo(made)
    made.on('click', (e) => picked.current?.({ latitude: e.latlng.lat, longitude: e.latlng.wrap().lng }, made.getZoom()))
    made.on('dragstart', () => { follow.current = false })
    layer.current = L.layerGroup().addTo(made)
    meLayer.current = L.layerGroup().addTo(made)
    map.current = made
    const resized = new ResizeObserver(() => made.invalidateSize())
    resized.observe(box.current!)
    return () => {
      resized.disconnect()
      made.remove()
      shown.current = ''
    }
  }, [])

  useEffect(() => {
    layer.current!.clearLayers()
    for (const pin of pins) {
      const icon = L.divIcon({ className: `pin ${pin.mark}`, html: `<b aria-hidden="true">${pin.sign}</b>`, iconSize: [44, 44], iconAnchor: [22, 22] })
      const words = document.createElement('strong')
      words.textContent = pin.title // as plain text, never as code
      L.marker([pin.latitude, pin.longitude], { icon, title: pin.title, alt: pin.title }).bindPopup(words).addTo(layer.current!)
    }
    // Move the map only when the places change, not each time the page refreshes.
    const places = JSON.stringify(pins.map((p) => [p.latitude, p.longitude]))
    if (pins.length && places !== shown.current && !onPick && !me) map.current!.fitBounds(L.latLngBounds(pins.map((p) => [p.latitude, p.longitude])), { padding: [40, 40], maxZoom: 15 })
    if (onPick && pins.length && places !== shown.current) map.current!.setView([pins[0].latitude, pins[0].longitude], Math.max(map.current!.getZoom(), STREET_VIEW))
    if (me && places !== shown.current && follow.current) centre(me) // the hazards can arrive after the location
    shown.current = places
  }, [pins])

  /** Shows the person with the hazards around them, or a few streets if there are none. */
  function centre(spot: Spot) {
    const here = L.latLng(spot.latitude, spot.longitude)
    const near = pins.filter((p) => metresBetween(spot, p) <= NEARBY_M)
    if (!near.length) return map.current!.setView(here, 15)
    // The same distance on every side keeps the person in the middle.
    const farthest = Math.max(150, ...near.map((p) => metresBetween(spot, p)))
    map.current!.fitBounds(here.toBounds(farthest * 2), { padding: [36, 36], maxZoom: STREET_VIEW })
  }

  const located = useRef(false)
  useEffect(() => {
    meLayer.current!.clearLayers()
    if (!me) {
      located.current = false
      return
    }
    const here: L.LatLngTuple = [me.latitude, me.longitude]
    if (me.accuracy > 15) L.circle(here, { radius: me.accuracy, color: '#1f6feb', weight: 1, fillOpacity: 0.12, interactive: false }).addTo(meLayer.current!)
    const icon = L.divIcon({ className: 'me', html: '<b></b>', iconSize: [26, 26], iconAnchor: [13, 13] })
    L.marker(here, { icon, title: 'You are here', alt: 'You are here', keyboard: false, interactive: false, zIndexOffset: 1000 }).addTo(meLayer.current!)
    if (!located.current) {
      located.current = follow.current = true
      centre(me)
    } else if (follow.current) map.current!.panTo(here)
  }, [me])

  return (
    <div className="map-box">
      <div ref={box} className="map" role="region" aria-label={label} />
      {me && <button type="button" className="centre" onClick={() => { follow.current = true; centre(me) }}>Centre on me</button>}
      <a className="credit" href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">Map © OpenStreetMap contributors</a>
    </div>
  )
}
