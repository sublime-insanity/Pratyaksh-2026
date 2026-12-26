import { useFakeCamera } from './fake-camera'
import { asGuest, DEMO, expect, hearVoice, signIn, test } from './problems'

const HAZARDS = [
  { what: 'Far pothole', kind: 'pothole', state: 'reported', latitude: 20.3018, longitude: 85.8, example: false }, // 200 m away
  { what: 'Near manhole', kind: 'open_manhole', state: 'confirmed', latitude: 20.3009, longitude: 85.8, example: false }, // 100 m away
  { what: 'Checked site', kind: 'road_work', state: 'proven', latitude: 20.3001, longitude: 85.8, example: false },
]

test('two hazards are spoken one after the other, the nearest first', async ({ page, context }) => {
  await asGuest(page)
  const said = await hearVoice(page)
  await context.grantPermissions(['geolocation'])
  await context.setGeolocation({ latitude: 20.3, longitude: 85.8 })
  await page.route('**/api/map', (route) => route.fulfill({ json: HAZARDS }))
  await page.goto(`${DEMO}/map`)
  await page.getByRole('button', { name: 'Warn me as I ride' }).click()
  await expect.poll(said).toEqual(['warnings-on', 'open-manhole', 'in-100', 'pothole', 'in-200'])
})

test('losing the location or the server is said out loud, once', async ({ page }) => {
  await asGuest(page)
  const said = await hearVoice(page)
  await page.addInitScript(() => {
    navigator.permissions.query = async () => ({ state: 'prompt' }) as PermissionStatus
    navigator.geolocation.watchPosition = (found, fail) => {
      const at = { coords: { latitude: 19, longitude: 84, accuracy: 9 } } as GeolocationPosition
      Object.assign(window, { found: () => found(at), lose: () => fail?.({ code: 3, PERMISSION_DENIED: 1 } as GeolocationPositionError) })
      found(at)
      return 1
    }
  })
  await page.clock.install()
  await page.goto(`${DEMO}/map`)
  await page.getByRole('button', { name: 'See every known hazard' }).click()
  await expect(page.getByText('Water pipe trench by the bus stop')).toBeVisible()
  const gps = (what: 'found' | 'lose') => page.evaluate((w) => (window as unknown as Record<string, () => void>)[w](), what)
  await page.getByRole('button', { name: 'Warn me as I ride' }).click()
  await gps('lose') // for a moment, which isn't worth saying
  await page.clock.runFor(2_000)
  await gps('found')
  await page.clock.runFor(8_000)
  expect(await said()).toEqual(['warnings-on'])
  await gps('lose')
  await page.clock.runFor(3_000)
  await gps('lose')
  await page.clock.runFor(3_000)
  await expect.poll(said).toEqual(['warnings-on', 'location-lost'])
  await gps('found')
  await page.clock.runFor(1_000)
  await expect.poll(said).toEqual(['warnings-on', 'location-lost', 'warnings-on'])
  await page.route('**/api/map', (route) => route.abort())
  await page.clock.runFor(31_000)
  await expect(page.getByText('This map may be out of date.')).toBeVisible()
  await page.clock.runFor(31_000)
  await expect.poll(said).toEqual(['warnings-on', 'location-lost', 'warnings-on', 'out-of-date'])
})

test('if the recording can’t play, the phone’s own voice warns instead', async ({ page, context }) => {
  await asGuest(page)
  const said = await hearVoice(page, true)
  await context.grantPermissions(['geolocation'])
  await context.setGeolocation({ latitude: 20.3, longitude: 85.8 })
  await page.route('**/api/map', (route) => route.fulfill({ json: HAZARDS.slice(1) }))
  await page.goto(`${DEMO}/map`)
  await page.getByRole('button', { name: 'Warn me as I ride' }).click()
  await expect.poll(said).toEqual(['Warnings are on. Keep watching the road.', 'Slow down. Open manhole ahead.', 'In 100 metres.'])
})

test('the voice guides a recording, and says the answer', async ({ page }) => {
  const said = await hearVoice(page)
  await useFakeCamera(page, { torch: true })
  await signIn(page, 'contractor', '/record')
  await page.route('**/video', (route) => route.abort(), { times: 1 })
  await page.getByRole('button', { name: 'Open the camera' }).click()
  await page.getByRole('button', { name: 'Start recording' }).click()
  await page.getByRole('button', { name: 'Send again' }).click({ timeout: 15_000 })
  await expect(page.getByRole('heading', { name: 'Reflectors shone back' })).toBeVisible({ timeout: 30_000 })
  await expect.poll(said).toEqual(['fit-site', 'recording', 'checking', 'not-sent', 'checking', 'passed'])
})

test('the real clips play to the end, even without a connection', async ({ page, context }) => {
  await asGuest(page)
  await page.addInitScript(() => {
    const heard: string[] = []
    Object.assign(window, { heard })
    const play = HTMLMediaElement.prototype.play
    HTMLMediaElement.prototype.play = function () {
      this.addEventListener('ended', () => heard.push(`${this.dataset.line} ${this.duration > 1 && this.currentTime >= this.duration - 0.1} ${this.src.slice(0, 5)}`), { once: true, capture: true })
      return play.call(this)
    }
  })
  await context.grantPermissions(['geolocation'])
  await context.setGeolocation({ latitude: 19, longitude: 84 })
  await page.route('**/api/map', (route) => route.fulfill({ json: HAZARDS.slice(1) }))
  const clips = new Set<string>()
  page.on('response', (r) => { if (r.url().endsWith('.mp3') && r.ok()) clips.add(r.url()) })
  await page.goto(`${DEMO}/map`)
  await page.getByRole('button', { name: 'Warn me as I ride' }).click()
  await expect.poll(() => clips.size).toBe(23)
  await expect(page.getByText('None are known here')).toBeVisible()
  await context.setOffline(true)
  await context.setGeolocation({ latitude: 20.3, longitude: 85.8 })
  const heard = () => page.evaluate(() => (window as unknown as { heard: string[] }).heard)
  await expect.poll(heard, { timeout: 15_000 }).toEqual([expect.stringContaining('warnings-on true'), 'open-manhole true blob:', 'in-100 true blob:'])
})
