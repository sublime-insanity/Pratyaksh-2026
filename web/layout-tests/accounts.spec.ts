import { CODE, DEMO, expect, layoutProblems, SCREENS, signIn, test, type Page } from './problems'

const PASSWORD = 'only-for-tests'
const unique = (word: string) => `${word}-${Date.now()}-${Math.floor(Math.random() * 1e6)}`

async function fillLogin(page: Page, username: string, password = PASSWORD) {
  await page.getByLabel('Username').fill(username)
  await page.getByLabel(/^Password/).fill(password)
}

test('a rider creates an account, signs out and signs in again', async ({ page }) => {
  const username = unique('rider')
  await page.goto('/')
  await page.getByRole('link', { name: /Rider or pedestrian/ }).click()
  await page.getByRole('button', { name: 'Create an account' }).click()
  await page.getByLabel('Your name').fill('R. Sahu')
  await fillLogin(page, username)
  await page.getByRole('button', { name: 'Create my account' }).click()
  await expect(page).toHaveURL(/\/map$/)
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page).toHaveURL(/\/signin\/rider$/)

  await fillLogin(page, username, 'not-the-password')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page.locator('.problem')).toContainText('username or password isn’t right')
  await fillLogin(page, username)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/map$/)
  await page.reload()
  await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible()
})

test('riders can go on without an account, and see only rider pages', async ({ page }) => {
  await page.goto('/map')
  await expect(page).toHaveURL(/\/signin\/rider$/)
  await page.getByRole('button', { name: 'Continue without an account' }).click()
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Road works near you')
  await expect(page.locator('.menu a')).toHaveText(['Rider map', 'Report', 'My reports'])
  await page.goto('/my-reports')
  await expect(page.getByText('Create an account to follow your reports')).toBeVisible()
  await page.goto('/control')
  await expect(page).toHaveURL(/\/map$/)
})

test('an engineer needs the code', async ({ page }) => {
  await page.goto('/signin/engineer')
  await page.getByRole('button', { name: 'Create an account' }).click()
  await page.getByLabel('Your name').fill('A. Das')
  await fillLogin(page, unique('engineer'))
  await page.getByLabel('Engineer code').fill('गलत code')
  await page.getByRole('button', { name: 'Create my account' }).click()
  await expect(page.locator('.problem')).toContainText('engineer code isn’t right')
  await page.getByLabel('Engineer code').fill(CODE)
  await page.getByRole('button', { name: 'Create my account' }).click()
  await expect(page.getByText('Signed in as A. Das.')).toBeVisible()
})

test('typing another party’s address never opens it', async ({ page }) => {
  const own = { rider: '/map', contractor: '/sites', engineer: '/control' } as const
  const closed = {
    rider: ['/sites', '/record', '/control', '/control/new', '/contractors'],
    contractor: ['/map', '/my-reports', '/control', '/control/new', '/contractors'],
    engineer: ['/map', '/my-reports', '/report', '/sites', '/record'],
  } as const
  for (const role of ['rider', 'contractor', 'engineer'] as const) {
    await signIn(page, role)
    for (const path of closed[role]) {
      await page.goto(DEMO + path)
      await expect(page, `${role} at ${path}`).toHaveURL(DEMO + own[role])
    }
  }
})

test('the wrong choice of party says which one to choose', async ({ page }) => {
  await page.goto(`${DEMO}/signin/engineer`)
  await fillLogin(page, 'contractor', 'pratyaksh')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page.locator('.problem')).toContainText('This is a contractor account')
})

test('the demo opens each example account in one press, and only in the demo', async ({ page }) => {
  for (const [role, home] of [['rider', '/map'], ['contractor', '/sites'], ['engineer', '/control']]) {
    await page.goto(`${DEMO}/signin/${role}`)
    await page.getByRole('button', { name: `Open the example ${role} account` }).click()
    await expect(page).toHaveURL(DEMO + home)
    await page.getByRole('button', { name: 'Sign out' }).click()
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Sign in')
  }
  await page.goto('/signin/engineer')
  await expect(page.getByLabel('Username')).toBeVisible()
  await expect(page.getByText('Open the example')).toHaveCount(0)
})

test('an engineer invites a contractor, who joins and sees only their own site', async ({ page, browser }) => {
  const company = unique('Works')
  await signIn(page, 'engineer', '/contractors')
  await page.getByLabel('Company name').fill(company)
  await page.getByRole('button', { name: 'Add a contractor' }).click()
  const card = page.locator('.card').filter({ hasText: company })
  const link = await card.locator('.link').innerText()
  const site = { name: `Trench of ${company}`, contractor: company, latitude: 21.9, longitude: 84.9, width_m: 8, max_gap_m: 1.5, deadline: '23:30', depth_m: 1, in_lane: true, lit: false }
  expect((await page.request.post(`${DEMO}/api/sites`, { data: site })).status()).toBe(201)

  const theirs = await browser.newContext({ viewport: { width: 360, height: 800 } })
  const phone = await theirs.newPage()
  await phone.goto(link)
  await expect(phone.getByRole('heading', { level: 1 })).toHaveText(`Join as ${company}`)
  for (const [screen, [width, height]] of Object.entries(SCREENS)) {
    await phone.setViewportSize({ width, height })
    expect(await layoutProblems(phone), screen).toEqual([])
  }
  await fillLogin(phone, unique('works'))
  await phone.getByRole('button', { name: 'Join', exact: true }).click()
  await expect(phone.getByRole('heading', { level: 1 })).toHaveText('My sites tonight')
  await expect(phone.locator('.card')).toHaveCount(1)
  await expect(phone.locator('.card')).toContainText(site.name)
  await phone.locator('details').evaluateAll((all) => all.forEach((d) => ((d as HTMLDetailsElement).open = true)))
  for (const [screen, [width, height]] of Object.entries(SCREENS)) {
    await phone.setViewportSize({ width, height })
    expect(await layoutProblems(phone), screen).toEqual([])
  }
  await phone.getByRole('link', { name: 'Record tonight’s proof' }).click()
  await expect(phone.getByRole('button', { name: 'Open the camera' })).toBeVisible()
  await phone.getByRole('link', { name: 'Back to my sites' }).click()

  // A new link ends that sign-in, and the open page notices.
  await page.reload()
  await expect(card).toContainText('Joined')
  await card.getByText('Lost password?').click()
  await card.getByRole('button', { name: 'Make a new link' }).click()
  await expect(card).toContainText('Not joined yet.')
  await expect(phone).toHaveURL(/\/signin\/contractor$/, { timeout: 20_000 })
  await phone.goto(link)
  await expect(phone.locator('.problem')).toContainText('has been used or replaced')
  await theirs.close()
})

test('a signed-in rider follows their report', async ({ page }) => {
  await signIn(page, 'rider')
  const place = unique('Gate')
  const sent = await page.request.post(`${DEMO}/api/reports`, {
    multipart: { kind: 'pothole', place, photo: { name: 'road.png', mimeType: 'image/png', buffer: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64') } },
  })
  expect(sent.status()).toBe(201)
  await page.goto(`${DEMO}/my-reports`)
  await expect(page.locator('.lines li').filter({ hasText: place })).toContainText('Waiting for an engineer to check it.')
  expect(await layoutProblems(page)).toEqual([])
})
