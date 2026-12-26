import { useEffect, useRef, useState } from 'react'
import { call, NoAnswer } from '../lib/api'
import { AFTER_PATTERN_MS, closeCamera, openTorchCamera, recordPattern } from '../lib/camera'
import { say } from '../lib/voice'
import type { Answer } from './CheckAnswer'

type Guide = { left: number; right: number; top: number; bottom: number }
export type Check = { id: string; pattern: number[]; slot_ms: number }
type Stage = 'opening' | 'ready' | 'recording' | 'checking' | 'problem'

const percent = (part: number) => `${part * 100}%`

/** Full-screen camera with guides. Asks for a new torch pattern each time, records it and sends the video. */
export function Camera({ ask, onAnswer, onClose }: { ask: () => Promise<Check>; onAnswer: (a: Answer) => void; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const video = useRef<HTMLVideoElement>(null)
  const stream = useRef<MediaStream | null>(null)
  const closed = useRef(new AbortController())
  const [stage, setStage] = useState<Stage>('opening')
  const [problem, setProblem] = useState('')
  const [guide, setGuide] = useState<Guide | null>(null)
  const [shape, setShape] = useState(16 / 9)
  const [seconds, setSeconds] = useState(0)
  const [unsent, setUnsent] = useState<{ id: string; video: Blob } | null>(null)
  const [attempt, setAttempt] = useState(0)

  const fail = (error: unknown) => {
    if (closed.current.signal.aborted) return
    setProblem(error instanceof Error ? error.message : 'Something went wrong. Try again.')
    setStage('problem')
  }

  useEffect(() => {
    if (!dialog.current?.open) dialog.current?.showModal()
    const leaving = new AbortController()
    closed.current = leaving
    setStage('opening')
    Promise.all([openTorchCamera(), call<Guide>('/night-checks/guide')]).then(
      ([opened, box]) => {
        if (leaving.signal.aborted) return closeCamera(opened)
        stream.current = opened
        setGuide(box)
        if (video.current) video.current.srcObject = opened
        setStage('ready')
        say('fit-site')
      },
      (error) => {
        if (!leaving.signal.aborted) fail(error)
      },
    )
    return () => {
      leaving.abort()
      closeCamera(stream.current)
      stream.current = null
    }
  }, [attempt])

  async function send(id: string, recording: Blob) {
    setStage('checking')
    say('checking')
    setUnsent(null)
    const form = new FormData()
    form.append('video', recording, 'night-check')
    try {
      const answer = await call<Answer>(`/night-checks/${id}/video`, form)
      if (!closed.current.signal.aborted) onAnswer(answer)
    } catch (error) {
      if (error instanceof NoAnswer) {
        setUnsent({ id, video: recording })
        if (!closed.current.signal.aborted) say('not-sent')
      }
      fail(error)
    }
  }

  async function record() {
    if (!stream.current) return
    try {
      // A fresh pattern for every recording, so an old video can't be used.
      const check = await ask()
      setSeconds((check.pattern.length * check.slot_ms + AFTER_PATTERN_MS) / 1000)
      setStage('recording')
      say('recording')
      const recording = await recordPattern(stream.current, check.pattern, check.slot_ms, closed.current.signal)
      await send(check.id, recording)
    } catch (error) {
      fail(error)
    }
  }

  const showsCamera = stage === 'ready' || stage === 'recording'
  return (
    <dialog ref={dialog} className="camera" aria-label="Camera" onCancel={(e) => { e.preventDefault(); onClose() }}>
      <div className="camera-view" hidden={!showsCamera}>
        <div className="camera-frame" style={{ '--shape': shape } as React.CSSProperties}>
          <video ref={video} autoPlay playsInline muted onLoadedMetadata={(e) => setShape(e.currentTarget.videoWidth / e.currentTarget.videoHeight || 16 / 9)} />
          {guide && (
            <div className="guide" style={{ left: percent(guide.left), right: percent(1 - guide.right), top: percent(guide.top), bottom: percent(1 - guide.bottom) }} />
          )}
        </div>
      </div>
      <div className="camera-panel" aria-live="polite">
        {stage === 'opening' && <p>Opening the camera…</p>}
        {stage === 'ready' && (
          <>
            <p>Fit the whole site between the white guides, edge to edge. Hold the phone sideways if it’s wide.</p>
            <button type="button" className="button" onClick={record}>Start recording</button>
          </>
        )}
        {stage === 'recording' && (
          <>
            <p><strong>Hold still.</strong> The torch is blinking.</p>
            <div className="progress"><span style={{ animationDuration: `${seconds}s` }} /></div>
          </>
        )}
        {stage === 'checking' && <p>Checking the video. This takes a few seconds…</p>}
        {stage === 'problem' && (
          <>
            <p role="alert">{problem}</p>
            {unsent
              ? <button type="button" className="button" onClick={() => send(unsent.id, unsent.video)}>Send again</button>
              : <button type="button" className="button" onClick={() => setAttempt(attempt + 1)}>Try again</button>}
          </>
        )}
        <button type="button" className="button quiet" onClick={onClose}>Close the camera</button>
      </div>
    </dialog>
  )
}
