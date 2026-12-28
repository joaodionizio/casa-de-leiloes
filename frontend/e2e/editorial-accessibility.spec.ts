import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'
import { lotId, makeLots, mockApi } from './support/mockApi'

for (const theme of ['light', 'dark'] as const) {
  for (const width of [320, 768, 1440]) {
    test(`vitrine e sala em ${theme}, ${width}px: WCAG 2.2 AA automatizada`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 })
      await page.addInitScript(value => localStorage.setItem('atrio-theme', value), theme)
      await mockApi(page, { lots: makeLots({ live: 3, scheduled: 2, ended: 2 }) })
      for (const path of ['/', `/lots/${lotId(1)}`]) {
        await page.goto(path)
        await expect(page.locator(path === '/' ? '.featured' : '#lot-title')).toBeVisible()
        const results = await new AxeBuilder({ page })
          .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
          .analyze()
        expect(results.violations).toEqual([])
        expect(await page.evaluate(() => document.documentElement.scrollWidth))
          .toBeLessThanOrEqual(width)
      }
    })
  }
}

test('tema persiste, fontes locais carregam e o atalho alcança o conteúdo', async ({ page }) => {
  await mockApi(page, { lots: makeLots({ live: 2 }) })
  await page.goto('/')
  await page.keyboard.press('Tab')
  await expect(page.getByRole('link', { name: 'Pular para o conteúdo' })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.locator('main')).toBeFocused()
  await page.getByRole('button', { name: 'Ativar modo escuro' }).click()
  await page.reload()
  await expect(page.getByRole('button', { name: 'Ativar modo claro' })).toBeVisible()
  await page.evaluate(() => document.fonts.ready)
  expect(await page.evaluate(() => document.fonts.check('500 24px "Playfair Display"'))).toBe(true)
  expect(await page.evaluate(() => document.fonts.check('400 16px "DM Sans"'))).toBe(true)
  await expect(page.locator('.featured-art img')).toHaveCSS('object-fit', 'contain')
})

for (const theme of ['light', 'dark'] as const) {
  for (const role of [null, 'BIDDER', 'AUCTIONEER'] as const) {
    test(`telas de conta e suporte em ${theme}, papel ${role ?? 'visitante'}`, async ({ page }) => {
      await page.setViewportSize({ width: 375, height: 812 })
      await page.addInitScript(value => localStorage.setItem('atrio-theme', value), theme)
      await mockApi(page, { session: role, lots: makeLots({ live: 2 }) })
      const paths = role === 'BIDDER'
        ? ['/bidder/wallet', '/bidder/wins']
        : role === 'AUCTIONEER'
          ? ['/auctioneer/lots', '/auctioneer/lots/new']
          : ['/login', '/register', `/lots/${lotId(1)}/audit`, `/lots/${lotId(1)}/receipt`, '/pagina-inexistente']
      for (const path of paths) {
        await page.goto(path)
        await expect(page.locator('main h1').first()).toBeVisible()
        const results = await new AxeBuilder({ page })
          .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
          .analyze()
        expect(results.violations, path).toEqual([])
        expect(await page.evaluate(() => document.documentElement.scrollWidth), path).toBeLessThanOrEqual(375)
      }
    })
  }
}
