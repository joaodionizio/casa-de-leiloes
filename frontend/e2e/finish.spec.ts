import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'
import { mockApi } from './support/mockApi'

for (const width of [320, 390, 768, 1440, 1920]) {
  test(`conta e navegação permanecem legíveis em ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await mockApi(page, { session: 'BIDDER' })
    await page.goto('/')
    const account = page.locator('.account')
    await expect(account).toBeVisible()
    if (width <= 640) {
      const menu = account.getByRole('button', { name: 'Conta: Licitante' })
      await expect(menu).toBeVisible()
      await menu.focus()
      await page.keyboard.press('Enter')
      await expect(account.locator('.account-email')).toBeVisible()
      await expect(account.locator('.account-email')).toHaveText('bidder1@example.com')
      const email = await account.locator('.account-email').boundingBox()
      expect(email).not.toBeNull()
      expect(email!.x).toBeGreaterThanOrEqual(0)
      expect(email!.x + email!.width).toBeLessThanOrEqual(width)
      const results = await new AxeBuilder({ page })
        .withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze()
      expect(results.violations).toEqual([])
      await page.keyboard.press('Enter')
    } else {
      await expect(account.getByText('Licitante', { exact: true })).toBeVisible()
    }
    await expect(account.getByRole('button', { name: 'Sair' })).toBeVisible()
    await expect(page.getByRole('navigation', { name: 'Principal' }).getByRole('link', { name: 'Carteira' })).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  })
}

for (const path of ['/login', '/register']) {
  for (const theme of ['light', 'dark']) {
    test(`autenticação ${path} em ${theme} preserva acessibilidade`, async ({ page }) => {
      await page.addInitScript(value => localStorage.setItem('atrio-theme', value), theme)
      await page.emulateMedia({ reducedMotion: 'reduce' })
      await mockApi(page)
      await page.goto(path)
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      const results = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze()
      expect(results.violations).toEqual([])
    })
  }
}
