import { expect, test as base, type Page } from '@playwright/test'

export { expect, type Page } from '@playwright/test'

/** Runs on example data, with the clock at 9:30 pm. */
export const DEMO = 'http://127.0.0.1:8124'
export const CODE = 'layout-test'

/** Tests never ask the real map service for pictures. */
export const test = base.extend({
  context: async ({ context }, use) => {
    await context.route('https://tile.openstreetmap.org/**', (route) => route.abort())
    await use(context)
  },
})

export type Role = 'rider' | 'contractor' | 'engineer'
const EXAMPLE_PASSWORD = 'pratyaksh' // from eval/demo.py

/** Signs in to an example account without going through the form, which has tests of its own. */
export async function signIn(page: Page, role: Role, path?: string) {
  const answer = await page.request.post(`${DEMO}/api/session`, { data: { role, username: role, password: EXAMPLE_PASSWORD } })
  expect(answer.status()).toBe(200)
  if (path) await page.goto(DEMO + path)
}

export const enterControlRoom = (page: Page, path = '/control') => signIn(page, 'engineer', path)

/** A rider who chose to continue without an account. */
export async function asGuest(page: Page) {
  await page.addInitScript(() => localStorage.setItem('pratyaksh-guest', 'yes'))
}

/** Notes which recorded lines are played, and ends each one quickly. `broken` clips fall back to the phone's own voice. */
export async function hearVoice(page: Page, broken = false) {
  await page.addInitScript((broken) => {
    const said: string[] = []
    Object.assign(window, { said })
    HTMLMediaElement.prototype.play = async function () {
      if (!this.dataset.line) return
      if (broken) throw new DOMException('No sound', 'NotSupportedError')
      said.push(this.dataset.line)
      setTimeout(() => this.onended?.(new Event('ended')), 60)
    }
    window.speechSynthesis.speak = (words) => { said.push(words.text); setTimeout(() => words.onend?.(new Event('end') as SpeechSynthesisEvent), 60) }
  }, broken)
  return () => page.evaluate(() => (window as unknown as { said: string[] }).said)
}

/** Everything a person could miss: sideways scrolling, cut-off text, tiny buttons, hidden controls. */
export async function layoutProblems(page: Page, inside = 'body') {
  return page.evaluate(async (inside) => {
    await document.fonts.ready
    const found: string[] = []
    const root = document.querySelector(inside)!
    const name = (e: Element) => `${e.tagName.toLowerCase()}.${e.getAttribute('class') ?? ''} "${(e.textContent ?? '').trim().slice(0, 30)}"`
    const width = document.documentElement.clientWidth
    if (document.documentElement.scrollWidth > width) found.push(`page scrolls sideways: ${document.documentElement.scrollWidth} > ${width}`)

    for (const e of root.querySelectorAll('h1, h2, h3, h4, p, summary, a, button, strong, span, dt, dd, li, label, legend, input, select, textarea, img, video, figcaption')) {
      if (e.matches('.skip') || e.closest('.leaflet-pane')) continue // map pictures are cut to the map's edge on purpose
      const box = e.getBoundingClientRect()
      if (!e.checkVisibility() || !box.width || !box.height) continue // for example inside closed details
      if (box.left < -0.5 || box.right > width + 0.5) found.push(`off the side: ${name(e)}`)
      if (e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).display !== 'inline') found.push(`text cut off: ${name(e)}`)
    }

    for (const e of root.querySelectorAll('a, button, input, select, textarea, summary')) {
      if (e.matches('.skip') || !e.checkVisibility() || !e.getBoundingClientRect().width) continue
      const size = e.getBoundingClientRect()
      if (size.height < 44 || size.width < 44) found.push(`too small to tap: ${name(e)}`)
      e.scrollIntoView({ block: 'center' })
      const box = e.getBoundingClientRect()
      const top = document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2)
      if (!top || !(e.contains(top) || top.contains(e))) found.push(`covered by something: ${name(e)}`)
    }

    // The bottom tabs must not hide the end of the page.
    window.scrollTo(0, document.documentElement.scrollHeight)
    const menu = document.querySelector('.menu')
    if (menu && getComputedStyle(menu).position === 'fixed') {
      const end = document.querySelector('main')!.getBoundingClientRect().bottom
      if (end > menu.getBoundingClientRect().top + 1) found.push('the bottom tabs hide the end of the page')
    }
    return found
  }, inside)
}

export const SCREENS = {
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
