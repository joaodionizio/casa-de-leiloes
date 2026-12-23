// The opt-in is not a general-purpose URL. Playwright owns the local server.
export function realStackTarget(value: string | undefined): string {
  if (value === undefined || value === '') return ''
  if (value === 'http://localhost:8765' || value === 'http://127.0.0.1:8765') {
    return 'http://127.0.0.1:8765'
  }
  throw new Error('Real-stack tests require the dedicated local server on port 8765')
}
