// Capture representative screens against the isolated PostgreSQL test stack.
// The server resets only the database accepted by tests.db_guard.
import { chromium } from '../../frontend/node_modules/@playwright/test/index.mjs'
import { spawn } from 'node:child_process'
import fs from 'node:fs/promises'
import path from 'node:path'

const root = path.resolve(import.meta.dirname, '../..')
const out = process.env.ATRIO_VISUAL_OUTPUT
if (!out) throw Error('Set ATRIO_VISUAL_OUTPUT')
const base = 'http://127.0.0.1:8765'
let occupied = false
try { await fetch(base + '/health'); occupied = true } catch {}
if (occupied) throw Error('Port 8765 is already in use')
const server = spawn('uv', ['run', '--frozen', 'python', '-m', 'tests.real_stack_server'], {
  cwd: path.join(root, 'backend'),
  env: {
    ...process.env,
    DATABASE_URL: 'postgresql://casa:casa_local_dev@127.0.0.1:5432/casa_de_leiloes_dev',
    TEST_DATABASE_URL: 'postgresql://casa:casa_local_dev@127.0.0.1:5432/casa_de_leiloes_test',
  },
  stdio: ['ignore', 'pipe', 'pipe'],
})
let log = ''
server.stdout.on('data', data => { log += data })
server.stderr.on('data', data => { log += data })
let browser
try {
  let ready = false
  for (let i = 0; i < 120; i++) {
    if (server.exitCode !== null) throw Error(log.slice(-1500))
    try { if ((await fetch(base + '/health')).ok) { ready = true; break } } catch {}
    await new Promise(resolve => setTimeout(resolve, 500))
  }
  if (!ready) throw Error('Local stack did not start')
  const lots = await (await fetch(base + '/api/lots')).json()
  const lot = lots.live[0] ?? lots.scheduled[0]
  if (!lot) throw Error('No seeded lot')
  browser = await chromium.launch()
  for (const [device, width, height] of [['desktop', 1440, 900], ['mobile', 390, 844]]) {
    for (const theme of ['light', 'dark']) {
      const context = await browser.newContext({ viewport: { width, height }, locale: 'pt-BR', reducedMotion: 'reduce' })
      await context.addInitScript(t => localStorage.setItem('atrio-theme', t), theme)
      // The seeded artwork is served from the versioned local reproduction.
      await context.route('**/api/catalog/images/**', route => route.fulfill({
        path: path.join(root, 'ux-designs/casa-de-leiloes/art/seurat-grande-jatte.jpg'),
        contentType: 'image/jpeg',
      }))
      const page = await context.newPage()
      const dir = path.join(out, 'real-stack', device + '-' + theme)
      await fs.mkdir(dir, { recursive: true })
      async function capture(name) {
        await page.locator('html[data-theme="' + theme + '"]').waitFor()
        await page.evaluate(async () => {
          await document.fonts.ready
          await Promise.all([...document.images].map(i => i.decode().catch(() => {})))
          window.scrollTo(0, 0)
          if (document.activeElement instanceof HTMLElement) document.activeElement.blur()
        })
        await page.screenshot({ path: path.join(dir, name + '.png'), fullPage: true, animations: 'disabled' })
      }
      await page.goto(base)
      await page.locator('.featured').waitFor()
      await capture('vitrine')
      await page.goto(base + '/login')
      await page.getByRole('heading', { name: 'Entrar', exact: true }).waitFor()
      await capture('login')
      await page.getByLabel('E-mail', { exact: true }).fill('bidder1@example.com')
      await page.getByLabel('Senha', { exact: true }).fill('Demo123!')
      await page.getByRole('button', { name: 'Entrar', exact: true }).click()
      await page.locator('.site-header .account').waitFor()
      await page.goto(base + '/lots/' + lot.id)
      await page.locator('.bid-panel').waitFor()
      await capture('sala')
      await page.goto(base + '/bidder/wallet')
      await page.locator('.wallet-balances').waitFor()
      await capture('carteira')
      await context.close()
      console.log(device, theme, 'real stack OK')
    }
  }
} finally {
  await browser?.close()
  server.kill()
}
