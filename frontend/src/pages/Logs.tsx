import { useDeferredValue, useState } from 'react'
import type { LogLine } from '../api/client'
import { usePoll } from '../api/client'
import { Choices, Empty, Problem } from '../components/ui'
import { when } from '../utils/format'

const sources = [['all', 'Both'], ['agent', 'Agent'], ['bot', 'Bot']] as const

export function Logs() {
  const [source, setSource] = useState<'all' | 'agent' | 'bot'>('all')
  const [problems, setProblems] = useState(false)
  const [search, setSearch] = useState('')
  const params = new URLSearchParams({ source, problems: String(problems), search: useDeferredValue(search.trim()) })
  const logs = usePoll<LogLine[]>(`/logs?${params}`, 3000)
  return (
    <>
      <div className="filters">
        <Choices label="Log" value={source} options={sources} onChange={setSource} />
        <label><input type="checkbox" checked={problems} onChange={(e) => setProblems(e.target.checked)} /> Only warnings and errors</label>
        <input type="search" placeholder="Search the logs" aria-label="Search the logs" value={search} onChange={(e) => setSearch(e.target.value)} />
      </div>
      <Problem of={[logs]} />
      {logs.data?.length === 0 && <Empty>No log lines match.</Empty>}
      <ol className={logs.stale ? 'log reloading' : 'log'}>
        {logs.data?.map((line, i) => (
          <li key={`${line.at} ${line.source} ${logs.data!.length - i}`} className={/WARN|ERR|CRIT/.test(line.level) ? line.level.slice(0, 4).toLowerCase() : undefined}>
            <time>{when(line.at)}</time>
            <span>{line.source}</span>
            <span className="level">{line.level}</span>
            <pre>{line.text}</pre>
          </li>
        ))}
      </ol>
      {logs.data && logs.data.length > 0 && <p className="muted">Newest first, up to 300 lines. The full logs are in backend/logs/.</p>}
    </>
  )
}
