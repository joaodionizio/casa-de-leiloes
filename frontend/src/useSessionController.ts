import { useEffect, useRef, useState } from 'react'
import { failureMessage, fetchCurrentUser, logout, type CurrentUser } from './api/auth'
import { announceSessionChange, subscribeSessionChanges } from './sessionSync'

export type SessionState =
  | { status: 'checking' }
  | { status: 'anonymous' }
  | { status: 'authenticated'; user: CurrentUser }

// The cookie is verified by the server. A newer check or an auth action invalidates
// the previous request, including responses arriving after logout or account changes.
export function useSessionController() {
  const [session, setSession] = useState<SessionState>({ status: 'checking' })
  const [sessionNotice, setSessionNotice] = useState<string | null>(null)
  const [loggingOut, setLoggingOut] = useState(false)
  const [logoutError, setLogoutError] = useState<string | null>(null)
  const sessionRequest = useRef<AbortController | null>(null)
  const logoutInProgress = useRef(false)

  useEffect(() => {
    function refresh(reset: boolean) {
      if (logoutInProgress.current) return
      sessionRequest.current?.abort()
      const controller = new AbortController()
      sessionRequest.current = controller
      if (reset) setSession({ status: 'checking' })
      fetchCurrentUser(AbortSignal.any([controller.signal, AbortSignal.timeout(15_000)])).then((result) => {
        if (controller.signal.aborted || sessionRequest.current !== controller) return
        setSession(previous => {
          if (result.ok) {
            if (previous.status === 'authenticated' && previous.user.email === result.user.email &&
                previous.user.role === result.user.role) return previous
            return { status: 'authenticated', user: result.user }
          }
          return { status: 'anonymous' }
        })
        if (!result.ok && result.failure === 'server') setSessionNotice(failureMessage('server'))
      })
    }
    refresh(false)
    const unsubscribe = subscribeSessionChanges(() => refresh(true), () => refresh(false))
    return () => {
      sessionRequest.current?.abort()
      unsubscribe()
    }
  }, [])

  function acceptUser(user: CurrentUser) {
    sessionRequest.current?.abort()
    announceSessionChange()
    setSessionNotice(null)
    setLogoutError(null)
    setSession({ status: 'authenticated', user })
  }

  function expire() {
    sessionRequest.current?.abort()
    setSession({ status: 'anonymous' })
    setSessionNotice(null)
  }

  async function signOut(): Promise<boolean> {
    if (logoutInProgress.current) return false
    logoutInProgress.current = true
    sessionRequest.current?.abort()
    setLoggingOut(true)
    setLogoutError(null)
    const result = await logout()
    logoutInProgress.current = false
    setLoggingOut(false)
    if (result.ok) {
      announceSessionChange()
      setSession({ status: 'anonymous' })
      setSessionNotice(null)
      return true
    }
    setLogoutError(failureMessage(result.failure))
    return false
  }

  return { session, sessionNotice, loggingOut, logoutError, acceptUser, expire, signOut,
    clearNotice: () => setSessionNotice(null) }
}
