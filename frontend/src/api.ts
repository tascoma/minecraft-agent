// The backend's read-only dashboard API (backend/app/routes/monitoring.py). Types match
// backend/app/schemas/monitoring.py; times are Unix seconds.
import { useEffect, useState } from 'react'

export type Range = '24h' | '7d' | '30d'

export type Position = { x: number; y: number; z: number }

export type Stack = { name: string; count: number; durability: number | null }

export type Player = {
  health: number
  food: number
  level: number
  position: Position
  dimension: string
  time_of_day: number
  raining: boolean
  thundering: boolean
  held_item: string | null
  equipment: Record<string, Stack>
  inventory: Stack[]
  free_slots: number
  nearby_entities: { name: string; kind: string; distance: number; count: number | null }[]
  players: string[]
  following: string | null
  fighting: string | null
  task: { description: string; progress: string | null; started_at: number } | null
  queue: string[]
}

export type Status = {
  state: 'online' | 'connecting' | 'offline'
  seen_at: number | null
  report: { username: string; server: string; world_id: string | null; player: Player | null } | null
  spent_this_hour: number
  budget_per_hour: number
}

export type Run = {
  id: number
  at: number
  kind: string
  username: string
  message: string | null
  reply: string | null
  error: string | null
  model: string
  seconds: number
  input_tokens: number
  cached_tokens: number
  output_tokens: number
  requests: number
  cost: number
  tools: string[]
}

export type RunBucket = {
  at: number
  agent_runs: number
  free_runs: number
  errors: number
  cost: number
  median_seconds: number | null
}

export type Stats = {
  bucket: 'hour' | 'day'
  total: RunBucket
  cache_hit_rate: number | null
  buckets: RunBucket[]
  tools: { name: string; count: number }[]
}

export type PerfSample = {
  at: number
  lag_p50_ms: number
  lag_p99_ms: number
  lag_max_ms: number
  memory_mb: number
  handlers: { name: string; calls: number; avg_ms: number; max_ms: number; core_percent: number }[]
}

export type LogLine = { at: number; source: 'agent' | 'bot'; level: string; logger: string; text: string }
export type JournalEvent = { kind: string; text: string; at: number }
export type Note = { text: string; by: string; at: number }
export type Place = Position & { name: string; dimension: string }
export type Chest = Position & { dimension: string; items: Record<string, number>; seen_at: number }

export type Poll<T> = {
  /** The last answer, kept while the next one loads and when a request fails. */
  data: T | undefined
  error: string | null
  /** True while `data` still answers an earlier path (another range, another world). */
  stale: boolean
}

async function get<T>(path: string, signal: AbortSignal): Promise<T> {
  const res = await fetch(`/api${path}`, { signal })
  if (res.ok) return (await res.json()) as T
  // The backend explains itself as {"error": "..."}; the dev proxy answers with nothing when it is down.
  const body = (await res.json().catch(() => null)) as { error?: string } | null
  if (body?.error) throw new Error(body.error)
  throw new Error(
    res.status === 404
      ? 'The backend is running an older version. Restart it.'
      : "Can't reach the backend. Start it with “uv run python -m app.main” in backend/.",
  )
}

/** Ask for `path` now and again every `everyMs`, waiting for each answer before asking again. */
export function usePoll<T>(path: string, everyMs: number): Poll<T> {
  const [answer, setAnswer] = useState<{ path: string; data: T }>()
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    let timer: number | undefined
    async function poll() {
      try {
        const data = await get<T>(path, controller.signal)
        if (controller.signal.aborted) return
        setAnswer({ path, data })
        setError(null)
      } catch (err) {
        if (controller.signal.aborted) return
        setError(err instanceof Error ? err.message : String(err))
      }
      timer = window.setTimeout(poll, everyMs)
    }
    void poll()
    return () => {
      controller.abort()
      window.clearTimeout(timer)
    }
  }, [path, everyMs])

  return { data: answer?.data, error, stale: answer !== undefined && answer.path !== path }
}
