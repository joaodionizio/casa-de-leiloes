// Lance em andamento (Story 3.5, espelho de `walletDeposit.ts`). Vive fora da página
// porque ela remonta ao navegar: sem isto, voltar à sala com o `POST` pendente traria o
// botão ativo e permitiria um segundo lance. Há no máximo um lance por conta e lote; a
// conta é identificada pelo e-mail da sessão (chave interna, nunca enviada). Nunca há
// retry: o `POST` não é idempotente. Sem DOM, para o `node --test`.

import { lookupBid, placeBid } from './api/bids.ts'
import type { BidResult } from './api/bids.ts'

export interface PendingBid {
  owner: string
  lotId: string
  amountCents: number
  amountText: string
  outcome: Promise<BidResult>
}

const pending = new Map<string, PendingBid>()
interface BidIntent { key: string; amountCents: number; amountText: string }
const intents = new Map<string, BidIntent>()

function keyOf(owner: string, lotId: string): string {
  return `${owner}\n${lotId}`
}

function storageKey(owner: string, lotId: string): string {
  return `atrio.bid.v1:${keyOf(owner, lotId)}`
}

export function savedBidIntent(owner: string, lotId: string): BidIntent | null {
  const id = keyOf(owner, lotId)
  const cached = intents.get(id)
  if (cached) return cached
  try {
    const raw = globalThis.sessionStorage?.getItem(storageKey(owner, lotId))
    if (!raw) return null
    const value = JSON.parse(raw) as Partial<BidIntent>
    if (typeof value.key !== 'string' || !/^[0-9a-f-]{36}$/.test(value.key) ||
      !Number.isSafeInteger(value.amountCents) || Number(value.amountCents) < 1 ||
      typeof value.amountText !== 'string') return null
    intents.set(id, value as BidIntent)
    return value as BidIntent
  } catch { return null }
}

function saveIntent(owner: string, lotId: string, intent: BidIntent) {
  intents.set(keyOf(owner, lotId), intent)
  try { globalThis.sessionStorage?.setItem(storageKey(owner, lotId), JSON.stringify(intent)) } catch { /* unavailable */ }
}

function clearIntent(owner: string, lotId: string) {
  intents.delete(keyOf(owner, lotId))
  try { globalThis.sessionStorage?.removeItem(storageKey(owner, lotId)) } catch { /* unavailable */ }
}

function trackBid(owner: string, lotId: string, intent: BidIntent, work: Promise<BidResult>, recovering = false): PendingBid {
  const id = keyOf(owner, lotId)
  const outcome = work.catch((): BidResult => ({ ok: false, failure: 'ambiguous' }))
    .then(result => {
      if (result.ok || (!recovering && result.failure !== 'ambiguous')) clearIntent(owner, lotId)
      if (recovering && !result.ok && ['below_minimum', 'already_winning', 'lot_ended', 'lot_cancelled', 'insufficient_balance'].includes(result.failure)) clearIntent(owner, lotId)
      return result
    }).finally(() => {
      if (pending.get(id) === entry) pending.delete(id)
    })
  const entry = { owner, lotId, amountCents: intent.amountCents, amountText: intent.amountText, outcome }
  pending.set(id, entry)
  return entry
}

// A missing lookup may still be in flight. Only an explicit resend uses the same key.
export function recoverBid(owner: string, lotId: string, resend = false): PendingBid | null {
  const intent = savedBidIntent(owner, lotId)
  if (!intent || pending.has(keyOf(owner, lotId))) return null
  const work = async (): Promise<BidResult> => {
    const found = await lookupBid(lotId, intent.key)
    if (found?.ok && found.placed.bid.amount_cents === intent.amountCents) return found
    if (resend) return placeBid(lotId, intent.amountCents, intent.key)
    return { ok: false, failure: 'ambiguous' }
  }
  return trackBid(owner, lotId, intent, work(), true)
}

export function pendingBidOf(owner: string, lotId: string): PendingBid | null {
  return pending.get(keyOf(owner, lotId)) ?? null
}

// Inicia o lance, ou devolve `null` se esta conta já tem um pendente neste lote: a
// barreira é síncrona (antes de qualquer `await`) e vale entre montagens. A entrada sai
// do registro quando o resultado fica pronto.
export function startBid(
  owner: string,
  lotId: string,
  amountCents: number,
  amountText: string,
  send: (lotId: string, amountCents: number, key?: string) => Promise<BidResult> = placeBid,
): PendingBid | null {
  const key = keyOf(owner, lotId)
  if (pending.has(key) || savedBidIntent(owner, lotId)) return null
  const intent = { key: crypto.randomUUID(), amountCents, amountText }
  saveIntent(owner, lotId, intent)
  let work: Promise<BidResult>
  try { work = send(lotId, amountCents, intent.key) }
  catch { work = Promise.resolve({ ok: false, failure: 'ambiguous' }) }
  return trackBid(owner, lotId, intent, work)
}

// Lance a acompanhar numa montagem: a entrada capturada na primeira renderização, se
// ainda for desta conta e deste lote, mesmo que o registro já a tenha liberado (o
// `POST` pode terminar entre a renderização e o efeito). Senão, consulta o registro.
export function bidToFollow(
  captured: PendingBid | null,
  owner: string,
  lotId: string,
): PendingBid | null {
  if (captured !== null && captured.owner === owner && captured.lotId === lotId) return captured
  return pendingBidOf(owner, lotId)
}
