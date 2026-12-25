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

test('the page for adding a road work fits every screen', async ({ page }) => {
  await enterControlRoom(page, '/control/new')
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

test('an engineer adds a road work by tapping the map', async ({ page }) => {
  await enterControlRoom(page, '/control/new')
  const name = `Tapped trench ${Date.now()}`
  await page.getByLabel('Name people will recognise').fill(name)
  await page.getByLabel('Contractor').fill('Test Works')
  await page.getByRole('group', { name: 'in the path of riders' }).getByRole('radio', { name: 'Yes' }).check()
  await page.getByRole('group', { name: 'street light' }).getByRole('radio', { name: 'No' }).check()
  await page.getByRole('button', { name: 'Start watching this site' }).click()
  await expect(page.getByText('Show where it is')).toBeVisible()
  await page.locator('.map').click({ position: { x: 160, y: 140 } })
  await expect(page.getByText('Placed at')).toBeVisible()
  await page.getByRole('button', { name: 'Start watching this site' }).click()
  await expect(page.locator('.card').filter({ hasText: name })).toContainText('Not proven yet')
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
