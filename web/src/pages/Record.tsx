import { useState, type FormEvent } from 'react'
import { Camera } from '../components/Camera'
import { CheckAnswer, type Answer } from '../components/CheckAnswer'

const STEPS = [
  { title: 'Wait until dark', text: 'A daytime video can’t show what riders see at night.' },
  { title: 'Stand where riders approach', text: 'Face the barriers from the road, not from inside the site.' },
  { title: 'Hold still while the torch blinks', text: 'The pattern changes every time, so an old video won’t pass.' },
]

export function Record() {
  const [width, setWidth] = useState('3')
  const [gap, setGap] = useState('1')
  const [problem, setProblem] = useState('')
  const [filming, setFilming] = useState(false)
  const [answer, setAnswer] = useState<Answer | null>(null)
  const plan = { width_m: Number(width), max_gap_m: Number(gap) }

  function start(event: FormEvent) {
    event.preventDefault()
    if (plan.max_gap_m >= plan.width_m) return setProblem('The widest gap must be smaller than the width.')
    setProblem('')
    setFilming(true)
  }

  return (
    <div className="page night">
      <div className="wrap split">
        <div>
          <h1>Record tonight’s proof</h1>
          {answer ? (
            <CheckAnswer answer={answer} onAgain={() => { setAnswer(null); setFilming(true) }} />
          ) : (
            <>
              <p>No road work is assigned to you yet. Until then you can try a practice check on anything reflective, such as number plates or safety vests in a dark place.</p>
              <form className="form" onSubmit={start}>
                <div className="pair">
                  <label className="field">
                    <span>Width of the row, in metres</span>
                    <input type="number" inputMode="decimal" required min="0.3" max="60" step="0.1" value={width} onChange={(e) => setWidth(e.target.value)} />
                  </label>
                  <label className="field">
                    <span>Widest gap allowed, in metres</span>
                    <input type="number" inputMode="decimal" required min="0.1" max="30" step="0.1" value={gap} onChange={(e) => setGap(e.target.value)} />
                  </label>
                </div>
                {problem && <p role="alert" className="problem">{problem}</p>}
                <button type="submit" className="button">Open the camera</button>
                <p className="aside">Practice videos are kept on the Pratyaksh server so the checker can be improved.</p>
              </form>
            </>
          )}
        </div>
        <section aria-labelledby="steps-title">
          <h2 id="steps-title">How to record</h2>
          <ol className="steps">
            {STEPS.map((s) => (
              <li key={s.title}>
                <strong>{s.title}</strong>
                <span>{s.text}</span>
              </li>
            ))}
          </ol>
        </section>
      </div>
      {filming && <Camera plan={plan} onAnswer={(a) => { setAnswer(a); setFilming(false) }} onClose={() => setFilming(false)} />}
    </div>
  )
}
