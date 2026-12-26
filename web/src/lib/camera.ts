/** Opens the back camera and blinks its torch while recording. */

export class CameraProblem extends Error {}

type WithTorch = { torch?: boolean }

const FORMATS = ['video/mp4;codecs=avc1.42E01E', 'video/mp4', 'video/webm;codecs=vp9', 'video/webm;codecs=vp8', 'video/webm']
const TORCH_WAIT_MS = 2_500
export const AFTER_PATTERN_MS = 2_000 // a slow torch runs late, and its last slot must still be in the video

const wait = (ms: number) => new Promise((done) => setTimeout(done, Math.max(0, ms)))

function open(choice: MediaTrackConstraints) {
  return navigator.mediaDevices.getUserMedia({
    audio: false,
    video: { ...choice, width: { ideal: 1280 }, height: { ideal: 720 }, frameRate: { ideal: 30 } },
  })
}

/** Phones report the torch a moment after the camera opens. */
async function hasTorch(stream: MediaStream) {
  const track = stream.getVideoTracks()[0]
  for (const until = performance.now() + TORCH_WAIT_MS; performance.now() < until; await wait(150)) {
    if ((track.getCapabilities?.() as WithTorch | undefined)?.torch) return true
  }
  return false
}

export function closeCamera(stream: MediaStream | null) {
  stream?.getTracks().forEach((track) => track.stop())
}

export async function openTorchCamera(): Promise<MediaStream> {
  if (!window.isSecureContext) throw new CameraProblem('Phones only allow the camera on a secure address. Open this page with https at the start.')
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) throw new CameraProblem('This browser can’t record video. Try Chrome on an Android phone.')
  try {
    const first = await open({ facingMode: 'environment' })
    if (await hasTorch(first)) return first
    closeCamera(first)
    // Some phones have several back cameras, and only one of them can use the torch.
    const back = (await navigator.mediaDevices.enumerateDevices()).filter((d) => d.kind === 'videoinput' && /back|rear|environment/i.test(d.label))
    for (const { deviceId } of back) {
      const other = await open({ deviceId: { exact: deviceId } })
      if (await hasTorch(other)) return other
      closeCamera(other)
    }
  } catch (error) {
    const name = error instanceof DOMException ? error.name : ''
    if (name === 'NotAllowedError') throw new CameraProblem('Pratyaksh isn’t allowed to use the camera. Allow it in your browser’s site settings, then try again.')
    if (name === 'NotFoundError' || name === 'OverconstrainedError') throw new CameraProblem('No camera was found. Open this page on a phone.')
    throw new CameraProblem('The camera couldn’t be opened. Close other apps that use it, then try again.')
  }
  throw new CameraProblem('This browser can’t switch the torch on. Open this page in Chrome on an Android phone.')
}

const setTorch = (track: MediaStreamTrack, torch: boolean) => track.applyConstraints({ advanced: [{ torch } as MediaTrackConstraintSet] })

export async function recordPattern(stream: MediaStream, pattern: number[], slotMs: number, cancelled: AbortSignal): Promise<Blob> {
  const track = stream.getVideoTracks()[0]
  const recorder = new MediaRecorder(stream, { mimeType: FORMATS.find((f) => MediaRecorder.isTypeSupported(f)), videoBitsPerSecond: 5_000_000 })
  const pieces: Blob[] = []
  let torchFailed = false
  recorder.ondataavailable = (event) => pieces.push(event.data)
  const started = new Promise((done) => recorder.addEventListener('start', done, { once: true }))
  const stopped = new Promise((done) => recorder.addEventListener('stop', done, { once: true }))
  const interrupted = () => cancelled.aborted || document.hidden || track.readyState === 'ended'

  recorder.start()
  try {
    await Promise.race([started, wait(3_000)])
    const began = performance.now()
    let lit = false
    // The extra "off" at the end switches the torch off after the last slot.
    for (const [slot, on] of [...pattern, 0].entries()) {
      await wait(began + slot * slotMs - performance.now())
      if (interrupted()) throw new CameraProblem('The recording was interrupted. Keep this page open and record again.')
      if (Boolean(on) === lit) continue
      lit = Boolean(on)
      // Not waited for: one slow switch must not push the rest of the pattern late.
      setTorch(track, lit).catch(() => (torchFailed = true))
    }
    await wait(AFTER_PATTERN_MS)
  } finally {
    if (recorder.state !== 'inactive') recorder.stop()
    setTorch(track, false).catch(() => {})
  }
  await Promise.race([stopped, wait(5_000)])
  if (torchFailed) throw new CameraProblem('The torch stopped answering. Close other apps that use it, then record again.')
  const video = new Blob(pieces, { type: recorder.mimeType })
  if (!video.size) throw new CameraProblem('Nothing was recorded. Try again.')
  return video
}
