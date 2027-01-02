import { useState } from 'react'
import type { Status } from './api/client'
import { usePoll } from './api/client'
import { Shell } from './components/Shell'
import { Problem } from './components/ui'
import { Logs } from './pages/Logs'
import { Now } from './pages/Now'
import { Performance } from './pages/Performance'
import { World } from './pages/World'

export default function App() {
  const status = usePoll<Status>('/status', 2000)
  const worlds = usePoll<string[]>('/worlds', 30_000)
  const [picked, setPicked] = useState<string | null>(null)

  // The world the bot is in, until another is picked.
  const current = status.data?.report?.world_id
  const world = picked ?? current ?? worlds.data?.[0] ?? ''
  const options = [...new Set([...(current ? [current] : []), ...(worlds.data ?? [])])]

  return (
    <Shell
      botName={status.data?.report?.username}
      state={status.error ? undefined : status.data?.state}
      world={world}
      worlds={options}
      onWorld={setPicked}
    >
      {(page) => (
        <>
          <Problem of={[status]} />
          {page === 'now' && <Now status={status.error ? undefined : status.data} world={world} />}
          {page === 'performance' && <Performance />}
          {page === 'world' && <World world={world} />}
          {page === 'logs' && <Logs />}
        </>
      )}
    </Shell>
  )
}
