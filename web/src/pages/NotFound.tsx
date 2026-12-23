import { Link } from 'react-router'

export function NotFound() {
  return (
    <div className="page day">
      <div className="wrap narrow">
        <h1>This page doesn’t exist</h1>
        <p>The address may be mistyped, or the page may have moved.</p>
        <Link className="button" to="/">Go to the home page</Link>
      </div>
    </div>
  )
}
