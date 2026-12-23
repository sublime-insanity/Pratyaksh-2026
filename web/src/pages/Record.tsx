import { Link } from 'react-router'

const STEPS = [
  { title: 'Wait until dark', text: 'A daytime video can’t show what riders see at night.' },
  { title: 'Stand where riders approach', text: 'Face the barriers from the road, not from inside the site.' },
  { title: 'Hold still while the torch blinks', text: 'The pattern changes every time, so an old video won’t pass.' },
]

export function Record() {
  return (
    <div className="page night">
      <div className="wrap split">
        <div>
          <h1>Record tonight’s proof</h1>
          <div className="empty">
            <h2>No road work is assigned to you yet</h2>
            <p>An engineer registers each road work first. It then appears here with its deadline for tonight.</p>
            <Link className="button" to="/control">Open the control room</Link>
          </div>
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
    </div>
  )
}
