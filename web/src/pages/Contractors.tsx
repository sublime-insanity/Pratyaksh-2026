import { useState, type FormEvent } from 'react'
import { CopyLink } from '../components/SiteParts'
import { call } from '../lib/api'
import { useFresh } from '../lib/useFresh'

type Contractor = { id: string; name: string; joined: boolean; join_key: string | null; open_sites: number }

export function Contractors() {
  const { data, problem, load } = useFresh<Contractor[]>('/contractors', 30_000)
  const [failed, setFailed] = useState('')

  async function send(path: string, body: object) {
    setFailed('')
    try {
      await call(path, body)
    } catch (error) {
      setFailed((error as Error).message)
    }
    await load()
  }

  function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    send('/contractors', { name: new FormData(form).get('name') }).then(() => form.reset())
  }

  return (
    <div className="page day">
      <div className="wrap">
        <h1>Contractors</h1>
        <p>Each contractor signs in and sees only their own road works.</p>
        <form className="form add-line" onSubmit={add}>
          <label className="field"><span>Company name</span><input name="name" required minLength={2} maxLength={120} autoComplete="off" /></label>
          <button type="submit" className="button">Add a contractor</button>
        </form>
        {(problem || failed) && <p role="alert" className="problem">{failed || problem}</p>}
        {data?.length === 0 && <p>No contractors yet.</p>}
        {!!data?.length && (
          <ul className="cards">
            {data.map((c) => (
              <li key={c.id} className="card">
                <h2 className="card-title">{c.name}</h2>
                <p>{c.open_sites === 1 ? '1 open site' : `${c.open_sites} open sites`}</p>
                {c.joined ? (
                  <>
                    <p><strong>Joined</strong></p>
                    <details>
                      <summary>Lost password?</summary>
                      <div className="more">
                        <div>
                          <p>A new joining link ends their current sign-in at once. Their sites and records stay.</p>
                          <button type="button" className="button outline" onClick={() => send(`/contractors/${c.id}/new-link`, {})}>Make a new link</button>
                        </div>
                      </div>
                    </details>
                  </>
                ) : (
                  <>
                    <p><strong>Not joined yet.</strong> Send them this link. It works once.</p>
                    <CopyLink path={`/join/${c.join_key}`} />
                  </>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}
