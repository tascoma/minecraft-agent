import { useState } from 'react'
import type { PerfSample, Range, Run, Stats } from '../api/client'
import { usePoll } from '../api/client'
import { Bars, Chart } from '../components/Chart'
import { Card, Choices, Empty, Problem, Sign, Tile } from '../components/ui'
import { dateTime, dayLabel, dollars, hourLabel, seconds, when, words } from '../utils/format'

const ranges = [['24h', 'Last 24 hours'], ['7d', 'Last 7 days'], ['30d', 'Last 30 days']] as const
const kinds: Record<string, string> = {
  chat: 'agent',
  event: 'reaction',
  fallback: 'no reply',
  error: 'failed',
  over_budget: 'over budget',
  fast: 'free',
  small_talk: 'free, ignored',
}
const failed = ['fallback', 'error', 'over_budget']

function Runs({ runs }: { runs: Run[] }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr><th>When</th><th>Handled by</th><th>Message</th><th>Tools</th><th className="number">Time</th><th className="number">Tokens in / out</th><th className="number">Cost</th></tr>
        </thead>
        <tbody>
          {runs.map((r) => (
            <tr key={r.id}>
              <td className="nowrap">{when(r.at)}</td>
              <td className="nowrap">{failed.includes(r.kind) && <><Sign tone="bad" /> </>}{kinds[r.kind] ?? r.kind}</td>
              <td className="message">
                {r.message ? <div><span className="muted">{r.username}:</span> {r.message}</div> : <span className="muted">{r.username} (text not kept)</span>}
                {r.reply && <div><span className="muted">bot:</span> {r.reply}</div>}
                {r.error && <div className="error">{r.error}</div>}
              </td>
              <td>{r.tools.map(words).join(', ')}</td>
              <td className="number">{seconds(r.seconds)}</td>
              <td className="number">{r.input_tokens.toLocaleString()} / {r.output_tokens.toLocaleString()}</td>
              <td className="number">{dollars(r.cost)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function Performance() {
  const [range, setRange] = useState<Range>('24h')
  const stats = usePoll<Stats>(`/stats?range=${range}`, 10_000)
  const runs = usePoll<Run[]>(`/runs?limit=100&range=${range}`, 10_000)
  const perf = usePoll<PerfSample[]>(`/perf?range=${range}`, 60_000)

  const s = stats.data
  const buckets = s?.buckets ?? []
  const short = s?.bucket === 'day' ? dayLabel : hourLabel
  const time = {
    ticks: buckets.map((b) => short(b.at)),
    names: buckets.map((b) => (s?.bucket === 'day' ? dayLabel(b.at) : dateTime(b.at))),
  }
  const samples = perf.data ?? []
  const latest = samples.at(-1)
  const perfTime = {
    ticks: samples.map((p) => (range === '24h' ? hourLabel(p.at) : dayLabel(p.at))),
    names: samples.map((p) => dateTime(p.at)),
  }
  const ms = (v: number) => `${Number(v.toFixed(v < 10 ? 1 : 0))} ms`

  return (
    <>
      <div className="filters"><Choices label="Time range" value={range} options={ranges} onChange={setRange} /></div>
      <Problem of={[stats, runs, perf]} />
      <div className={stats.stale || runs.stale || perf.stale ? 'reloading' : undefined}>
        {s && (
          <>
            <h2 className="section">Agent</h2>
            <div className="tiles">
              <Tile label="Spent" value={dollars(s.total.cost)} />
              <Tile label="Agent runs" value={s.total.agent_runs.toLocaleString()} note={`${s.total.free_runs.toLocaleString()} more messages answered free`} />
              <Tile label="Median response" value={s.total.median_seconds === null ? '–' : seconds(s.total.median_seconds)} />
              <Tile label="Read from cache" value={s.cache_hit_rate === null ? '–' : `${Math.round(s.cache_hit_rate * 100)}%`} note="of input tokens" />
              <Tile label="Failed runs" value={<>{s.total.errors > 0 && <><Sign tone="bad" /> </>}{s.total.errors}</>} />
            </div>
            <div className="grid">
              <Card title={`Cost per ${s.bucket}`}>
                <Chart label={`Cost per ${s.bucket}`} kind="columns" {...time} format={dollars} series={[{ name: 'Cost', color: 1, values: buckets.map((b) => b.cost) }]} />
              </Card>
              <Card title={`Messages per ${s.bucket}`}>
                <Chart
                  label={`Messages per ${s.bucket}`}
                  kind="columns"
                  {...time}
                  format={(v) => String(Number(v.toFixed(1)))}
                  series={[
                    { name: 'Agent', color: 1, values: buckets.map((b) => b.agent_runs) },
                    { name: 'Answered free', color: 2, values: buckets.map((b) => b.free_runs) },
                  ]}
                />
              </Card>
              <Card title={`Median response time per ${s.bucket}`}>
                <Chart label={`Median response time per ${s.bucket}`} kind="columns" {...time} format={seconds} series={[{ name: 'Median', color: 1, values: buckets.map((b) => b.median_seconds) }]} />
              </Card>
              <Card title="Tools used">
                {s.tools.length ? <Bars rows={s.tools.slice(0, 10).map((t) => ({ name: words(t.name), value: t.count, text: String(t.count) }))} /> : <Empty>No tools used in this time.</Empty>}
              </Card>
              <Card title="Messages" aside={runs.data?.length === 100 ? 'newest 100' : undefined} wide>
                {runs.data?.length ? <Runs runs={runs.data} /> : <Empty>No messages in this time.</Empty>}
              </Card>
            </div>
          </>
        )}
        {perf.data && (
          <>
            <h2 className="section">Bot process</h2>
            {latest ? (
              <div className="grid">
                <Card title="Event loop lag" aside="lower is smoother">
                  <Chart
                    label="Event loop lag"
                    kind="lines"
                    {...perfTime}
                    format={ms}
                    series={[
                      { name: 'Typical (p50)', color: 1, values: samples.map((p) => p.lag_p50_ms) },
                      { name: 'Slowest 1% (p99)', color: 2, values: samples.map((p) => p.lag_p99_ms) },
                    ]}
                  />
                </Card>
                <Card title="Memory">
                  <Chart label="Memory used by the bot" kind="lines" {...perfTime} format={(v) => `${Math.round(v)} MB`} series={[{ name: 'Memory', color: 1, values: samples.map((p) => p.memory_mb) }]} />
                </Card>
                <Card title="Busiest handlers" aside={`share of a CPU core, 5 minutes to ${when(latest.at)}`} wide>
                  {latest.handlers.length ? <Bars rows={latest.handlers.slice(0, 10).map((h) => ({ name: h.name, value: h.core_percent, text: `${h.core_percent.toFixed(2)}%` }))} /> : <Empty>Nothing timed.</Empty>}
                </Card>
              </div>
            ) : (
              <Empty>No reports in this time. The bot sends one every 5 minutes while it runs.</Empty>
            )}
          </>
        )}
      </div>
    </>
  )
}
