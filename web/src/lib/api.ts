/** The server answered, but said no. Its message is written for people. */
export class Refused extends Error {}

/** No answer came back, so sending the same thing again may work. */
export class NoAnswer extends Error {}

/** The engineer code is wrong or missing. */
export class NotAllowed extends Refused {}

const GIVE_UP_AFTER_MS = 90_000

export type Engineer = { name: string; code: string }

/** Kept until this tab is closed. */
export function getEngineer(): Engineer | null {
  return JSON.parse(sessionStorage.getItem('engineer') ?? 'null')
}

export function setEngineer(engineer: Engineer | null) {
  if (engineer) sessionStorage.setItem('engineer', JSON.stringify(engineer))
  else sessionStorage.removeItem('engineer')
}

export async function call<T>(path: string, body?: FormData | object): Promise<T> {
  const sent = body === undefined ? {} : body instanceof FormData ? { body } : { body: JSON.stringify(body) }
  const headers: Record<string, string> = { 'X-Engineer-Code': encodeURIComponent(getEngineer()?.code ?? '') }
  if (typeof (sent as { body?: unknown }).body === 'string') headers['Content-Type'] = 'application/json'
  let response: Response
  let answer: unknown
  try {
    response = await fetch(`/api${path}`, {
      method: body === undefined ? 'GET' : 'POST',
      signal: AbortSignal.timeout(GIVE_UP_AFTER_MS),
      headers,
      ...sent,
    })
    answer = await response.json()
  } catch {
    throw new NoAnswer('Pratyaksh didn’t answer. Check your connection.')
  }
  if (!response.ok) {
    const detail = (answer as { detail?: unknown } | null)?.detail
    throw new (response.status === 401 ? NotAllowed : Refused)(typeof detail === 'string' ? detail : 'Something in this form isn’t right. Check it and try again.')
  }
  return answer as T
}
