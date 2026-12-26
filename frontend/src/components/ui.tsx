import type { ReactNode } from 'react'

export function Card({ title, aside, wide, children }: { title: string; aside?: ReactNode; wide?: boolean; children: ReactNode }) {
  return (
    <section className={wide ? 'card wide' : 'card'}>
      <header>
        <h2>{title}</h2>
        {aside && <span className="muted">{aside}</span>}
      </header>
      {children}
    </section>
  )
}

export function Tile({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div className="card tile">
      <div className="muted">{label}</div>
      <div className="value">{value}</div>
      {note && <div className="muted">{note}</div>}
    </div>
  )
}

/** A bar for "how much is left": blue, then amber and red as it runs low. */
export function Meter({ label, value, max, text }: { label: string; value: number; max: number; text: string }) {
  const share = max > 0 ? Math.min(1, Math.max(0, value / max)) : 0
  const level = share <= 0.25 ? 'critical' : share <= 0.5 ? 'warning' : 'fine'
  return (
    <div className="meter">
      <div className="meter-text">
        <span className="muted">{label}</span>
        <span>
          {text}
          {level === 'critical' && ' ⚠ low'}
        </span>
      </div>
      <div className={`track ${level}`} role="meter" aria-label={label} aria-valuenow={value} aria-valuemin={0} aria-valuemax={max}>
        <div style={{ width: `${share * 100}%` }} />
      </div>
    </div>
  )
}

export function Choices<T extends string>({ label, value, options, onChange }: {
  label: string
  value: T
  options: readonly (readonly [T, string])[]
  onChange: (value: T) => void
}) {
  return (
    <div className="choices" role="group" aria-label={label}>
      {options.map(([option, name]) => (
        <button key={option} type="button" aria-pressed={option === value} onClick={() => onChange(option)}>
          {name}
        </button>
      ))}
    </div>
  )
}

export const Empty = ({ children }: { children: ReactNode }) => <p className="empty">{children}</p>

/** Why something could not be loaded; nothing when all is well. */
export function Problem({ of }: { of: { error: string | null }[] }) {
  const error = of.find((poll) => poll.error)?.error
  return error ? <p className="problem" role="alert">⚠ {error}</p> : null
}
