// Export a rendered Recharts chart (an <svg> inside `container`) as a PNG file.

export async function exportChartPng(container, filename = 'chart.png', { title } = {}) {
  const svg = container?.querySelector('svg.recharts-surface') || container?.querySelector('svg')
  if (!svg) throw new Error('No chart to export.')
  const { width, height } = svg.getBoundingClientRect()
  const clone = svg.cloneNode(true)
  clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg')
  clone.setAttribute('width', width)
  clone.setAttribute('height', height)
  clone.querySelectorAll('text').forEach((t) => {
    t.setAttribute('font-family', 'Inter, Helvetica, Arial, sans-serif')
  })
  const data = new XMLSerializer().serializeToString(clone)
  const url = URL.createObjectURL(new Blob([data], { type: 'image/svg+xml;charset=utf-8' }))
  const img = new Image()
  await new Promise((resolve, reject) => {
    img.onload = resolve
    img.onerror = () => reject(new Error('Could not render the chart image.'))
    img.src = url
  })
  const scale = 2
  const pad = 24
  const titleH = title ? 32 : 0
  const canvas = document.createElement('canvas')
  canvas.width = (width + pad * 2) * scale
  canvas.height = (height + pad * 2 + titleH) * scale
  const ctx = canvas.getContext('2d')
  ctx.scale(scale, scale)
  ctx.fillStyle = '#ffffff'
  ctx.fillRect(0, 0, width + pad * 2, height + pad * 2 + titleH)
  if (title) {
    ctx.fillStyle = '#18181B'
    ctx.font = '600 15px Inter, Helvetica, Arial, sans-serif'
    ctx.fillText(title, pad, pad + 14)
  }
  ctx.drawImage(img, pad, pad + titleH, width, height)
  URL.revokeObjectURL(url)
  const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'))
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
}

export function slug(text) {
  return (text || 'chart').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 60) || 'chart'
}
