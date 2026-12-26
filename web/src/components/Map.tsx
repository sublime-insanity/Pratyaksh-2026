import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { useEffect, useRef } from 'react'

export type Place = { latitude: number; longitude: number }
export type Pin = Place & { mark: string; sign: string; title: string }

const START: L.LatLngTuple = [20.6, 85.0] // Odisha
// Street maps are for finding a spot. Country borders on this map aren't official, so it never zooms out that far.
const WIDEST_VIEW = 7
/** Close enough to tell one side of a road from the other. */
export const STREET_VIEW = 17

/** A street map with pins. The same facts are always listed beside it, for when the map can't load. */
export function StreetMap({ label, pins, me, onPick }: { label: string; pins: Pin[]; me?: Place | null; onPick?: (place: Place, zoom: number) => void }) {
  const box = useRef<HTMLDivElement>(null)
  const map = useRef<L.Map | null>(null)
  const layer = useRef<L.LayerGroup | null>(null)
  const picked = useRef(onPick)
  const shown = useRef('')
  picked.current = onPick

  useEffect(() => {
    const made = L.map(box.current!, { attributionControl: false, scrollWheelZoom: false, minZoom: WIDEST_VIEW }).setView(START, 8)
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19 }).addTo(made)
    made.on('click', (e) => picked.current?.({ latitude: e.latlng.lat, longitude: e.latlng.wrap().lng }, made.getZoom()))
    layer.current = L.layerGroup().addTo(made)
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
    if (me) L.circleMarker([me.latitude, me.longitude], { radius: 9, color: '#fff', weight: 3, fillColor: '#1f6feb', fillOpacity: 1 }).addTo(layer.current!)
    // Move the map only when the places change, not each time the page refreshes.
    const places = JSON.stringify(pins.map((p) => [p.latitude, p.longitude]))
    if (pins.length && places !== shown.current && !onPick) map.current!.fitBounds(L.latLngBounds(pins.map((p) => [p.latitude, p.longitude])), { padding: [40, 40], maxZoom: 15 })
    if (onPick && pins.length && places !== shown.current) map.current!.setView([pins[0].latitude, pins[0].longitude], Math.max(map.current!.getZoom(), STREET_VIEW))
    shown.current = places
  }, [pins, me])

  return (
    <div className="map-box">
      <div ref={box} className="map" role="region" aria-label={label} />
      <a className="credit" href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">Map © OpenStreetMap contributors</a>
    </div>
  )
}
