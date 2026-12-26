import { useFakeCamera } from './fake-camera'
import { asGuest, CODE, DEMO, enterControlRoom, expect, hearVoice, layoutProblems, SCREENS, signIn, test, type Page } from './problems'

const PHOTO = { name: 'road.png', mimeType: 'image/png', buffer: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64') }

async function fitsEveryScreen(page: Page) {
  for (const [screen, [width, height]] of Object.entries(SCREENS)) {
    await page.setViewportSize({ width, height })
    expect(await layoutProblems(page), screen).toEqual([])
  }
}

/** A site of its own, so tests running side by side don't change each other's. */
async function addSite(page: Page, name: string) {
  await signIn(page, 'engineer')
  const answer = await page.request.post(`${DEMO}/api/sites`, {
    data: { name, contractor: 'Test Works', latitude: 21.5, longitude: 84, width_m: 8, max_gap_m: 1.5, deadline: '23:30', depth_m: 1, in_lane: true, lit: false },
  })
  expect(answer.status()).toBe(201)
  return (await answer.json()) as { id: string; record_key: string }
}

test('the control room fits every screen, with every detail open', async ({ page }) => {
  await enterControlRoom(page)
  await expect(page.locator('.card').first()).toContainText('Water pipe trench by the bus stop')
  await expect(page.getByText('2 sites need someone now')).toBeVisible()
  await expect(page.locator('.card').filter({ has: page.locator('.tag', { hasText: 'Example' }) })).toHaveCount(7)
  await page.locator('details').evaluateAll((all) => all.forEach((d) => ((d as HTMLDetailsElement).open = true)))
  await fitsEveryScreen(page)
})

test('the page for adding a road work fits every screen, before and after the place is found', async ({ page }) => {
  await enterControlRoom(page, '/control/new')
  await page.getByText('How do I get the location?').click()
  await fitsEveryScreen(page)
  await page.getByLabel('Paste its location').fill('by the temple')
  await page.getByRole('button', { name: 'Find it', exact: true }).click()
  await expect(page.getByRole('alert').getByText('isn’t a location Pratyaksh can read')).toBeVisible()
  await fitsEveryScreen(page)
  await page.getByLabel('Paste its location').fill('https://www.google.com/maps/@20.2965,85.8246,17z')
  await page.getByRole('button', { name: 'Find it', exact: true }).click()
  await expect(page.getByText('only shows the area')).toBeVisible()
  await expect(page.locator('.map')).toBeVisible()
  await fitsEveryScreen(page)
})

test('the rider map fits every screen and lists what the pins show', async ({ page }) => {
  await asGuest(page)
  await page.goto(`${DEMO}/map`)
  await page.getByRole('button', { name: 'See every known hazard' }).click()
  await expect(page.getByText('Water pipe trench by the bus stop')).toBeVisible()
  await expect(page.getByText('A clear map does not mean a clear road.')).toBeVisible()
  expect(await page.locator('.pin').count()).toBe(await page.locator('.hazards li').count())
  await fitsEveryScreen(page)
})

/** Fills in everything except the place. */
async function describeSite(page: Page, name: string) {
  await enterControlRoom(page, '/control/new')
  await page.getByLabel('Name people will recognise').fill(name)
  await page.getByLabel('Contractor').fill('Test Works')
  await page.getByRole('group', { name: 'in the path of riders' }).getByRole('radio', { name: 'Yes' }).check()
  await page.getByRole('group', { name: 'street light' }).getByRole('radio', { name: 'No' }).check()
}

async function savedPlace(page: Page, name: string) {
  await page.getByRole('button', { name: 'Start watching this site' }).click()
  await expect(page.locator('.card').filter({ hasText: name })).toContainText('Not proven yet')
  const sites = await (await page.request.get(`${DEMO}/api/sites`)).json()
  const { latitude, longitude } = sites.find((s: { name: string }) => s.name === name)
  return [latitude, longitude]
}

test('an engineer adds a road work by pasting a WhatsApp location', async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write'])
  const name = `Pasted trench ${Date.now()}`
  await describeSite(page, name)
  await page.getByRole('button', { name: 'Start watching this site' }).click()
  await expect(page.getByText('Say where it is first')).toBeVisible()
  await page.evaluate(() => navigator.clipboard.writeText('https://maps.google.com/?q=21.6012,84.2034'))
  await page.getByLabel('Paste its location').focus()
  await page.keyboard.press('ControlOrMeta+V') // pasting is enough, without pressing Find it
  await expect(page.getByText('Found it. Check the pin')).toBeVisible()
  await expect(page.locator('.pin')).toBeVisible()
  await expect(page.getByLabel('Paste its location')).toHaveValue('21.601200, 84.203400')
  expect(await savedPlace(page, name)).toEqual([21.6012, 84.2034])
})

test('an old spot is never saved after the pasted text changes', async ({ page }) => {
  await describeSite(page, 'Changed trench')
  const box = page.getByLabel('Paste its location')
  await box.fill('20.2965, 85.8246')
  await box.press('Enter')
  await expect(page.locator('.pin')).toBeVisible()
  await box.fill('4T396F42L7')
  await expect(page.locator('.pin')).toHaveCount(0)
  await page.getByRole('button', { name: 'Start watching this site' }).click()
  await expect(page.getByText('Say where it is first')).toBeVisible()
})

test('a rough location has to be corrected on the map before saving', async ({ page, context }) => {
  await context.grantPermissions(['geolocation'])
  await context.setGeolocation({ latitude: 20.35, longitude: 85.9, accuracy: 1200 }) // usual for a computer
  const name = `Rough trench ${Date.now()}`
  await describeSite(page, name)
  await page.getByRole('button', { name: 'I’m at the site now' }).click()
  await expect(page.getByText('within about 1200 m')).toBeVisible()
  await expect(page.getByLabel('Paste its location')).toHaveValue('')
  await page.getByRole('button', { name: 'Start watching this site' }).click()
  await expect(page.getByText('Tap the exact spot on the map first')).toBeVisible()
  await page.locator('.map').click({ position: { x: 160, y: 60 } })
  await expect(page.getByText('Pin placed.')).toBeVisible()
  const [latitude, longitude] = await savedPlace(page, name)
  expect(Math.abs(latitude - 20.35)).toBeLessThan(0.01)
  expect(Math.abs(longitude - 85.9)).toBeLessThan(0.01)
})

test('tapping a zoomed-out map asks for a closer tap', async ({ page }) => {
  const name = `Tapped trench ${Date.now()}`
  await describeSite(page, name)
  await page.getByText('How do I get the location?').click()
  await page.getByRole('button', { name: 'Find it on the map by hand' }).click()
  await page.locator('.map').click({ position: { x: 160, y: 140 } })
  await expect(page.getByText('Now tap the exact spot')).toBeVisible()
  await page.getByRole('button', { name: 'Start watching this site' }).click()
  await expect(page.getByText('Tap the exact spot on the map first')).toBeVisible()
  await page.locator('.map').click({ position: { x: 160, y: 60 } })
  await expect(page.getByText('Pin placed.')).toBeVisible()
  await savedPlace(page, name)
})

test('the guard’s phone gives the location and the engineer confirms the pin', async ({ page, browser }) => {
  test.setTimeout(60_000)
  const name = `Guard ${Date.now()}`
  await describeSite(page, name)
  await page.getByRole('button', { name: 'Let the crew send it' }).click()
  await expect(page.getByText('Until then, riders get no warning here.')).toBeVisible()
  await fitsEveryScreen(page)
  await page.getByRole('button', { name: 'Start watching this site' }).click()
  const card = page.locator('.card').filter({ hasText: name })
  await expect(card).toContainText('No location yet, so riders aren’t warned here.')
  await expect(page.locator('.alarm').filter({ hasText: 'no location yet' })).toBeVisible()
  await card.getByText('Details and actions').click()
  await fitsEveryScreen(page)
  const link = await card.locator('.link').innerText()

  const phone = await browser.newContext({ viewport: { width: 360, height: 800 }, permissions: ['geolocation'], geolocation: { latitude: 21.7012, longitude: 84.3034, accuracy: 400 } })
  const guard = await phone.newPage()
  await guard.goto(link)
  await expect(guard.getByRole('button', { name: 'Open the camera' })).toHaveCount(0)
  await fitsEveryScreen(guard)
  await guard.getByRole('button', { name: 'Send this location' }).click()
  await expect(guard.getByText('only knows this place to within about 400 m')).toBeVisible()
  await phone.setGeolocation({ latitude: 21.7012, longitude: 84.3034, accuracy: 9 })
  await guard.getByRole('button', { name: 'Send this location' }).click()
  await expect(guard.getByText('Location sent.')).toBeVisible()
  await expect(guard.getByRole('button', { name: 'Open the camera' })).toBeVisible()
  await fitsEveryScreen(guard)

  // The control room is still open and finds out by itself.
  await expect(card).toContainText('to within about 9 m', { timeout: 20_000 })
  await fitsEveryScreen(page)
  await card.getByRole('button', { name: 'Confirm this spot' }).click()
  await expect(card.locator('.map')).toHaveCount(0)
  await expect(card).toContainText('Location confirmed by Example engineer')
  await guard.reload()
  await expect(guard.getByRole('button', { name: 'Open the camera' })).toBeVisible()
  await expect(guard.getByRole('button', { name: 'Send it again' })).toHaveCount(0)
  await phone.close()
})

test('the crew’s video turns their own site from not proven to proven', async ({ page }) => {
  const name = `Crew trench ${Date.now()}`
  const site = await addSite(page, name)
  await page.setViewportSize({ width: 390, height: 844 })
  await useFakeCamera(page, { torch: true })
  await page.goto(`${DEMO}/record/${site.record_key}`)
  await expect(page.getByText('Proof is due by 11:30 pm tonight.')).toBeVisible()
  await fitsEveryScreen(page)
  await page.getByRole('button', { name: 'Open the camera' }).click()
  await page.getByRole('button', { name: 'Start recording' }).click()
  await expect(page.getByRole('heading', { name: 'Reflectors shone back' })).toBeVisible({ timeout: 30_000 })
  await expect(page.getByText('It never means the site is safe.')).toBeVisible()
  await enterControlRoom(page)
  await expect(page.locator('.card').filter({ hasText: name })).toContainText('Proven tonight')
})

test('a wrong crew link says what to do', async ({ page }) => {
  await page.goto(`${DEMO}/record/not-a-site`)
  await expect(page.getByRole('alert').getByText('Ask the engineer for a new one')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Open the camera' })).toHaveCount(0)
})

test('a road work closes only with a photo', async ({ page }) => {
  const name = `Finished trench ${Date.now()}`
  await addSite(page, name)
  await enterControlRoom(page)
  const card = page.locator('.card').filter({ hasText: name })
  await card.locator('summary').click()
  await card.getByRole('button', { name: 'Close it' }).click()
  await expect(card).toBeVisible()
  await card.locator('input[type=file]').setInputFiles(PHOTO)
  await card.getByRole('button', { name: 'Close it' }).click()
  await expect(card).toHaveCount(0)
})

test('a rider sees where they are and what is near, without starting the warnings', async ({ page, context }) => {
  await asGuest(page)
  await page.addInitScript(() => { navigator.permissions.query = async () => ({ state: 'prompt' }) as PermissionStatus })
  await context.grantPermissions(['geolocation'])
  await context.setGeolocation({ latitude: 20.2975, longitude: 85.8246, accuracy: 12 })
  const sent: string[] = []
  page.on('request', (r) => { if (!r.url().includes('tile.openstreetmap')) sent.push(r.url() + (r.postData() ?? '')) })
  await page.goto(`${DEMO}/map`)
  await expect(page.getByRole('heading', { name: 'See what’s near you' })).toBeVisible()
  await expect(page.locator('.hazards, .map')).toHaveCount(0) // not another city's hazards
  await fitsEveryScreen(page)
  await page.getByRole('button', { name: 'See every known hazard' }).click()
  await expect(page.getByText('Water pipe trench by the bus stop')).toBeVisible()
  await fitsEveryScreen(page)
  await expect(page.locator('.me')).toHaveCount(0) // nobody is located before they ask
  await page.getByRole('button', { name: 'Show where I am' }).click()
  await expect(page.locator('.me')).toBeInViewport()
  const near = page.locator('.hazards').first()
  await expect(near.locator('li').first()).toContainText('Water pipe trench by the bus stop')
  await expect(near.locator('li').first()).toContainText('110 m away')
  await expect(near).not.toContainText('Culvert widening')
  await expect(page.locator('.hazards').nth(1)).toContainText('Culvert widening')
  await expect(page.locator('.alarm')).toHaveCount(0)
  await fitsEveryScreen(page)

  // The person stays in the middle while moving, until they move the map themselves.
  const offCentre = () => page.evaluate(() => {
    const map = document.querySelector('.map')!.getBoundingClientRect()
    const me = document.querySelector('.me')!.getBoundingClientRect()
    return Math.hypot(me.x + me.width / 2 - map.x - map.width / 2, me.y + me.height / 2 - map.y - map.height / 2)
  })
  await page.setViewportSize({ width: 390, height: 844 })
  await page.getByRole('button', { name: 'Centre on me' }).click()
  await expect.poll(offCentre).toBeLessThan(3)
  await context.setGeolocation({ latitude: 20.2985, longitude: 85.8252, accuracy: 12 })
  await expect(near.locator('li').first()).toContainText('230 m away')
  await expect.poll(offCentre).toBeLessThan(3)

  // Far from everything, an empty list must not look like good news.
  await context.setGeolocation({ latitude: 19.3, longitude: 84.8, accuracy: 900 })
  await expect(page.getByText('That doesn’t mean the road is clear.')).toBeVisible()
  await expect(page.getByText('only known to within about 900 m')).toBeVisible()
  await expect(page.locator('.pin, .hazards li')).toHaveCount(0)
  await page.getByRole('button', { name: 'Hide my location' }).click()
  await expect(page.locator('.me')).toHaveCount(0)
  expect(sent.filter((r) => /19\.3|20\.29[78]/.test(r))).toEqual([])
})

test('a rider in Hyderabad sees Hyderabad, not Bhubaneswar', async ({ page, context }) => {
  await asGuest(page)
  await context.grantPermissions(['geolocation'])
  await context.setGeolocation({ latitude: 17.385, longitude: 78.4867, accuracy: 20 })
  const pothole = (what: string, latitude: number) => ({ what, kind: 'pothole', state: 'confirmed', latitude, longitude: 78.4867, example: false })
  await page.route('**/api/map', async (route) => {
    const examples = await (await route.fetch()).json()
    await route.fulfill({ json: [...examples, pothole('At 1 km', 17.394), pothole('At 9 km', 17.466), pothole('At 11 km', 17.484)] })
  })
  await page.goto(`${DEMO}/map`)
  await expect(page.locator('.hazards li strong')).toHaveText(['At 1 km', 'At 9 km'])
  await expect(page.locator('.pin')).toHaveCount(2)
  await expect(page.locator('.me')).toBeInViewport()
  await context.setGeolocation({ latitude: 17.41, longitude: 78.4867, accuracy: 20 }) // riding north
  await expect(page.locator('.hazards li strong')).toHaveText(['At 1 km', 'At 9 km', 'At 11 km'])
  await context.setGeolocation({ latitude: 17.385, longitude: 78.4867, accuracy: 1500 }) // a rough position may be closer than it looks
  await expect(page.locator('.hazards li strong')).toHaveText(['At 1 km', 'At 9 km', 'At 11 km'])
})

test('a lost signal keeps the hazards around the last known place', async ({ page, context }) => {
  await asGuest(page)
  await context.grantPermissions(['geolocation'])
  await page.addInitScript(() => {
    navigator.geolocation.watchPosition = (found, fail) => {
      setTimeout(() => found({ coords: { latitude: 20.2975, longitude: 85.8246, accuracy: 12 } } as GeolocationPosition))
      setTimeout(() => fail?.({ code: 2, PERMISSION_DENIED: 1 } as GeolocationPositionError), 1500)
      return 1
    }
  })
  await page.goto(`${DEMO}/map`)
  await expect(page.getByRole('heading', { name: 'Within 2 km of you' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Near where you last were' })).toBeVisible()
  await expect(page.locator('.hazards')).toContainText('Water pipe trench by the bus stop')
  await expect(page.locator('.hazards')).not.toContainText('m away')
})

test('hazards that load after the location still come into view', async ({ page, context }) => {
  await asGuest(page)
  await context.grantPermissions(['geolocation'])
  await context.setGeolocation({ latitude: 20.2905, longitude: 85.8262, accuracy: 12 })
  let release = () => {}
  const held = new Promise<void>((done) => { release = done })
  await page.route('**/api/map', async (route) => { await held; await route.continue() })
  await page.goto(`${DEMO}/map`)
  await expect(page.locator('.me')).toBeVisible()
  release()
  await expect(page.locator('.hazards').first()).toContainText('Open manhole')
  const outside = () => page.evaluate(() => {
    const map = document.querySelector('.map')!.getBoundingClientRect()
    return ['Water pipe trench', 'Open manhole'].filter((name) => {
      const pin = document.querySelector(`.pin[title^="${name}"]`)!.getBoundingClientRect()
      return pin.left < map.left || pin.right > map.right || pin.top < map.top || pin.bottom > map.bottom
    })
  })
  await expect.poll(outside).toEqual([])
})

test('someone who allowed location before is shown at once, and a refusal says why', async ({ page, context }) => {
  await asGuest(page)
  await context.grantPermissions(['geolocation'])
  await context.setGeolocation({ latitude: 20.2975, longitude: 85.8246, accuracy: 12 })
  await page.goto(`${DEMO}/map`)
  await expect(page.locator('.me')).toBeVisible()
  await page.addInitScript(() => {
    navigator.geolocation.watchPosition = (_, fail) => { setTimeout(() => fail?.({ code: 1, PERMISSION_DENIED: 1 } as GeolocationPositionError)); return 1 }
  })
  await page.reload()
  await expect(page.getByText('Location is switched off for this page')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Show where I am' })).toBeVisible()
  await expect(page.locator('.me')).toHaveCount(0)
})

test('a rider is warned once near a hazard, and told when warnings stop', async ({ page, context }) => {
  const said = await hearVoice(page)
  await context.grantPermissions(['geolocation'])
  await context.setGeolocation({ latitude: 20.35, longitude: 85.8246 }) // 6 km away
  await asGuest(page)
  await page.goto(`${DEMO}/map`)
  await page.getByRole('button', { name: 'Warn me as I ride' }).click()
  await expect(page.getByRole('heading', { name: 'Within 2 km of you' })).toBeVisible()
  await expect(page.locator('.alarm')).toHaveCount(0)
  await context.setGeolocation({ latitude: 20.2985, longitude: 85.8246 })
  await expect(page.locator('.alarm')).toContainText('Water pipe trench by the bus stop, 220 m away')
  await context.setGeolocation({ latitude: 20.298, longitude: 85.8246 })
  await expect(page.locator('.alarm')).toContainText('170 m away')
  await expect.poll(said).toEqual(['warnings-on', 'road-work', 'in-200'])
  await page.getByRole('button', { name: 'Stop the warnings' }).click()
  await expect(page.locator('.alarm')).toHaveCount(0)
  await expect.poll(said).toEqual(['warnings-on', 'road-work', 'in-200', 'warnings-off'])
})

test('losing the server never looks like an empty road', async ({ page }) => {
  await page.route('**/api/map', (route) => route.abort())
  await asGuest(page)
  await page.goto(`${DEMO}/map`)
  await expect(page.getByRole('alert').getByText('The map can’t be shown.')).toBeVisible()
  await expect(page.getByText('None are registered')).toHaveCount(0)
})

test('two engineers see each other take a site, and only the first gets it', async ({ page, browser }) => {
  const names = ['Seen at once', 'Pressed by both']
  for (const name of names) await addSite(page, name)
  const other = await (await browser.newContext()).newPage()
  await other.request.post(`${DEMO}/api/engineers`, { data: { name: 'Second Engineer', username: `second${Date.now()}`, password: 'only-for-tests', code: CODE } })
  let held = false
  for (const p of [page, other]) {
    await p.route('https://tile.openstreetmap.org/**', (route) => route.abort())
    await p.route('**/api/sites', async (route) => { // new sites aren't due yet, so say these two are
      if (held && p === other) return
      const answer = await route.fetch()
      const sites = (await answer.json()) as { name: string; needs_someone: boolean }[]
      await route.fulfill({ json: sites.map((s) => (names.includes(s.name) ? { ...s, needs_someone: true } : s)) })
    })
    await p.goto(`${DEMO}/control`)
  }
  const card = (p: Page, name: string) => p.locator('.card').filter({ hasText: name })
  const take = (p: Page, name: string) => card(p, name).getByRole('button', { name: 'I’m handling this' })
  await expect(take(other, names[0])).toBeVisible()
  await take(page, names[0]).click()
  await expect(card(other, names[0]).getByText('Being handled by Example engineer.')).toBeVisible({ timeout: 4_000 })
  await expect(take(other, names[0])).toHaveCount(0)

  await expect(take(other, names[1])).toBeVisible()
  held = true // the second engineer's page hasn't caught up yet
  await take(page, names[1]).click()
  await expect(card(page, names[1]).getByText('Being handled by Example engineer.')).toBeVisible()
  await take(other, names[1]).click()
  await expect(card(other, names[1]).getByRole('alert')).toHaveText('Example engineer is already handling this site.')
  await other.context().close()
})
