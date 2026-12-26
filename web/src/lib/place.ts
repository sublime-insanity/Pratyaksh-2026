export type Spot = { latitude: number; longitude: number; accuracy: number }

/** What the rider map calls near: a few minutes' ride. */
export const NEARBY_M = 2_000
/** Riders see nothing beyond this. Someone in Hyderabad has no use for a trench in Bhubaneswar. */
export const FARTHEST_M = 10_000

/** `instead` tells people what else they can do on this page. */
export function findSpot(instead = 'describe the place instead'): Promise<Spot> {
  return new Promise((done, failed) => {
    if (!window.isSecureContext || !navigator.geolocation) return failed(new Error(`This browser can’t share your location here, so ${instead}.`))
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => done({ latitude: coords.latitude, longitude: coords.longitude, accuracy: coords.accuracy }),
      (error) => failed(new Error(error.code === error.PERMISSION_DENIED
        ? `Location is switched off for this page. Allow it in your browser, or ${instead}.`
        : `Your location couldn’t be found. Try again outdoors, or ${instead}.`)),
      { enableHighAccuracy: true, timeout: 15_000, maximumAge: 0 },
    )
  })
}

/** Straight-line metres between two places. */
export function metresBetween(a: { latitude: number; longitude: number }, b: { latitude: number; longitude: number }) {
  const rad = Math.PI / 180
  const across = Math.sin(((b.longitude - a.longitude) * rad) / 2) ** 2 * Math.cos(a.latitude * rad) * Math.cos(b.latitude * rad)
  return 2 * 6_371_000 * Math.asin(Math.sqrt(Math.sin(((b.latitude - a.latitude) * rad) / 2) ** 2 + across))
}

export function sayDistance(metres: number) {
  return metres < 1000 ? `${Math.max(10, Math.round(metres / 10) * 10)} m` : `${(metres / 1000).toFixed(1)} km`
}
