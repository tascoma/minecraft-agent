import { useEffect, useRef, useState } from 'react'
import type { KeyboardEvent, PointerEvent } from 'react'

export type Series = { name: string; color: 1 | 2; values: (number | null)[] }

type Props = {
  /** What the chart shows, for screen readers. */
  label: string
  kind: 'columns' | 'lines'
  series: Series[]
  /** One per value: short ones go on the axis, long ones in the tooltip and table. */
  ticks: string[]
  names: string[]
  format: (value: number) => string
}

const height = 180
const margin = { top: 10, right: 8, bottom: 22, left: 58 }
const plotHeight = height - margin.top - margin.bottom

/** The smallest of 1, 2, 2.5 or 5 times a power of ten that is at least `value`. */
function roundUp(value: number): number {
  const power = 10 ** Math.floor(Math.log10(value))
  return ([1, 2, 2.5, 5, 10].find((m) => m * power >= value * 0.9999) ?? 10) * power
}

/** A column with rounded top corners, square at the bottom. */
function column(x: number, y: number, w: number, h: number, rounded: boolean): string {
  const r = rounded ? Math.min(4, w / 2, h) : 0
  return `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h}Z`
}

/** Line segments through the values, with a gap wherever there is none. */
function linePath(values: (number | null)[], x: (i: number) => number, y: (v: number) => number): string {
  return values
    .map((v, i) => (v === null ? '' : `${i > 0 && values[i - 1] !== null ? 'L' : 'M'}${x(i)},${y(v)}`))
    .join('')
}

export function Chart({ label, kind, series, ticks, names, format }: Props) {
  const box = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(0)
  const [active, setActive] = useState<number | null>(null)

  useEffect(() => {
    if (!box.current) return
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width))
    observer.observe(box.current)
    return () => observer.disconnect()
  }, [])

  const count = names.length
  const stacked = kind === 'columns'
  const totals = names.map((_, i) =>
    stacked
      ? series.reduce((sum, s) => sum + (s.values[i] ?? 0), 0)
      : Math.max(...series.map((s) => s.values[i] ?? 0)),
  )
  const highest = Math.max(...totals, 0)
  const step = highest > 0 ? roundUp(highest / 3) : 1
  const top = highest > 0 ? Math.ceil(highest / step - 0.0001) * step : 1
  const gridValues = highest > 0 ? Array.from({ length: Math.round(top / step) + 1 }, (_, i) => i * step) : [0]

  const plotWidth = Math.max(0, width - margin.left - margin.right)
  const band = plotWidth / Math.max(1, count)
  const barWidth = Math.max(1, Math.min(24, band - 2))
  const center = (i: number) => margin.left + band * (i + 0.5)
  const y = (value: number) => margin.top + plotHeight * (1 - value / top)
  const tickEvery = Math.max(1, Math.ceil(count / Math.max(1, Math.floor(plotWidth / 64))))
  const shown = active !== null && active < count ? active : null

  function point(event: PointerEvent<SVGSVGElement>) {
    const x = event.clientX - event.currentTarget.getBoundingClientRect().left - margin.left
    setActive(Math.min(count - 1, Math.max(0, Math.floor(x / band))))
  }
  function move(event: KeyboardEvent) {
    const by = { ArrowLeft: -1, ArrowRight: 1 }[event.key]
    if (!by) return
    event.preventDefault()
    setActive((i) => Math.min(count - 1, Math.max(0, (i ?? count - 1) + by)))
  }

  return (
    <div className="chart">
      {series.length > 1 && (
        <ul className="legend">
          {series.map((s) => (
            <li key={s.name}>
              <i className={`key ${kind} s${s.color}`} />
              {s.name}
            </li>
          ))}
        </ul>
      )}
      <div ref={box} className="plot" style={{ height }}>
        {width > 0 && (
          <svg
            width={width}
            height={height}
            role="img"
            aria-label={`${label}. Use the arrow keys to read values.`}
            tabIndex={0}
            onPointerMove={point}
            onPointerLeave={() => setActive(null)}
            onKeyDown={move}
            onFocus={() => setActive((i) => i ?? count - 1)}
            onBlur={() => setActive(null)}
          >
            {gridValues.map((value) => (
              <g key={value}>
                <line className={value === 0 ? 'baseline' : 'gridline'} x1={margin.left} x2={width - margin.right} y1={y(value)} y2={y(value)} />
                <text x={margin.left - 8} y={y(value)} dy="0.32em" textAnchor="end">{format(value)}</text>
              </g>
            ))}
            {ticks.map((tick, i) =>
              i % tickEvery === 0 ? <text key={names[i]} x={center(i)} y={height - 5} textAnchor="middle">{tick}</text> : null,
            )}
            {kind === 'lines' && shown !== null && (
              <line className="crosshair" x1={center(shown)} x2={center(shown)} y1={margin.top} y2={margin.top + plotHeight} />
            )}
            {kind === 'columns'
              ? names.map((name, i) => {
                  let base = 0
                  const drawn = series.filter((s) => (s.values[i] ?? 0) > 0)
                  return (
                    <g key={name} className={shown === i ? 'lifted' : undefined}>
                      {drawn.map((s, part) => {
                        const value = s.values[i] ?? 0
                        const bottom = y(base) - (part > 0 ? 2 : 0) // the gap between stacked parts
                        base += value
                        const h = Math.max(1, bottom - y(base))
                        return <path key={s.name} className={`fill s${s.color}`} d={column(center(i) - barWidth / 2, bottom - h, barWidth, h, part === drawn.length - 1)} />
                      })}
                    </g>
                  )
                })
              : series.map((s) => (
                  <g key={s.name}>
                    <path className={`stroke s${s.color}`} d={linePath(s.values, center, y)} />
                    {s.values.map((v, i) => {
                      // A value with no neighbors has no line to show it.
                      const alone = v !== null && (s.values[i - 1] ?? null) === null && (s.values[i + 1] ?? null) === null
                      return v !== null && (alone || shown === i) ? <circle key={names[i]} className={`dot s${s.color}`} cx={center(i)} cy={y(v)} r={4} /> : null
                    })}
                  </g>
                ))}
          </svg>
        )}
        {shown !== null && (
          <div className="tooltip" style={center(shown) > width / 2 ? { right: width - center(shown) + 12 } : { left: center(shown) + 12 }}>
            <div className="muted">{names[shown]}</div>
            {series.map((s) => (
              <div key={s.name} className="tooltip-row">
                <i className={`key lines s${s.color}`} />
                <strong>{s.values[shown] === null ? 'none' : format(s.values[shown])}</strong>
                <span className="muted">{s.name}</span>
              </div>
            ))}
          </div>
        )}
      </div>
      <details>
        <summary>Show as table</summary>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>When</th>
                {series.map((s) => <th key={s.name} className="number">{s.name}</th>)}
              </tr>
            </thead>
            <tbody>
              {names.map((name, i) => (
                <tr key={name}>
                  <td>{name}</td>
                  {series.map((s) => <td key={s.name} className="number">{s.values[i] === null ? '–' : format(s.values[i])}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  )
}

/** Horizontal bars, largest first, each with its number at the end. */
export function Bars({ rows }: { rows: { name: string; value: number; text: string }[] }) {
  const highest = Math.max(...rows.map((r) => r.value), 0)
  return (
    <ul className="bars">
      {rows.map((r) => (
        <li key={r.name}>
          <span className="bar-name">{r.name}</span>
          <span className="bar-track">
            <i style={{ width: `${highest ? (r.value / highest) * 100 : 0}%` }} />
            <span>{r.text}</span>
          </span>
        </li>
      ))}
    </ul>
  )
}
