/** "iron_pickaxe" -> "iron pickaxe" */
export const words = (name: string) => name.replaceAll('_', ' ')

export const place = ({ x, y, z }: { x: number; y: number; z: number }) => `${x}, ${y}, ${z}`

/** "overworld", "the nether", "the end" */
export const dimension = (name: string) => words(name.replace('minecraft:', ''))

export function dollars(amount: number): string {
  if (amount === 0) return '$0'
  if (amount < 0.0001) return '<$0.0001'
  return `$${amount.toFixed(amount < 0.1 ? 4 : 2)}`
}

export const seconds = (s: number) => `${s.toFixed(1)} s`

const clock = new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' })
const clockSeconds = new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit', second: '2-digit' })
const day = new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric' })
const hour = new Intl.DateTimeFormat(undefined, { hour: 'numeric' })

const date = (at: number) => new Date(at * 1000)
export const dayLabel = (at: number) => day.format(date(at))
export const hourLabel = (at: number) => hour.format(date(at))
export const dateTime = (at: number) => `${day.format(date(at))}, ${clock.format(date(at))}`

/** Today: "2:03:11 PM"; before: "Dec 17, 7:51 PM" */
export function when(at: number): string {
  return date(at).toDateString() === new Date().toDateString() ? clockSeconds.format(date(at)) : dateTime(at)
}

/** "just now", "5 min ago", "3 h ago", "2 days ago" */
export function ago(at: number): string {
  const minutes = Math.floor((Date.now() / 1000 - at) / 60)
  if (minutes < 1) return 'just now'
  if (minutes < 60) return `${minutes} min ago`
  if (minutes < 48 * 60) return `${Math.floor(minutes / 60)} h ago`
  return `${Math.floor(minutes / (24 * 60))} days ago`
}

/** "4:05" since `at`, or "1:02:09" past an hour */
export function elapsed(at: number): string {
  const total = Math.max(0, Math.floor(Date.now() / 1000 - at))
  const [h, m, s] = [Math.floor(total / 3600), Math.floor(total / 60) % 60, total % 60]
  const two = (n: number) => String(n).padStart(2, '0')
  return h ? `${h}:${two(m)}:${two(s)}` : `${m}:${two(s)}`
}

/** Minecraft ticks since sunrise (6:00) -> "14:30" */
export function gameClock(ticks: number): string {
  const minutes = Math.floor(((ticks / 1000 + 6) % 24) * 60)
  return `${String(Math.floor(minutes / 60)).padStart(2, '0')}:${String(minutes % 60).padStart(2, '0')}`
}
