const STATUSES = [
  { mark: 'proven', name: 'Proven tonight', meaning: 'The video shows reflectors where they should be. An engineer still signs off the site.' },
  { mark: 'failed', name: 'Failed', meaning: 'The video shows a gap or a barrier that riders can’t see.' },
  { mark: 'silent', name: 'No proof', meaning: 'No clear video arrived by the deadline. Treated as dangerous.' },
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
