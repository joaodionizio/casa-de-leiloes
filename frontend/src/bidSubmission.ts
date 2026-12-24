import { lookupBid, placeBid, type BidResult } from './api/bids.ts'
import { financialJournal, type FinancialIntent, type OperationScope } from './financialJournal.ts'
import { isFinancialOwner } from './financialOwner.ts'

export interface PendingBid {
  owner: string
  lotId: string
  amountCents: number
  amountText: string
  outcome: Promise<BidResult>
}

const pending = new Map<string, PendingBid>()
const scopeOf = (owner: string, lotId: string): OperationScope => ({ kind: 'bid', owner, lotId })
const keyOf = (owner: string, lotId: string) => JSON.stringify([owner, lotId])

export function savedBidIntent(owner: string, lotId: string): FinancialIntent | null {
  const state = financialJournal.read(scopeOf(owner, lotId))
  return state.status === 'pending' ? state.intent : null
}

export function bidStorageBlocked(owner: string, lotId: string) {
  return financialJournal.read(scopeOf(owner, lotId)).status === 'blocked'
}

function trackBid(owner: string, lotId: string, intent: FinancialIntent, work: Promise<BidResult>): PendingBid {
  const id = keyOf(owner, lotId)
  const outcome = work.catch((): BidResult => ({ ok: false, failure: 'ambiguous' })).finally(() => {
    if (pending.get(id) === entry) pending.delete(id)
  })
  const entry = { owner, lotId, amountCents: intent.amountCents, amountText: intent.amountText ?? '', outcome }
  pending.set(id, entry)
  return entry
}

export function recoverBid(owner: string, lotId: string, resend = false): PendingBid | null {
  const intent = savedBidIntent(owner, lotId)
  const scope = scopeOf(owner, lotId)
  if (!intent || pending.has(keyOf(owner, lotId))) return null
  const work = async (): Promise<BidResult> => {
    if (!await isFinancialOwner(owner)) return { ok: false, failure: 'ambiguous' }
    const found = await lookupBid(lotId, intent.key)
    if (found.kind === 'confirmed' && found.placed.bid.amount_cents === intent.amountCents) {
      await financialJournal.complete(scope, intent.key)
      return { ok: true, placed: found.placed }
    }
    if (found.kind === 'missing' && resend && await isFinancialOwner(owner)) {
      const result = await placeBid(lotId, intent.amountCents, intent.key)
      if (result.ok) await financialJournal.complete(scope, intent.key)
      // A refusal does not prove that an earlier, uncertain request did not commit.
      return result.ok ? result : { ok: false, failure: 'ambiguous' }
    }
    return { ok: false, failure: 'ambiguous' }
  }
  return trackBid(owner, lotId, intent, work())
}

export function pendingBidOf(owner: string, lotId: string): PendingBid | null {
  return pending.get(keyOf(owner, lotId)) ?? null
}

export function startBid(
  owner: string, lotId: string, amountCents: number, amountText: string,
  send: (lotId: string, amountCents: number, key?: string) => Promise<BidResult> = placeBid,
): PendingBid | null {
  const id = keyOf(owner, lotId)
  const scope = scopeOf(owner, lotId)
  if (pending.has(id) || financialJournal.read(scope).status !== 'empty') return null
  const intent = { key: crypto.randomUUID(), amountCents, amountText }
  const work = async (): Promise<BidResult> => {
    if (!await financialJournal.reserve(scope, intent)) return { ok: false, failure: 'storage' }
    if (!await isFinancialOwner(owner)) {
      await financialJournal.complete(scope, intent.key)
      return { ok: false, failure: 'unauthorized' }
    }
    const result = await send(lotId, amountCents, intent.key)
    if (result.ok || result.failure !== 'ambiguous') await financialJournal.complete(scope, intent.key)
    return result
  }
  return trackBid(owner, lotId, intent, work())
}

export function bidToFollow(
  captured: PendingBid | null, owner: string, lotId: string,
): PendingBid | null {
  if (captured !== null && captured.owner === owner && captured.lotId === lotId) return captured
  return pendingBidOf(owner, lotId)
}
