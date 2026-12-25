import { useState } from 'react'

export type Answer = { outcome: 'pass' | 'fail' | 'unknown'; reason: string; message: string; practice: boolean; picture: string | null }

const TITLES = {
  pass: { mark: 'proven', title: 'Reflectors shone back' },
  fail: { mark: 'failed', title: 'Failed: riders may not see this' },
  unknown: { mark: 'silent', title: 'Not clear, so it doesn’t count' },
}
const PANELS = [
  { side: 'right', caption: 'What shone back. Green is a reflector, red is a gap.' },
  { side: 'left', caption: 'Torch off' },
  { side: 'center', caption: 'Torch on' },
]

export function CheckAnswer({ answer, onAgain }: { answer: Answer; onAgain: () => void }) {
  const [shape, setShape] = useState(16 / 9)
  const { mark, title } = TITLES[answer.outcome]
  return (
    <section className="answer" aria-labelledby="answer-title">
      <h2 id="answer-title"><span className={`mark ${mark}`} aria-hidden="true" />{title}</h2>
      <p>{answer.message}</p>
      <p className="aside">{answer.practice
        ? 'This was a practice check. It isn’t proof for any road work, and it never means a site is safe.'
        : 'This answer is saved for this road work, and the engineer can see it. It never means the site is safe.'}</p>
      <button type="button" className="button" onClick={onAgain}>Record again</button>
      {answer.picture && (
        <div className="panels">
          {PANELS.map((p) => (
            <figure key={p.side}>
              {/* The server sends one wide picture of three parts. Each figure shows one part. */}
              <img
                src={answer.picture!}
                alt=""
                style={{ objectPosition: p.side, aspectRatio: shape }}
                onLoad={(e) => setShape((e.currentTarget.naturalWidth - 8) / 3 / e.currentTarget.naturalHeight)}
              />
              <figcaption>{p.caption}</figcaption>
            </figure>
          ))}
        </div>
      )}
    </section>
  )
}
