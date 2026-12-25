import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'
import { lotId, makeLots, mockApi } from './support/mockApi'

for (const theme of ['light', 'dark'] as const) {
  test(`destaque preserva proporção e suaviza quatro bordas em ${theme}`, async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 })
    await page.addInitScript(value => localStorage.setItem('atrio-theme', value), theme)
    await mockApi(page, { lots: makeLots({ live: 4, scheduled: 3 }) })
    await page.goto('/')
    const image = page.locator('.featured-art img')
    await expect(image).toBeVisible()
    const style = await image.evaluate(async (node: HTMLImageElement) => {
      const computed = getComputedStyle(node)
      const url = computed.maskImage.match(/url\(["']?(.*?)["']?\)/)?.[1]
      if (!url) throw new Error('Máscara da obra ausente')
      const mask = new Image()
      mask.src = url
      await mask.decode()
      const canvas = document.createElement('canvas')
      canvas.width = 1000
      canvas.height = 700
      const context = canvas.getContext('2d')!
      context.drawImage(mask, 0, 0, 1000, 700)
      const alpha = (x: number, y: number) => context.getImageData(x, y, 1, 1).data[3]
      return {
        edges: [alpha(0, 350), alpha(999, 350), alpha(500, 0), alpha(500, 699)],
        center: alpha(500, 350),
        fit: computed.objectFit,
      }
    })
    for (const edge of style.edges) expect(edge).toBeLessThan(150)
    expect(style.center).toBeGreaterThan(240)
    expect(style.fit).toBe('contain')
    const next = page.getByRole('button', { name: /Próximo.*Ao vivo/ })
    await expect(next).toBeVisible()
    await next.click()
    await expect.poll(() => page.locator('.rail-live').evaluate(node => node.scrollLeft)).toBeGreaterThan(0)
    expect((await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze()).violations).toEqual([])
  })
}

test('sala distingue formato do valor e confirmação financeira', async ({ page }) => {
  await mockApi(page, { session: 'BIDDER', lots: makeLots({ live: 1 }) })
  await page.goto(`/lots/${lotId(1)}`)
  await expect(page.getByText(/O valor reconhecido indica apenas o formato/)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Dar lance' })).toBeVisible()
  await expect(page.locator('.bid-figures')).toContainText('Próximo lance mínimo')
})

test('criação mostra apenas a etapa atual do fluxo', async ({ page }) => {
  await mockApi(page, { session: 'AUCTIONEER' })
  await page.goto('/auctioneer/lots/new')
  const steps = page.getByRole('navigation', { name: 'Etapas de criação do lote' })
  await expect(steps.getByRole('listitem')).toHaveCount(4)
  await expect(steps.locator('[aria-current="step"]')).toHaveText(/Escolher obra/)
  await expect(steps.locator('[aria-current="step"]')).toHaveCount(1)
  await page.goto('/auctioneer/lots')
  await expect(page.getByRole('button', { name: 'Criar lote', exact: true })).toBeVisible()
})
