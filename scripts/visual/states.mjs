// Supplementary state captures using local API and WebSocket fixtures.
import { chromium } from '../../frontend/node_modules/@playwright/test/index.mjs'
import { mockApi, makeLot } from '../../frontend/e2e/support/mockApi.ts'
import { spawn } from 'node:child_process'
import fs from 'node:fs/promises'
import path from 'node:path'

const root = path.resolve(import.meta.dirname, '../..')
const out = process.env.ATRIO_VISUAL_OUTPUT
if (!out) throw Error('Set ATRIO_VISUAL_OUTPUT')
const base = 'http://127.0.0.1:4200'
const server = spawn(process.execPath, ['node_modules/vite/bin/vite.js', 'preview', '--host', '127.0.0.1', '--port', '4200', '--strictPort'], {
  cwd: path.join(root, 'frontend'), stdio: 'ignore',
})
let browser
try {
  let ready = false
  for (let i = 0; i < 100; i++) {
    if (server.exitCode !== null) throw Error('Preview server stopped')
    try { if ((await fetch(base)).ok) { ready = true; break } } catch {}
    await new Promise(resolve => setTimeout(resolve, 200))
  }
  if (!ready) throw Error('Preview did not start')
  browser = await chromium.launch()
  for (const [device, width, height] of [['desktop', 1440, 900], ['mobile', 390, 844]]) {
    for (const theme of ['light', 'dark']) {
      const dir = path.join(out, 'estados', device + '-' + theme)
      await fs.mkdir(dir, { recursive: true })
      for (const state of ['carregando', 'erro', 'reconectando', 'deposito-confirmado']) {
        const context = await browser.newContext({ viewport: { width, height }, reducedMotion: 'reduce', locale: 'pt-BR' })
        await context.addInitScript(t => localStorage.setItem('atrio-theme', t), theme)
        const page = await context.newPage()
        const lot = makeLot(1, 'live', { title: 'Quarto em Arles', artist_display: 'Vincent van Gogh' })
        await mockApi(page, { lots: [lot], session: state === 'reconectando' || state === 'deposito-confirmado' ? 'BIDDER' : null })
        await page.route('**/api/catalog/images/**', route => route.fulfill({
          path: path.join(root, 'ux-designs/casa-de-leiloes/art/van-gogh-quarto.jpg'), contentType: 'image/jpeg',
        }))
        if (state === 'carregando') await page.route('**/api/lots', async () => {})
        if (state === 'erro') await page.route('**/api/lots', route => route.fulfill({ status: 503, json: { code: 'internal_error' } }))
        if (state === 'reconectando') await page.routeWebSocket('**/ws/lots/*', socket => socket.close({ code: 1012 }))
        const url = state === 'reconectando' ? '/lots/' + lot.id : state === 'deposito-confirmado' ? '/bidder/wallet' : '/'
        await page.goto(base + url, { waitUntil: 'domcontentloaded' })
        if (state === 'carregando') await page.getByText('Carregando a vitrine…').waitFor()
        if (state === 'erro') await page.getByRole('button', { name: 'Tentar novamente' }).waitFor()
        if (state === 'reconectando') await page.getByText(/Reconectando à sala|Sem atualizações ao vivo/).first().waitFor()
        if (state === 'deposito-confirmado') {
          await page.getByLabel('Valor do depósito').fill('100,00')
          await page.getByRole('button', { name: 'Depositar' }).click()
          await page.getByText(/Depósito de/).first().waitFor()
        }
        await page.evaluate(async () => { await document.fonts.ready; window.scrollTo(0, 0) })
        await page.screenshot({ path: path.join(dir, state + '.png'), fullPage: true, animations: 'disabled' })
        await context.close()
      }
      console.log(device, theme, 'estados OK')
    }
  }
} finally {
  await browser?.close()
  server.kill()
}
