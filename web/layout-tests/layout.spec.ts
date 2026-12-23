import { expect, test } from '@playwright/test'
import { layoutProblems, SCREENS } from './problems'

const PAGES = ['/', '/report', '/record', '/control', '/map', '/no-such-page']

for (const [screen, [width, height]] of Object.entries(SCREENS)) {
  for (const path of PAGES) {
    test(`${path} fits a ${screen}`, async ({ page }) => {
      await page.setViewportSize({ width, height })
      await page.goto(path)
      await expect(page.locator('h1')).toBeVisible()
      expect(await layoutProblems(page)).toEqual([])
      await expect(page.locator('.menu a')).toHaveCount(5)
      for (const link of await page.locator('.menu a').all()) await expect(link).toBeInViewport({ ratio: 1 })
    })
  }
}

test('pages still fit when the reader uses larger text', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 })
  for (const path of PAGES) {
    await page.goto(path)
    await page.addStyleTag({ content: 'html { font-size: 130% }' })
    expect(await layoutProblems(page), path).toEqual([])
  }
})

test('the whole pit and both barricades show on every screen', async ({ page }) => {
  for (const [screen, [width, height]] of Object.entries(SCREENS)) {
    await page.setViewportSize({ width, height })
    await page.goto('/')
    const outside = await page.evaluate(() => {
      const scene = document.querySelector('.hero')!.getBoundingClientRect()
      const text = document.querySelector('.hero-note')!.getBoundingClientRect()
      return [...document.querySelectorAll('.hazard')].filter((e) => {
        const box = e.getBoundingClientRect()
        const cut = box.left < scene.left || box.right > scene.right || box.top < scene.top || box.bottom > scene.bottom
        const underText = box.left < text.right && box.right > text.left && box.top < text.bottom && box.bottom > text.top
        return cut || underText
      }).length
    })
    expect(outside, screen).toBe(0)
  }
})

test('the menu opens every page', async ({ page }) => {
  await page.goto('/')
  for (const [label, heading] of [['Report', 'Report a hazard'], ['Night check', 'Record tonight’s proof'], ['Control room', 'Tonight’s open road works'], ['Rider map', 'Road works near you']]) {
    await page.getByRole('navigation').getByRole('link', { name: label }).click()
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(heading)
    await expect(page).toHaveTitle(`${label} | Pratyaksh`)
  }
})

test('the torch button changes the scene', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Switch the torch on' }).click()
  await expect(page.getByText('Good reflectors shine back')).toBeVisible()
  await expect(page.locator('.beam')).toHaveAttribute('opacity', '1')
})

test('losing the server shows a warning, and the page still fits', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 568 })
  await page.route('**/api/health', (route) => route.abort())
  await page.goto('/map')
  await expect(page.getByRole('alert')).toContainText('treat every road work as dangerous')
  expect(await layoutProblems(page)).toEqual([])
})

test('no warning while the server answers', async ({ page }) => {
  const answered = page.waitForResponse('**/api/health')
  await page.goto('/')
  await answered
  await expect(page.locator('.warning')).toHaveCount(0)
})
