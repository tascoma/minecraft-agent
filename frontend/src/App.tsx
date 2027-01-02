import { useEffect, useState } from 'react'
import type { Status } from './api/client'
import { usePoll } from './api/client'
import { Logs } from './pages/Logs'
import { Now } from './pages/Now'
import { Performance } from './pages/Performance'
import { World } from './pages/World'

const views = [['now', 'Now'], ['performance', 'Performance'], ['world', 'World'], ['logs', 'Logs']] as const
const states = { online: '● Online', connecting: '◐ Connecting', offline: '○ Offline' }

/** The open view, kept in the address (#logs) so a reload or bookmark comes back to it. */
function useView() {
  const read = () => views.find(([id]) => `#${id}` === window.location.hash)?.[0] ?? 'now'
  const [view, setView] = useState(read)
  useEffect(() => {
    const update = () => setView(read())
    window.addEventListener('hashchange', update)
    return () => window.removeEventListener('hashchange', update)
  }, [])
  return view
}

export default function App() {
  const view = useView()
  const status = usePoll<Status>('/status', 2000)
  const worlds = usePoll<string[]>('/worlds', 30_000)
  const [picked, setPicked] = useState<string | null>(null)

  // The world the bot is in, until another is picked.
  const current = status.data?.report?.world_id
  const world = picked ?? current ?? worlds.data?.[0] ?? ''
  const options = [...new Set([...(current ? [current] : []), ...(worlds.data ?? [])])]
  const state = status.error ? undefined : status.data?.state

  return (
    <>
      <header className="top">
        <h1>{status.data?.report?.username ?? 'Minecraft agent'}</h1>
        {state && <span className={`state ${state}`}>{states[state]}</span>}
        <nav>
          {views.map(([id, name]) => <a key={id} href={`#${id}`} aria-current={id === view ? 'page' : undefined}>{name}</a>)}
        </nav>
        {options.length > 1 && (
          <label className="world">
            World{' '}
            <select value={world} onChange={(e) => setPicked(e.target.value)}>
              {options.map((id) => <option key={id} value={id}>{id || 'no id'}</option>)}
            </select>
          </label>
        )}
      </header>
      <main>
        {status.error && <p className="problem" role="alert">⚠ {status.error}</p>}
        {view === 'now' && <Now status={status.error ? undefined : status.data} world={world} />}
        {view === 'performance' && <Performance />}
        {view === 'world' && <World world={world} />}
        {view === 'logs' && <Logs />}
      </main>
    </>
  )
}
