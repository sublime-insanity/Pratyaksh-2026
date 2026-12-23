import { Statuses } from '../components/Statuses'

export function ControlRoom() {
  return (
    <div className="page day">
      <div className="wrap">
        <h1>Tonight’s open road works</h1>
        <div className="empty">
          <h2>No road works are registered yet</h2>
          <p>Every open road work will be listed here each evening, with the most urgent first.</p>
        </div>
        <section aria-labelledby="status-title">
          <h2 id="status-title">What each result means</h2>
          <Statuses />
        </section>
      </div>
    </div>
  )
}
