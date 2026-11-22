export function contextSearch(search: string): URLSearchParams {
  const source = new URLSearchParams(search)
  const params = new URLSearchParams()
  for (const key of ['project', 'app', 'scope']) {
    const value = source.get(key)
    if (value) params.set(key, value)
  }
  return params
}

export function runLocation(search: string, runId: string) {
  const params = contextSearch(search)
  params.set('run', runId)
  return { pathname: '/execution', search: '?' + params }
}
