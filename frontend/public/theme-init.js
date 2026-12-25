// Apply the saved theme before styles and the application load.
// A local script also works under the application's script-src 'self' policy.
(() => {
  let preferred
  try { preferred = localStorage.getItem('atrio-theme') } catch { /* storage unavailable */ }
  const theme = preferred === 'light' || preferred === 'dark'
    ? preferred : matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
  document.documentElement.dataset.theme = theme
})()
