export const money = (v) =>
  new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 }).format(Number(v || 0))
export const qty = (v) => new Intl.NumberFormat('en-IN', { maximumFractionDigits: 3 }).format(Number(v || 0))
export const num = (v) => new Intl.NumberFormat('en-IN').format(Number(v || 0))
export const fdate = (v) => {
  if (!v) return '—'
  const d = new Date(v.length === 10 ? v + 'T00:00:00' : v)
  return d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' })
}
export const fdatetime = (v) => (v ? new Date(v).toLocaleString('en-GB', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' }) : '—')
export const today = () => {
  const d = new Date()
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10)
}
export const ago = (v) => {
  const s = Math.max(1, Math.floor((Date.now() - new Date(v).getTime()) / 1000))
  if (s < 60) return 'just now'
  if (s < 3600) return `${Math.floor(s / 60)} min ago`
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`
  return `${Math.floor(s / 86400)} d ago`
}
// Decimal-safe-ish rounding for UI previews only; the server is the source of truth for totals.
export const r2 = (n) => Math.round((Number(n) + Number.EPSILON) * 100) / 100
