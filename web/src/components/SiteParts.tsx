import { useState } from 'react'
import { STATUSES, type Status } from './Statuses'

export const nameOf = (status: Status) => STATUSES.find((s) => s.mark === status)!.name

export type Night = { night: string; status: Status }

export function Nights({ nights }: { nights: Night[] }) {
  return (
    <ul className="nights" aria-label="Recent nights, oldest first">
      {nights.map((n) => (
        <li key={n.night}><span className={`mark ${n.status}`} role="img" aria-label={nameOf(n.status)} /><span>{new Date(`${n.night}T12:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })}</span></li>
      ))}
    </ul>
  )
}

export function CopyLink({ path }: { path: string }) {
  const link = location.origin + path
  const [copied, setCopied] = useState(false)
  return (
    <div>
      <p className="link">{link}</p>
      <div className="actions">
        <button type="button" className="button outline" onClick={() => navigator.clipboard?.writeText(link).then(() => setCopied(true), () => {})}>{copied ? 'Copied' : 'Copy the link'}</button>
      </div>
    </div>
  )
}
