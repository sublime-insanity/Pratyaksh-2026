import { useState } from 'react'
import { Link } from 'react-router'
import { Icon } from '../components/Icon'
import { NightRoad } from '../components/NightRoad'
import { PARTIES } from './SignIn'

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
        <h2 id="places-title">Who are you?</h2>
        <ul>
          {PARTIES.map((p) => (
            <li key={p.role}>
              <Link to={`/signin/${p.role}`}>
                <strong>{p.name}</strong>
                <span>{p.does}</span>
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
