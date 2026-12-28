import assert from 'node:assert/strict'
import { test } from 'node:test'
import { createFinancialJournal, journalKey, type OperationScope } from './financialJournal.ts'

const scope: OperationScope = { kind: 'deposit', owner: 'a@example.com' }
const first = { key: '00000000-0000-4000-8000-000000000001', amountCents: 100 }
const second = { key: '00000000-0000-4000-8000-000000000002', amountCents: 200 }

function environment() {
  const data = new Map<string, string>()
  const legacy = new Map<string, string>()
  const port = (map: Map<string, string>) => ({
    getItem: (key: string) => map.get(key) ?? null,
    setItem: (key: string, value: string) => { map.set(key, value) },
    removeItem: (key: string) => { map.delete(key) },
  })
  const storage = port(data)
  const queues = new Map<string, Promise<unknown>>()
  const env = {
    storage: () => storage,
    legacy: () => port(legacy),
    canLock: () => true,
    lock: async <T>(key: string, action: () => T): Promise<T> => {
      const next = (queues.get(key) ?? Promise.resolve()).then(action)
      queues.set(key, next)
      return next
    },
    changed: () => {},
  }
  return { env, data, legacy, storage }
}

test('duas abas reservam uma única identidade e uma nova instância recupera a tentativa', async () => {
  const { env } = environment()
  const tabA = createFinancialJournal(env)
  const tabB = createFinancialJournal(env)
  assert.deepEqual(await Promise.all([tabA.reserve(scope, first), tabB.reserve(scope, second)]), [true, false])
  const reopened = createFinancialJournal(env)
  assert.deepEqual(reopened.read(scope), { status: 'pending', intent: first })
  assert.deepEqual(reopened.read({ kind: 'deposit', owner: 'b@example.com' }), { status: 'empty' })
  assert.deepEqual(reopened.read({ kind: 'bid', owner: scope.owner, lotId: 'lot' }), { status: 'empty' })
  await reopened.complete(scope, second.key)
  assert.equal(tabA.read(scope).status, 'pending')
  await reopened.complete(scope, first.key)
  assert.equal(tabB.read(scope).status, 'empty')
})

test('dados corrompidos e armazenamento indisponível bloqueiam novas operações', async () => {
  const { env, data, storage } = environment()
  data.set(journalKey(scope), '{broken')
  const journal = createFinancialJournal(env)
  assert.equal(journal.read(scope).status, 'blocked')
  assert.equal(await journal.reserve(scope, first), false)
  assert.equal(data.get(journalKey(scope)), '{broken')
  data.clear()
  storage.setItem = () => { throw new Error('quota') }
  assert.equal(await journal.reserve(scope, first), false)
  assert.equal(journal.read(scope).status, 'blocked')
  assert.equal(data.size, 0)
})

test('sem exclusão entre abas não há nova reserva; a tentativa legada continua recuperável', async () => {
  const { env, legacy } = environment()
  env.canLock = () => false
  const journal = createFinancialJournal(env)
  assert.equal(journal.read(scope).status, 'blocked')
  assert.equal(await journal.reserve(scope, first), false)
  legacy.set('atrio.deposit.v1:a@example.com', JSON.stringify(first))
  assert.deepEqual(journal.read(scope), { status: 'pending', intent: first })
  await journal.complete(scope, first.key)
  assert.equal(journal.read(scope).status, 'pending')
})
