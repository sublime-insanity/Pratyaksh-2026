import { useState } from 'react'
import { Link } from 'react-router'
import { Icon } from '../components/Icon'
import { NightRoad } from '../components/NightRoad'

const PLACES = [
  { to: '/report', where: 'Next to a hazard', what: 'Report a pothole, an open manhole or an unsafe road work with a photo.' },
  { to: '/record', where: 'At the road work', what: 'Record tonight’s video to show that riders can see the barriers.' },
  { to: '/control', where: 'In the office', what: 'See which sites are proven, which failed, and which have gone silent.' },
  { to: '/map', where: 'On the road', what: 'Check for road works near you that nobody has proven tonight.' },
]

export function Home() {
  const [torch, setTorch] = useState(false)

  return (
    <>
      <section className="hero">
        <NightRoad torch={torch} />
        <div className="wrap hero-text">
          <h1><span>There is a hole in this road.</span> <span>Would you see it in time?</span></h1>
          <p>Pratyaksh is Sanskrit for “before the eyes”. It makes every open road work prove, every night, that riders and pedestrians can see it.</p>
          <button type="button" className="button" onClick={() => setTorch(!torch)}>
            {torch ? 'Switch the torch off' : 'Switch the torch on'}
          </button>
          <p className="hero-note" aria-live="polite">
            {torch ? 'Good reflectors shine back. That is what Pratyaksh checks.' : 'This is what a rider sees without good reflectors.'}
          </p>
        </div>
      </section>

      <section className="wrap places" aria-labelledby="places-title">
        <h2 id="places-title">Where are you tonight?</h2>
        <ul>
          {PLACES.map((p) => (
            <li key={p.to}>
              <Link to={p.to}>
                <strong>{p.where}</strong>
                <span>{p.what}</span>
                <Icon name="arrow" />
              </Link>
            </li>
          ))}
        </ul>
      </section>

      <section className="rule">
        <div className="wrap">
          <h2>Silence means danger.</h2>
          <p>If no proof arrives by the deadline, Pratyaksh treats the site as dangerous and raises an alert. Nobody has to complain first.</p>
        </div>
      </section>
    </>
  )
}
