import { useState } from 'react'
import type { Chest, JournalEvent, Note, Place } from '../api/client'
import { usePoll } from '../api/client'
import { Card, Empty, Problem, Sign } from '../components/ui'
import { ago, dimension, place, when, words } from '../utils/format'

export function World({ world }: { world: string }) {
  const [search, setSearch] = useState('')
  const query = `world=${encodeURIComponent(world)}`
  const chests = usePoll<Chest[]>(`/chests?${query}`, 10_000)
  const places = usePoll<Place[]>(`/places?${query}`, 10_000)
  const notes = usePoll<Note[]>(`/notes?${query}`, 10_000)
  const events = usePoll<JournalEvent[]>(`/events?limit=200&${query}`, 10_000)

  const wanted = search.trim().toLowerCase()
  const found = (chests.data ?? [])
    .map((chest) => ({
      ...chest,
      shown: Object.entries(chest.items).filter(([name]) => words(name).includes(wanted)).sort((a, b) => b[1] - a[1]),
    }))
    .filter((chest) => !wanted || chest.shown.length > 0)

  return (
    <>
      <Problem of={[chests, places, notes, events]} />
      <div className={chests.stale ? 'grid reloading' : 'grid'}>
        <Card title="Chests" aside="as of the bot's last look inside" wide>
          <input type="search" placeholder="Find an item" aria-label="Find an item" value={search} onChange={(e) => setSearch(e.target.value)} />
          {chests.data && found.length === 0 && <Empty>{wanted ? `No chest has “${search.trim()}”.` : "The bot hasn't opened any chests here."}</Empty>}
          {found.map((chest) => (
            <div key={`${chest.dimension} ${place(chest)}`} className="chest">
              <h3>{place(chest)} <span className="muted">{dimension(chest.dimension)}, seen {ago(chest.seen_at)}</span></h3>
              {chest.shown.length === 0 && <Empty>Empty.</Empty>}
              <ul className="items">{chest.shown.map(([name, count]) => <li key={name}>{words(name)} <strong>{count}</strong></li>)}</ul>
            </div>
          ))}
        </Card>
        <Card title="Saved places">
          {places.data?.length === 0 && <Empty>None yet. Say “remember this as home” in chat.</Empty>}
          <ul className="lines">{places.data?.map((p) => <li key={p.name}><strong>{p.name}</strong><span className="muted">{place(p)}, {dimension(p.dimension)}</span></li>)}</ul>
        </Card>
        <Card title="Notes">
          {notes.data?.length === 0 && <Empty>None yet. Say “remember that the mine floods” in chat.</Empty>}
          <ul className="lines">{notes.data?.map((n) => <li key={n.text}><span>{n.text}</span><span className="muted">{n.by}, {ago(n.at)}</span></li>)}</ul>
        </Card>
        <Card title="Journal" aside={events.data?.length === 200 ? 'newest 200' : undefined} wide>
          {events.data?.length === 0 && <Empty>Nothing has happened in this world yet.</Empty>}
          <ul className="lines">{events.data?.map((e) => <li key={`${e.at} ${e.text}`}><span>{e.kind === 'death' && <><Sign tone="bad" /> </>}{e.text}</span><time className="muted">{when(e.at)}</time></li>)}</ul>
        </Card>
      </div>
    </>
  )
}
