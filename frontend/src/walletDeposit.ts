// Depósito em andamento da carteira (Story 3.1, P8; F-08 do code review). Vive fora da
// `WalletPage` porque a página remonta a cada navegação (`key={where.id}`): sem isto,
// voltar à carteira com o `POST` pendente traria o botão ativo de novo e permitiria um
// segundo depósito. Há no máximo um depósito por conta, identificada pelo e-mail da
// sessão: o depósito da conta A nunca bloqueia nem alimenta a tela da conta B, mesmo
// depois de sair e entrar com outra conta. Sem DOM, para o `node --test`.

import { depositToWallet, fetchWallet, lookupDeposit } from './api/wallet.ts'
import type {
  KnownDepositFailure,
  WalletReadResult,
  WalletResponse,
} from './api/wallet.ts'

export type DepositOutcome =
  | { kind: 'confirmed'; wallet: WalletResponse } // saldo da resposta do POST
  | { kind: 'refused'; failure: KnownDepositFailure } // o servidor recusou: nada gravado
  | { kind: 'unresolved' }
  | { kind: 'uncertain'; reread: WalletReadResult } // erro ambíguo + a única releitura

export interface PendingDeposit {
  owner: string
  amountCents: number
  outcome: Promise<DepositOutcome>
}

// O envio e, só em erro ambíguo, uma única releitura. Nunca um segundo POST.
export async function sendDeposit(amountCents: number, key?: string): Promise<DepositOutcome> {
  const result = await depositToWallet(amountCents, key)
  if (result.ok) return { kind: 'confirmed', wallet: result.wallet }
  if (result.failure !== 'ambiguous') return { kind: 'refused', failure: result.failure }
  return { kind: 'uncertain', reread: await fetchWallet() }
}

export interface DepositIntent {
  key: string
  amountCents: number
}

const intents = new Map<string, DepositIntent>()
const storageKey = (owner: string) => `atrio.deposit.v1:${owner}`

export function savedIntentOf(owner: string): DepositIntent | null {
  const cached = intents.get(owner)
  if (cached) return cached
  try {
    const raw = globalThis.sessionStorage?.getItem(storageKey(owner))
    if (!raw) return null
    const value = JSON.parse(raw) as Partial<DepositIntent>
    if (typeof value.key !== 'string' || !/^[0-9a-f-]{36}$/.test(value.key) ||
      !Number.isSafeInteger(value.amountCents) || Number(value.amountCents) < 1) return null
    const intent = value as DepositIntent
    intents.set(owner, intent)
    return intent
  } catch { return null }
}

function saveIntent(owner: string, intent: DepositIntent) {
  intents.set(owner, intent)
  try { globalThis.sessionStorage?.setItem(storageKey(owner), JSON.stringify(intent)) } catch { /* storage may be disabled */ }
}

function clearIntent(owner: string) {
  intents.delete(owner)
  try { globalThis.sessionStorage?.removeItem(storageKey(owner)) } catch { /* storage may be disabled */ }
}

const pendingByOwner = new Map<string, PendingDeposit>()

export function pendingDepositOf(owner: string): PendingDeposit | null {
  return pendingByOwner.get(owner) ?? null
}

function track(owner: string, amountCents: number, work: Promise<DepositOutcome>): PendingDeposit {
  const outcome = work.catch((): DepositOutcome => ({
    kind: 'uncertain', reread: { ok: false, failure: 'server' },
  })).then(result => {
    if (result.kind === 'confirmed' || result.kind === 'refused') clearIntent(owner)
    return result
  }).finally(() => {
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
  if (pendingByOwner.has(owner) || savedIntentOf(owner)) return null
  const intent = { key: crypto.randomUUID(), amountCents }
  saveIntent(owner, intent)
  let work: Promise<DepositOutcome>
  try {
    work = send(amountCents, intent.key)
  } catch {
    work = Promise.reject(new Error('deposit request failed'))
  }
  return track(owner, amountCents, work)
}

export function reconcileDeposit(owner: string, resend = false): PendingDeposit | null {
  const intent = savedIntentOf(owner)
  if (!intent || pendingByOwner.has(owner)) return null
  const work = async (): Promise<DepositOutcome> => {
    const result = await lookupDeposit(intent.key)
    if (result.kind === 'confirmed' && result.amountCents === intent.amountCents) {
      return { kind: 'confirmed', wallet: result.wallet }
    }
    // A missing row may still be in flight. An explicit resend uses the same key.
    if (result.kind === 'missing' && resend) {
      const retry = await sendDeposit(intent.amountCents, intent.key)
      return retry.kind === 'confirmed' ? retry : { kind: 'unresolved' }
    }
    return { kind: 'unresolved' }
  }
  return track(owner, intent.amountCents, work())
}
