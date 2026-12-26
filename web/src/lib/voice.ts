/** The recorded voice. If a clip can't play, the phone's own voice says the same words. */

const LINES = {
  'warnings-on': 'Warnings are on. Keep watching the road.',
  'road-work': 'Slow down. Road work ahead. It may be hard to see.',
  pothole: 'Slow down. Pothole ahead.',
  'open-manhole': 'Slow down. Open manhole ahead.',
  'unsafe-road-work': 'Slow down. Unsafe road work ahead.',
  'road-hazard': 'Slow down. Road hazard ahead.',
  'in-300': 'In 300 metres.',
  'in-250': 'In 250 metres.',
  'in-200': 'In 200 metres.',
  'in-150': 'In 150 metres.',
  'in-100': 'In 100 metres.',
  'in-50': 'In 50 metres.',
  'very-close': 'It is very close.',
  'location-lost': 'Your location is lost. Warnings have stopped. Watch the road.',
  'out-of-date': 'Warnings may be out of date. Treat every road work as dangerous.',
  'warnings-off': 'Warnings are off.',
  'fit-site': 'Fit the whole site between the white guides.',
  recording: 'Recording. Hold the phone still.',
  checking: 'Done. Checking the video.',
  passed: 'The reflectors shone back. This does not mean the site is safe.',
  failed: 'Failed. Riders may not see this site. Fix the gap, then record again.',
  unclear: 'Not clear, so it does not count. Please record again.',
  'not-sent': 'The video was not sent. Please send it again.',
} as const
export type Line = keyof typeof LINES

const LONGEST_CLIP_MS = 8_000
const files = import.meta.glob<string>('../voice/*.mp3', { eager: true, query: '?url', import: 'default' })
const address = (line: Line | 'silence') => files[`../voice/${line}.mp3`]

// One player for everything: phones let it speak later because a tap started it once.
const player = new Audio()
const ready = new Map<Line, string>()
let turn = 0 // goes up whenever something newer should be heard instead

/** Keeps every clip on the phone, so warnings still speak where there's no signal. */
export function fetchVoice() {
  for (const line of Object.keys(LINES) as Line[]) {
    if (ready.has(line)) continue
    fetch(address(line)).then((r) => (r.ok ? r.blob() : Promise.reject())).then((clip) => ready.set(line, URL.createObjectURL(clip)), () => {})
  }
}

/** Call from a tap that isn't followed by a line at once. Phones only allow sound that a tap started. */
export function unlockVoice() {
  stopVoice()
  delete player.dataset.line
  player.src = address('silence')
  player.play().catch(() => {})
}

export function stopVoice() {
  turn++
  player.pause()
  window.speechSynthesis?.cancel()
}

/** Says the lines one after another, in place of anything being said now. True once they were all said. */
export async function say(...lines: Line[]): Promise<boolean> {
  stopVoice()
  const mine = turn
  for (const line of lines) {
    if (!(await playClip(line, () => mine === turn)) && mine === turn) await speak(LINES[line])
    if (mine !== turn) return false
  }
  return true
}

function playClip(line: Line, wanted: () => boolean) {
  return new Promise<boolean>((done) => {
    const finish = (played: boolean) => {
      clearTimeout(limit)
      clearInterval(watch)
      player.onended = player.onerror = null
      done(played)
    }
    const limit = setTimeout(() => finish(false), LONGEST_CLIP_MS)
    const watch = setInterval(() => { if (!wanted()) finish(true) }, 100)
    player.dataset.line = line
    player.src = ready.get(line) ?? address(line)
    player.onended = () => finish(true)
    player.onerror = () => finish(false)
    player.play().catch(() => finish(!wanted()))
  })
}

function speak(words: string) {
  return new Promise<void>((done) => {
    if (!window.speechSynthesis) return done()
    const spoken = new SpeechSynthesisUtterance(words)
    const limit = setTimeout(done, LONGEST_CLIP_MS)
    spoken.onend = spoken.onerror = () => { clearTimeout(limit); done() }
    window.speechSynthesis.speak(spoken)
  })
}

/** The nearest recorded distance. */
export function distanceLine(metres: number): Line {
  const steps = [50, 100, 150, 200, 250, 300] as const
  return metres < 35 ? 'very-close' : `in-${steps.reduce((best, s) => (Math.abs(s - metres) < Math.abs(best - metres) ? s : best))}`
}
