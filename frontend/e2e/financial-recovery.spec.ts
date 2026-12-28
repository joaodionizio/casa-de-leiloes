import { expect, test } from '@playwright/test'
import { lotId, makeLots, mockApi } from './support/mockApi'

const options = { lots: makeLots({ live: 2, scheduled: 0, ended: 0 }), session: 'BIDDER' } as const
const wallet = { total_balance_cents: 1000, committed_balance_cents: 0, available_balance_cents: 1000 }

test('depósito incerto sobrevive ao fechamento da aba e reenvia a mesma chave', async ({ page, context }) => {
  await mockApi(page, options)
  let original = ''
  await page.route('**/api/wallet/deposit', async route => {
    original = route.request().headers()['idempotency-key']
    await route.fulfill({ status: 503, json: {} })
  })
  await page.goto('/bidder/wallet')
  await page.getByLabel('Valor do depósito').fill('10,00')
  await page.getByRole('button', { name: 'Depositar' }).click()
  await expect(page.getByRole('button', { name: 'Verificar depósito' })).toBeVisible()
  expect(original).toBeTruthy()
  await page.close()

  const reopened = await context.newPage()
  await mockApi(reopened, options)
  await reopened.route('**/api/wallet/deposits/*', route => route.fulfill({ status: 404, json: {} }))
  let repeated = ''
  await reopened.route('**/api/wallet/deposit', route => {
    repeated = route.request().headers()['idempotency-key']
    return route.fulfill({ status: 200, json: wallet })
  })
  await reopened.goto('/bidder/wallet')
  await expect(reopened.getByRole('button', { name: 'Depositar' })).toBeDisabled()
  await reopened.getByRole('button', { name: 'Reenviar com a mesma chave' }).click()
  await expect(reopened.getByText('Depósito de R$ 10,00 confirmado.')).toBeVisible()
  expect(repeated).toBe(original)
})

test('duas abas compartilham a tentativa pendente e não iniciam outro depósito', async ({ page, context }) => {
  await mockApi(page, options)
  let release!: () => void
  const gate = new Promise<void>(resolve => { release = resolve })
  let posted = 0
  await page.route('**/api/wallet/deposit', async route => {
    posted++
    await gate
    await route.fulfill({ status: 503, json: {} })
  })
  await page.goto('/bidder/wallet')
  await page.getByLabel('Valor do depósito').fill('10,00')
  await page.getByRole('button', { name: 'Depositar' }).click()
  await expect.poll(() => posted).toBe(1)
  const other = await context.newPage()
  await mockApi(other, options)
  const api = other
  await api.goto('/bidder/wallet')
  await expect(api.getByRole('button', { name: 'Depositar' })).toBeDisabled()
  await expect(api.getByRole('button', { name: 'Verificar depósito' })).toBeVisible()
  release()
  await expect(page.getByRole('button', { name: 'Verificar depósito' })).toBeVisible()
  expect(posted).toBe(1)
})

test('falha ao gravar o registro impede o POST', async ({ page }) => {
  const api = await mockApi(page, options)
  await page.addInitScript(() => {
    const set = Storage.prototype.setItem
    Storage.prototype.setItem = function (key, value) {
      if (key.startsWith('atrio.financial.v2:')) throw new DOMException('Storage unavailable', 'QuotaExceededError')
      return set.call(this, key, value)
    }
  })
  await page.goto('/bidder/wallet')
  await page.getByLabel('Valor do depósito').fill('10,00')
  await page.getByRole('button', { name: 'Depositar' }).click()
  await expect(page.getByText(/O armazenamento de recuperação está indisponível/)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Depositar' })).toBeDisabled()
  expect(api.count('POST /api/wallet/deposit')).toBe(0)
})

test('lance incerto mantém a identidade após reload e consulta antes de reenviar', async ({ page }) => {
  await mockApi(page, options)
  let key = ''
  const calls: string[] = []
  await page.route('**/api/lots/*/bids', async route => {
    if (route.request().method() !== 'POST') return route.fallback()
    calls.push('post')
    key = route.request().headers()['idempotency-key']
    return route.fulfill({ status: 503, json: {} })
  })
  await page.route('**/api/lots/*/bids/operations/*', route => {
    calls.push('lookup')
    return route.fulfill({ status: 404, json: {} })
  })
  await page.goto(`/lots/${lotId(1)}`)
  await page.getByLabel('Valor do lance').fill('110,00')
  await page.getByRole('button', { name: 'Dar lance' }).click()
  await expect(page.getByRole('button', { name: 'Consultar lance' })).toBeVisible()
  expect(key).toBeTruthy()
  await page.reload()
  await page.getByRole('button', { name: 'Consultar lance' }).click()
  await expect.poll(() => calls).toEqual(['post', 'lookup'])
  await expect(page.getByRole('button', { name: 'Reenviar a mesma tentativa' })).toBeVisible()
  const original = key
  await page.getByRole('button', { name: 'Reenviar a mesma tentativa' }).click()
  await expect.poll(() => calls).toEqual(['post', 'lookup', 'lookup', 'post'])
  expect(key).toBe(original)
})

test('uma resposta perdida após commit é confirmada por consulta sem novo POST', async ({ page }) => {
  await mockApi(page, options)
  let key = ''
  let posts = 0
  await page.route('**/api/wallet/deposit', route => {
    posts++
    key = route.request().headers()['idempotency-key']
    return route.fulfill({ status: 503, json: {} })
  })
  await page.route('**/api/wallet/deposits/*', route => {
    expect(route.request().url()).toContain(key)
    return route.fulfill({ status: 200, json: { amount_cents: 1000, wallet } })
  })
  await page.goto('/bidder/wallet')
  await page.getByLabel('Valor do depósito').fill('10,00')
  await page.getByRole('button', { name: 'Depositar' }).click()
  await page.getByRole('button', { name: 'Verificar depósito' }).click()
  await expect(page.getByText('Depósito de R$ 10,00 confirmado.')).toBeVisible()
  expect(posts).toBe(1)
})

test('troca de conta oculta a recuperação da conta anterior', async ({ page }) => {
  await mockApi(page, options)
  let email = 'bidder1@example.com'
  await page.route('**/api/me', route => route.fulfill({ status: 200, json: { email, role: 'BIDDER' } }))
  await page.route('**/api/wallet/deposit', route => route.fulfill({ status: 503, json: {} }))
  await page.goto('/bidder/wallet')
  await page.getByLabel('Valor do depósito').fill('10,00')
  await page.getByRole('button', { name: 'Depositar' }).click()
  await expect(page.getByRole('button', { name: 'Verificar depósito' })).toBeVisible()
  email = 'bidder2@example.com'
  await page.evaluate(() => {
    const channel = new BroadcastChannel('atrio.session')
    channel.postMessage('changed')
    channel.close()
  })
  await expect(page.getByText('bidder2@example.com')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Verificar depósito' })).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Depositar' })).toBeEnabled()
  email = 'bidder1@example.com'
  await page.evaluate(() => {
    const channel = new BroadcastChannel('atrio.session')
    channel.postMessage('changed')
    channel.close()
  })
  await expect(page.getByRole('button', { name: 'Verificar depósito' })).toBeVisible()
})
