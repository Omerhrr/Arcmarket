export function useFormat() {
  const cents = (p: number) => `${Math.round(p * 100)}¢`
  const centsPrecise = (p: number) => {
    const c = p * 100
    const r = Math.round(c * 10) / 10
    return `${Number.isInteger(r) ? r : r.toFixed(1)}¢`
  }
  const pct = (p: number) => `${Math.round(p * 100)}%`
  const money = (v: number, dp = 2) =>
    `$${v.toLocaleString('en-US', { minimumFractionDigits: dp, maximumFractionDigits: dp })}`
  const compact = (v: number) => {
    if (Math.abs(v) >= 1_000_000_000) return `$${(v / 1e9).toFixed(1)}B`
    if (Math.abs(v) >= 1_000_000) return `$${(v / 1e6).toFixed(v >= 1e7 ? 0 : 1)}M`
    if (Math.abs(v) >= 1_000) return `$${(v / 1e3).toFixed(v >= 1e5 ? 0 : 1)}K`
    return `$${v.toFixed(0)}`
  }
  const signed = (v: number, fmt: (n: number) => string = money) =>
    `${v > 0 ? '+' : v < 0 ? '-' : ''}${fmt(Math.abs(v))}`

  const timeLeft = (iso: string) => {
    const end = new Date(iso).getTime()
    const diff = end - Date.now()
    if (diff <= 0) return 'Ended'
    const days = Math.floor(diff / 86400000)
    const hours = Math.floor((diff % 86400000) / 3600000)
    const mins = Math.floor((diff % 3600000) / 60000)
    if (days > 0) return `${days}d ${hours}h left`
    if (hours > 0) return `${hours}h ${mins}m left`
    return `${mins}m left`
  }

  const timeAgo = (iso: string) => {
    const diff = Date.now() - new Date(iso).getTime()
    const s = Math.floor(diff / 1000)
    if (s < 60) return `${s}s ago`
    const m = Math.floor(s / 60)
    if (m < 60) return `${m}m ago`
    const h = Math.floor(m / 60)
    if (h < 24) return `${h}h ago`
    const d = Math.floor(h / 24)
    if (d < 30) return `${d}d ago`
    return new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
  }

  const fmtDate = (iso: string) =>
    new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })

  return { cents, centsPrecise, pct, money, compact, signed, timeLeft, timeAgo, fmtDate }
}
