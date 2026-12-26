import type { Page } from '@playwright/test'

type Fake = { torch: boolean; gapAt?: number; slowMs?: number; stuckTorch?: boolean }

/** SIMULATED camera: a drawn night scene whose reflectors light up when the page switches the torch on. */
export async function useFakeCamera(page: Page, fake: Fake) {
  await page.addInitScript((fake) => {
    navigator.mediaDevices.getUserMedia = async () => {
      const canvas = Object.assign(document.createElement('canvas'), { width: 1280, height: 720 })
      const pen = canvas.getContext('2d')!
      let lit = false
      const draw = () => {
        pen.fillStyle = lit ? '#202020' : '#141414'
        pen.fillRect(0, 0, 1280, 720)
        for (let i = 0; i < 5; i++) {
          if (i === fake.gapAt) continue
          pen.fillStyle = lit ? '#fff' : '#1c1c1c'
          pen.fillRect(80 + i * 228, 380, 208, 60)
        }
      }
      draw()
      const timer = setInterval(draw, 1000 / 30)
      const stream = canvas.captureStream(30)
      const [track] = stream.getVideoTracks()
      const stop = track.stop.bind(track)
      Object.assign(window, { cameraOpen: true })
      Object.assign(track, {
        getCapabilities: () => ({ torch: fake.torch }),
        applyConstraints: async (wanted: { advanced: { torch: boolean }[] }) => {
          if (fake.stuckTorch) throw new Error('stuck')
          await new Promise((done) => setTimeout(done, fake.slowMs ?? 120)) // phones take a moment
          lit = wanted.advanced[0].torch
        },
        stop: () => {
          clearInterval(timer)
          Object.assign(window, { cameraOpen: false })
          stop()
        },
      })
      return stream
    }
  }, fake)
}
