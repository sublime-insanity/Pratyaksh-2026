import { useFakeCamera } from './fake-camera'
import { CODE, DEMO, enterControlRoom, expect, layoutProblems, SCREENS, test, type Page } from './problems'

const PHOTO = { name: 'road.png', mimeType: 'image/png', buffer: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64') }

async function fitsEveryScreen(page: Page) {
  for (const [screen, [width, height]] of Object.entries(SCREENS)) {
    await page.setViewportSize({ width, height })
    expect(await layoutProblems(page), screen).toEqual([])
  }
}

/** A site of its own, so tests running side by side don't change each other's. */
async function addSite(page: Page, name: string) {
  const answer = await page.request.post(`${DEMO}/api/sites`, {
    headers: { 'X-Engineer-Code': CODE },
    data: { officer: 'A. Das', name, contractor: 'Test Works', latitude: 21.5, longitude: 84, width_m: 8, max_gap_m: 1.5, deadline: '23:30', depth_m: 1, in_lane: true, lit: false },
  })
  expect(answer.status()).toBe(201)
  return (await answer.json()) as { id: string; record_key: string }
}

test('the control room fits every screen, with every detail open', async ({ page }) => {
  await enterControlRoom(page)
  await expect(page.locator('.card').first()).toContainText('Water pipe trench by the bus stop')
  await expect(page.getByText('2 sites need someone now')).toBeVisible()
  await expect(page.locator('.card').filter({ hasText: 'Example' })).toHaveCount(7)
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
  await page.goto(`${DEMO}/map`)
  await expect(page.getByText('Water pipe trench by the bus stop')).toBeVisible()
  await expect(page.getByText('A clear map does not mean a clear road.')).toBeVisible()
  expect(await page.locator('.pin').count()).toBe(await page.locator('.hazards li').count())
  await fitsEveryScreen(page)
})

test('a wrong engineer code shows nothing', async ({ page }) => {
  await page.goto(`${DEMO}/control`)
  await page.getByLabel('Your name').fill('Someone')
  await page.getByLabel('Engineer code').fill('गलत code')
  await page.getByRole('button', { name: 'Open the control room' }).click()
  await expect(page.getByRole('alert').getByText('code isn’t right')).toBeVisible()
  await expect(page.locator('.card')).toHaveCount(0)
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
  const sites = await (await page.request.get(`${DEMO}/api/sites`, { headers: { 'X-Engineer-Code': CODE } })).json()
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
  await expect(card).toContainText('Location confirmed by A. Das')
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

test('a rider is warned once near a hazard, and told when warnings stop', async ({ page, context }) => {
  await page.addInitScript(() => {
    const said: string[] = []
    Object.assign(window, { said })
    window.speechSynthesis.speak = (words) => { said.push(words.text) }
  })
  const said = () => page.evaluate(() => (window as unknown as { said: string[] }).said)
  await context.grantPermissions(['geolocation'])
  await context.setGeolocation({ latitude: 20.35, longitude: 85.8246 }) // 6 km away
  await page.goto(`${DEMO}/map`)
  await page.getByRole('button', { name: 'Warn me as I ride' }).click()
  await expect(page.getByRole('heading', { name: 'Nearest first' })).toBeVisible()
  await expect(page.locator('.alarm')).toHaveCount(0)
  await context.setGeolocation({ latitude: 20.2985, longitude: 85.8246 })
  await expect(page.locator('.alarm')).toContainText('Water pipe trench by the bus stop, 220 m away')
  await context.setGeolocation({ latitude: 20.298, longitude: 85.8246 })
  await expect(page.locator('.alarm')).toContainText('170 m away')
  expect(await said()).toEqual(['Warnings are on.', 'Slow down. Water pipe trench by the bus stop, 220 metres away.'])
  await page.getByRole('button', { name: 'Stop the warnings' }).click()
  await expect(page.locator('.alarm')).toHaveCount(0)
})

test('losing the server never looks like an empty road', async ({ page }) => {
  await page.route('**/api/map', (route) => route.abort())
  await page.goto(`${DEMO}/map`)
  await expect(page.getByRole('alert').getByText('The map can’t be shown.')).toBeVisible()
  await expect(page.getByText('None are registered')).toHaveCount(0)
})
