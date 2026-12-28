/// <reference lib="dom" />
// The journal contains recovery identifiers and amounts only. The server remains
// authoritative. A browser lock serializes reservation and removal across tabs.
export type OperationScope =
  | { kind: 'deposit'; owner: string }
  | { kind: 'bid'; owner: string; lotId: string }

export interface FinancialIntent {
  key: string
  amountCents: number
  amountText?: string
}

export type JournalRead =
  | { status: 'empty' }
  | { status: 'pending'; intent: FinancialIntent }
  | { status: 'blocked' }

interface StoragePort {
  getItem(key: string): string | null
  setItem(key: string, value: string): void
  removeItem(key: string): void
}

interface JournalEnvironment {
  storage: () => StoragePort
  legacy: () => StoragePort | null
  lock: <T>(key: string, action: () => T) => Promise<T>
  canLock: () => boolean
  changed: () => void
}

const UUID_V4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/

function decode(raw: string, scope: OperationScope): FinancialIntent | null {
  try {
    const value: unknown = JSON.parse(raw)
    if (typeof value !== 'object' || value === null || Array.isArray(value)) return null
    const data = value as Record<string, unknown>
    if (typeof data.key !== 'string' || !UUID_V4.test(data.key) ||
        typeof data.amountCents !== 'number' || !Number.isSafeInteger(data.amountCents) ||
        data.amountCents < 1 || (scope.kind === 'bid' && typeof data.amountText !== 'string')) return null
    return scope.kind === 'bid'
      ? { key: data.key, amountCents: data.amountCents, amountText: String(data.amountText) }
      : { key: data.key, amountCents: data.amountCents }
  } catch { return null }
}

export function journalKey(scope: OperationScope): string {
  return 'atrio.financial.v2:' + encodeURIComponent(JSON.stringify(
    scope.kind === 'deposit' ? ['deposit', scope.owner] : ['bid', scope.owner, scope.lotId],
  ))
}

function legacyKey(scope: OperationScope): string {
  return scope.kind === 'deposit' ? `atrio.deposit.v1:${scope.owner}`
    : `atrio.bid.v1:${scope.owner}\n${scope.lotId}`
}

export function createFinancialJournal(env: JournalEnvironment) {
  const failures = new Set<string>()
  function read(scope: OperationScope): JournalRead {
    try {
      const raw = env.storage().getItem(journalKey(scope)) ??
        env.legacy()?.getItem(legacyKey(scope)) ?? null
      if (raw !== null) {
        const intent = decode(raw, scope)
        return intent ? { status: 'pending', intent } : { status: 'blocked' }
      }
      return env.canLock() && !failures.has(journalKey(scope)) ? { status: 'empty' } : { status: 'blocked' }
    } catch { return { status: 'blocked' } }
  }

  async function reserve(scope: OperationScope, intent: FinancialIntent): Promise<boolean> {
    if (!env.canLock()) return false
    try {
      return await env.lock(journalKey(scope), () => {
        if (read(scope).status !== 'empty') return false
        const raw = JSON.stringify(intent)
        if (!decode(raw, scope)) return false
        const storage = env.storage()
        storage.setItem(journalKey(scope), raw)
        // A successful write must be readable before any financial request.
        if (storage.getItem(journalKey(scope)) !== raw) {
          failures.add(journalKey(scope))
          env.changed()
          return false
        }
        env.changed()
        return true
      })
    } catch {
      failures.add(journalKey(scope))
      env.changed()
      return false
    }
  }

  async function complete(scope: OperationScope, key: string): Promise<void> {
    if (!env.canLock()) return
    try {
      await env.lock(journalKey(scope), () => {
        const current = read(scope)
        if (current.status !== 'pending' || current.intent.key !== key) return
        env.storage().removeItem(journalKey(scope))
        env.legacy()?.removeItem(legacyKey(scope))
        env.changed()
      })
    } catch { env.changed() } // Retain the intent if removal cannot be confirmed.
  }

  return { read, reserve, complete }
}

const memory = new Map<string, string>()
const memoryStorage: StoragePort = {
  getItem: key => memory.get(key) ?? null,
  setItem: (key, value) => { memory.set(key, value) },
  removeItem: key => { memory.delete(key) },
}
const queues = new Map<string, Promise<unknown>>()
const listeners = new Set<() => void>()
let version = 0
function changed() {
  version++
  for (const listener of listeners) listener()
}
export function subscribeFinancialJournal(listener: () => void) {
  listeners.add(listener)
  const onStorage = (event: StorageEvent) => {
    if (event.key === null || event.key.startsWith('atrio.financial.v2:')) changed()
  }
  if (typeof window !== 'undefined') window.addEventListener('storage', onStorage)
  return () => {
    listeners.delete(listener)
    if (typeof window !== 'undefined') window.removeEventListener('storage', onStorage)
  }
}
export const financialJournalVersion = () => version

export const financialJournal = createFinancialJournal({
  storage: () => typeof window === 'undefined' ? memoryStorage : window.localStorage,
  legacy: () => typeof window === 'undefined' ? null : window.sessionStorage,
  canLock: () => typeof window === 'undefined' || Boolean(navigator.locks),
  lock: async <T>(key: string, action: () => T): Promise<T> => {
    if (typeof window !== 'undefined') return navigator.locks.request(key, action)
    // The Node test runner has no browser storage or tabs.
    const previous = queues.get(key) ?? Promise.resolve()
    const next = previous.catch(() => {}).then(action)
    queues.set(key, next)
    try { return await next } finally { if (queues.get(key) === next) queues.delete(key) }
  },
  changed,
})
