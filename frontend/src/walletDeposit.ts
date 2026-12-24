import { depositToWallet, fetchWallet, lookupDeposit } from './api/wallet.ts'
import type { KnownDepositFailure, WalletReadResult, WalletResponse } from './api/wallet.ts'
import { financialJournal, type OperationScope } from './financialJournal.ts'
import { isFinancialOwner } from './financialOwner.ts'

export type DepositOutcome =
  | { kind: 'confirmed'; wallet: WalletResponse }
  | { kind: 'refused'; failure: KnownDepositFailure }
  | { kind: 'unresolved' }
  | { kind: 'blocked' }
  | { kind: 'uncertain'; reread: WalletReadResult }

export interface PendingDeposit {
  owner: string
  amountCents: number
  outcome: Promise<DepositOutcome>
}

export async function sendDeposit(amountCents: number, key?: string): Promise<DepositOutcome> {
  const result = await depositToWallet(amountCents, key)
  if (result.ok) return { kind: 'confirmed', wallet: result.wallet }
  if (result.failure !== 'ambiguous') return { kind: 'refused', failure: result.failure }
  return { kind: 'uncertain', reread: await fetchWallet() }
}

const scopeOf = (owner: string): OperationScope => ({ kind: 'deposit', owner })
export function savedIntentOf(owner: string) {
  const state = financialJournal.read(scopeOf(owner))
  return state.status === 'pending' ? state.intent : null
}
export function depositStorageBlocked(owner: string) {
  return financialJournal.read(scopeOf(owner)).status === 'blocked'
}

const pendingByOwner = new Map<string, PendingDeposit>()
export function pendingDepositOf(owner: string): PendingDeposit | null {
  return pendingByOwner.get(owner) ?? null
}

function track(owner: string, amountCents: number, work: Promise<DepositOutcome>): PendingDeposit {
  const outcome = work.catch((): DepositOutcome => ({
    kind: 'uncertain', reread: { ok: false, failure: 'server' },
  })).finally(() => {
    if (pendingByOwner.get(owner) === entry) pendingByOwner.delete(owner)
  })
  const entry = { owner, amountCents, outcome }
  pendingByOwner.set(owner, entry)
  return entry
}

export function startDeposit(
  owner: string, amountCents: number,
  send: (amountCents: number, key: string) => Promise<DepositOutcome> = sendDeposit,
): PendingDeposit | null {
  const scope = scopeOf(owner)
  if (pendingByOwner.has(owner) || financialJournal.read(scope).status !== 'empty') return null
  const work = async (): Promise<DepositOutcome> => {
    const intent = { key: crypto.randomUUID(), amountCents }
    if (!await financialJournal.reserve(scope, intent)) return { kind: 'blocked' }
    if (!await isFinancialOwner(owner)) {
      await financialJournal.complete(scope, intent.key)
      return { kind: 'refused', failure: 'unauthorized' }
    }
    const result = await send(amountCents, intent.key)
    if (result.kind === 'confirmed' || result.kind === 'refused') {
      await financialJournal.complete(scope, intent.key)
    }
    return result
  }
  return track(owner, amountCents, work())
}

export function reconcileDeposit(owner: string, resend = false): PendingDeposit | null {
  const intent = savedIntentOf(owner)
  if (!intent || pendingByOwner.has(owner)) return null
  const scope = scopeOf(owner)
  const work = async (): Promise<DepositOutcome> => {
    if (!await isFinancialOwner(owner)) return { kind: 'unresolved' }
    const result = await lookupDeposit(intent.key)
    if (result.kind === 'confirmed' && result.amountCents === intent.amountCents) {
      await financialJournal.complete(scope, intent.key)
      return { kind: 'confirmed', wallet: result.wallet }
    }
    // An unavailable or malformed lookup never authorizes a resend.
    if (result.kind === 'missing' && resend && await isFinancialOwner(owner)) {
      const retry = await sendDeposit(intent.amountCents, intent.key)
      if (retry.kind === 'confirmed') await financialJournal.complete(scope, intent.key)
      return retry.kind === 'confirmed' ? retry : { kind: 'unresolved' }
    }
    return { kind: 'unresolved' }
  }
  return track(owner, intent.amountCents, work())
}
