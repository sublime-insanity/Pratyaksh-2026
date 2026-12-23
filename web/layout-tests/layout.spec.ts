import { expect, test, type Page } from '@playwright/test'

const SCREENS = {
  'small phone': [320, 568],
  'android phone': [360, 800],
  'iphone': [390, 844],
  'phone on its side': [844, 390],
  'small phone on its side': [568, 320],
  'tablet': [768, 1024],
  'just below tablet': [767, 1024],
  'tablet on its side': [1024, 768],
  'large tablet': [1024, 1366],
  'laptop': [1280, 720],
  'wide desktop': [1920, 1080],
} as const
const PAGES = ['/', '/record', '/control', '/map', '/no-such-page']

/** Everything a person could miss: sideways scrolling, cut-off text, tiny buttons, hidden controls. */
async function layoutProblems(page: Page) {
  return page.evaluate(async () => {
    await document.fonts.ready
    const found: string[] = []
    const name = (e: Element) => `${e.tagName.toLowerCase()}.${e.getAttribute('class') ?? ''} "${(e.textContent ?? '').trim().slice(0, 30)}"`
    const width = document.documentElement.clientWidth
    if (document.documentElement.scrollWidth > width) found.push(`page scrolls sideways: ${document.documentElement.scrollWidth} > ${width}`)

    for (const e of document.querySelectorAll('h1, h2, p, a, button, strong, span, dt, dd, li, label, input, select')) {
      if (e.matches('.skip')) continue
      const box = e.getBoundingClientRect()
      if (!box.width || !box.height) continue
      if (box.left < -0.5 || box.right > width + 0.5) found.push(`off the side: ${name(e)}`)
      if (e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).display !== 'inline') found.push(`text cut off: ${name(e)}`)
    }

    for (const e of document.querySelectorAll('a, button, input, select')) {
      if (e.matches('.skip')) continue
      const size = e.getBoundingClientRect()
      if (size.height < 44 || size.width < 44) found.push(`too small to tap: ${name(e)}`)
      e.scrollIntoView({ block: 'center' })
      const box = e.getBoundingClientRect()
      const top = document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2)
      if (!top || !(e.contains(top) || top.contains(e))) found.push(`covered by something: ${name(e)}`)
    }

    // The bottom tabs must not hide the end of the page.
    window.scrollTo(0, document.documentElement.scrollHeight)
    const menu = document.querySelector('.menu')!
    if (getComputedStyle(menu).position === 'fixed') {
      const end = document.querySelector('main')!.getBoundingClientRect().bottom
      if (end > menu.getBoundingClientRect().top + 1) found.push('the bottom tabs hide the end of the page')
    }
    return found
  })
}

for (const [screen, [width, height]] of Object.entries(SCREENS)) {
  for (const path of PAGES) {
    test(`${path} fits a ${screen}`, async ({ page }) => {
      await page.setViewportSize({ width, height })
      await page.goto(path)
      await expect(page.locator('h1')).toBeVisible()
      expect(await layoutProblems(page)).toEqual([])
      await expect(page.locator('.menu a')).toHaveCount(4)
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
  for (const [label, heading] of [['Record', 'Record tonight’s proof'], ['Control room', 'Tonight’s open road works'], ['Rider map', 'Road works near you']]) {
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
