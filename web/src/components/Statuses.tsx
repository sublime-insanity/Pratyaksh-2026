export type Status = 'proven' | 'failed' | 'silent' | 'late' | 'waiting' | 'excused'

export const STATUSES: { mark: Status; name: string; meaning: string }[] = [
  { mark: 'proven', name: 'Proven tonight', meaning: 'The video shows reflectors where they should be. An engineer still signs off the site.' },
  { mark: 'failed', name: 'Failed', meaning: 'The video shows a gap or a barrier that riders can’t see.' },
  { mark: 'silent', name: 'No proof', meaning: 'No clear video arrived by the deadline. Treated as dangerous.' },
  { mark: 'late', name: 'Late', meaning: 'A good video came after the deadline, so riders were left without proof.' },
  { mark: 'waiting', name: 'Not proven yet', meaning: 'Tonight’s deadline hasn’t passed. Riders still see a warning.' },
  { mark: 'excused', name: 'Excused, not proven', meaning: 'An officer excused tonight. Their name stays on the record.' },
]

export function Statuses() {
  return (
    <dl className="statuses">
      {STATUSES.map((s) => (
        <div key={s.mark}>
          <dt><span className={`mark ${s.mark}`} aria-hidden="true" />{s.name}</dt>
          <dd>{s.meaning}</dd>
        </div>
      ))}
    </dl>
  )
}
