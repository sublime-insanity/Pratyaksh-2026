import { useFakeCamera } from './fake-camera'
import { asGuest, expect, layoutProblems, SCREENS, signIn, test, type Page } from './problems'

async function openCamera(page: Page) {
  await signIn(page, 'contractor', '/record')
  await page.getByRole('button', { name: 'Open the camera' }).click()
}

const PHOTO = { name: 'hole.png', mimeType: 'image/png', buffer: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64') }

test('a full row of reflectors gets a pass, clearly marked as practice', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await useFakeCamera(page, { torch: true })
  await openCamera(page)
  await page.getByRole('button', { name: 'Start recording' }).click()
  await expect(page.getByText('Hold still.')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Reflectors shone back' })).toBeVisible({ timeout: 30_000 })
  await expect(page.getByText('This was a practice check')).toBeVisible()
  await expect(page.locator('.panels img')).toHaveCount(3)
  expect(await page.evaluate(() => (window as unknown as { cameraOpen: boolean }).cameraOpen)).toBe(false)
  for (const [width, height] of Object.values(SCREENS)) {
    await page.setViewportSize({ width, height })
    expect(await layoutProblems(page), `${width}x${height}`).toEqual([])
  }
})

test('a missing barrier fails', async ({ page }) => {
  await useFakeCamera(page, { torch: true, gapAt: 2 })
  await signIn(page, 'contractor', '/record')
  await page.getByLabel('Widest gap allowed').fill('0.5')
  await page.getByRole('button', { name: 'Open the camera' }).click()
  await page.getByRole('button', { name: 'Start recording' }).click()
  await expect(page.getByRole('heading', { name: 'Failed: riders may not see this' })).toBeVisible({ timeout: 30_000 })
})

test('a torch as slow as a real phone’s still gives the right answer', async ({ page }) => {
  await useFakeCamera(page, { torch: true, slowMs: 1100 }) // measured on the first real phone
  await openCamera(page)
  await page.getByRole('button', { name: 'Start recording' }).click()
  await expect(page.getByRole('heading', { name: 'Reflectors shone back' })).toBeVisible({ timeout: 30_000 })
})

test('phones without a torch get a clear answer, not a dead end', async ({ page }) => {
  await useFakeCamera(page, { torch: false })
  await openCamera(page)
  await expect(page.getByRole('alert').getByText('can’t switch the torch on')).toBeVisible()
  await page.getByRole('button', { name: 'Close the camera' }).click()
  await expect(page.getByRole('button', { name: 'Open the camera' })).toBeVisible()
})

test('a torch that stops answering is not sent as proof', async ({ page }) => {
  const sent: string[] = []
  page.on('request', (r) => r.url().endsWith('/video') && sent.push(r.url()))
  await useFakeCamera(page, { torch: true, stuckTorch: true })
  await openCamera(page)
  await page.getByRole('button', { name: 'Start recording' }).click()
  await expect(page.getByText('The torch stopped answering')).toBeVisible({ timeout: 15_000 })
  expect(sent).toEqual([])
})

test('a video that couldn’t be sent can be sent again', async ({ page }) => {
  await useFakeCamera(page, { torch: true })
  await page.route('**/video', (route) => route.abort(), { times: 1 })
  await openCamera(page)
  await page.getByRole('button', { name: 'Start recording' }).click()
  await page.getByRole('button', { name: 'Send again' }).click({ timeout: 15_000 })
  await expect(page.getByRole('heading', { name: 'Reflectors shone back' })).toBeVisible({ timeout: 30_000 })
})

test('the camera screen fits every screen, with the guides over the picture', async ({ page }) => {
  await useFakeCamera(page, { torch: true })
  await openCamera(page)
  await expect(page.locator('.guide')).toBeVisible()
  for (const [screen, [width, height]] of Object.entries(SCREENS)) {
    await page.setViewportSize({ width, height })
    expect(await layoutProblems(page, 'dialog'), screen).toEqual([])
    for (const part of ['video', '.guide', '.camera-panel .button >> nth=0', '.camera-panel .button >> nth=1']) {
      await expect(page.locator('dialog').locator(part), `${part} on a ${screen}`).toBeInViewport({ ratio: 0.99 })
    }
    const picture = (await page.locator('dialog video').boundingBox())!
    expect(picture.width / picture.height, screen).toBeCloseTo(16 / 9, 1)
    expect(picture.width, screen).toBeGreaterThan(240)
  }
})

test('a report with a photo and location is saved', async ({ page, context }) => {
  await context.grantPermissions(['geolocation'])
  await context.setGeolocation({ latitude: 20.2961, longitude: 85.8245, accuracy: 9 })
  await page.setViewportSize({ width: 360, height: 800 })
  await asGuest(page)
  await page.goto('/report')
  await page.locator('input[type=file]').setInputFiles(PHOTO)
  await expect(page.getByAltText('The photo you added')).toBeVisible()
  await page.getByRole('radio', { name: 'Pothole' }).check()
  await page.getByRole('button', { name: 'Use my location' }).click()
  await expect(page.getByText('within about 9 m')).toBeVisible()
  expect(await layoutProblems(page)).toEqual([])
  const saved = page.waitForResponse('**/api/reports')
  await page.getByRole('button', { name: 'Send the report' }).click()
  expect((await saved).status()).toBe(201)
  await expect(page.getByRole('heading', { name: 'It’s reported' })).toBeVisible()
  await expect(page.getByText('reported, not confirmed')).toBeVisible()
  await expect(page.getByText('The photo check isn’t sure')).toBeVisible() // the test photo is one plain pixel
  expect(await layoutProblems(page)).toEqual([])
})

test('a report without a photo or a place is not sent', async ({ page, context }) => {
  await context.clearPermissions()
  await asGuest(page)
  await page.goto('/report')
  await page.getByRole('radio', { name: 'Open manhole' }).check()
  await page.getByRole('button', { name: 'Send the report' }).click()
  await expect(page.getByText('Add a photo of the hazard first.')).toBeVisible()
  await page.locator('input[type=file]').setInputFiles(PHOTO)
  await page.getByRole('button', { name: 'Send the report' }).click()
  await expect(page.getByText('Say where it is')).toBeVisible()
  await page.getByLabel('Or describe the place').fill('Outside Gate 2')
  await page.getByRole('button', { name: 'Send the report' }).click()
  await expect(page.getByRole('heading', { name: 'It’s reported' })).toBeVisible()
})
