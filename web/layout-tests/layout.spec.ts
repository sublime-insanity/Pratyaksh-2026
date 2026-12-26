import { asGuest, DEMO, expect, layoutProblems, SCREENS, signIn, test, type Page, type Role } from './problems'

const OPEN = ['/', '/signin', '/signin/rider', '/signin/contractor', '/signin/engineer', '/join/used-link', '/no-such-page']
const OWN: Record<Role, string[]> = {
  rider: ['/map', '/report', '/my-reports'],
  contractor: ['/sites', '/record', '/report'],
  engineer: ['/control', '/control/new', '/contractors'],
}
const ROLES = Object.keys(OWN) as Role[]

async function fits(page: Page, path: string) {
  await expect(page.locator('h1'), path).toBeVisible()
  expect(await layoutProblems(page), path).toEqual([])
}

for (const [screen, [width, height]] of Object.entries(SCREENS)) {
  test(`pages before signing in fit a ${screen}`, async ({ page }) => {
    await page.setViewportSize({ width, height })
    for (const path of OPEN) {
      await page.goto(path)
      await fits(page, path)
      await expect(page.locator('.menu')).toHaveCount(0)
    }
    await page.goto('/signin/engineer')
    await page.getByRole('button', { name: 'Create an account' }).click()
    await fits(page, 'new engineer account')
  })

  for (const role of ROLES) {
    test(`every ${role} page fits a ${screen}`, async ({ page }) => {
      await page.setViewportSize({ width, height })
      await signIn(page, role)
      for (const path of OWN[role]) {
        await page.goto(DEMO + path)
        await expect(page).toHaveURL(DEMO + path)
        await fits(page, path)
        await expect(page.locator('.menu a')).toHaveCount(3)
        for (const link of await page.locator('.menu a').all()) await expect(link).toBeInViewport({ ratio: 1 })
        await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible()
      }
    })
  }
}

test('pages still fit when the reader uses larger text', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 })
  const check = async (path: string) => {
    await page.goto(path)
    await page.addStyleTag({ content: 'html { font-size: 130% }' })
    await fits(page, path)
  }
  for (const path of OPEN) await check(path)
  for (const role of ROLES) {
    await signIn(page, role)
    for (const path of OWN[role]) await check(DEMO + path)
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

test('each menu opens only its own pages', async ({ page }) => {
  const menus: Record<Role, [string, string][]> = {
    rider: [['Rider map', 'Road works near you'], ['Report', 'Report a hazard'], ['My reports', 'My reports']],
    contractor: [['My sites', 'My sites tonight'], ['Practice', 'Practise a night check'], ['Report', 'Report a hazard']],
    engineer: [['Control room', 'Tonight’s open road works'], ['Add a road work', 'Add a road work'], ['Contractors', 'Contractors']],
  }
  for (const role of ROLES) {
    await signIn(page, role, '/')
    await expect(page.locator('.menu a')).toHaveText(menus[role].map(([label]) => label))
    for (const [label, heading] of menus[role]) {
      await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: label, exact: true }).click()
      await expect(page.getByRole('heading', { level: 1 })).toHaveText(heading)
      await expect(page).toHaveTitle(new RegExp(`^(\\(\\d+\\) )?${label} \\| Pratyaksh$`)) // the control room puts its count first
    }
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
  await asGuest(page)
  await page.goto('/map')
  await expect(page.getByRole('alert').first()).toContainText('treat every road work as dangerous')
  expect(await layoutProblems(page)).toEqual([])
})

test('no warning while the server answers', async ({ page }) => {
  const answered = page.waitForResponse('**/api/health')
  await page.goto('/')
  await answered
  await expect(page.locator('.warning')).toHaveCount(0)
})
