// This signal contains no identity or credential. Each tab verifies its own cookie.
const CHANNEL = 'atrio.session'
const STORAGE_SIGNAL = 'atrio.session.changed'

function openChannel(): BroadcastChannel | null {
  try {
    return typeof BroadcastChannel !== 'undefined' ? new BroadcastChannel(CHANNEL) : null
  } catch { return null }
}

export function announceSessionChange() {
  if (typeof window === 'undefined') return
  const channel = openChannel()
  if (channel) {
    try { channel.postMessage('changed'); return } catch { /* use storage signal */ }
    finally { channel.close() }
  }
  try { window.localStorage.setItem(STORAGE_SIGNAL, String(Date.now()) + Math.random()) } catch { /* focus revalidates */ }
}

export function subscribeSessionChanges(onChange: () => void, onFocus: () => void) {
  const channel = openChannel()
  if (channel) channel.onmessage = () => onChange()
  const storage = (event: StorageEvent) => { if (event.key === STORAGE_SIGNAL) onChange() }
  const visibility = () => { if (document.visibilityState === 'visible') onFocus() }
  window.addEventListener('storage', storage)
  window.addEventListener('focus', onFocus)
  window.addEventListener('pageshow', onFocus)
  document.addEventListener('visibilitychange', visibility)
  return () => {
    channel?.close()
    window.removeEventListener('storage', storage)
    window.removeEventListener('focus', onFocus)
    window.removeEventListener('pageshow', onFocus)
    document.removeEventListener('visibilitychange', visibility)
  }
}
