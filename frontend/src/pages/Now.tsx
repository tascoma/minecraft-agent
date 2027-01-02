import type { JournalEvent, Player, Stack, Status } from '../api/client'
import { usePoll } from '../api/client'
import { Card, Empty, Meter, Problem, Sign } from '../components/ui'
import { ago, dimension, dollars, elapsed, gameClock, place, when, words } from '../utils/format'

const equipmentNames = [['head', 'Head'], ['torso', 'Chest'], ['legs', 'Legs'], ['feet', 'Feet'], ['off-hand', 'Off hand']] as const

function doing(player: Player): string {
  if (player.fighting) return `Fighting a ${words(player.fighting)}`
  if (player.following) return `Following ${player.following}`
  return 'Standing by'
}

function weather(player: Player): string {
  if (player.thundering) return 'thunderstorm'
  return player.raining ? 'rain' : 'clear'
}

function Tasks({ player }: { player: Player }) {
  const { task, queue } = player
  const [done, wanted] = (task?.progress ?? '').split('/').map(Number)
  return (
    <Card title="Tasks" aside={queue.length ? `${queue.length} waiting` : undefined}>
      {task ? (
        <div className="task">
          <strong>{task.description}</strong>
          <span className="muted">running for {elapsed(task.started_at)}</span>
          {wanted > 0 && (
            <div className="progress">
              <div className="track" role="progressbar" aria-label="Progress" aria-valuenow={done} aria-valuemin={0} aria-valuemax={wanted}>
                <div style={{ width: `${Math.min(100, (done / wanted) * 100)}%` }} />
              </div>
              <span>{task.progress}</span>
            </div>
          )}
          {task.progress && !(wanted > 0) && <span>{task.progress}</span>}
        </div>
      ) : (
        <Empty>No job running. {doing(player)}.</Empty>
      )}
      {queue.length > 0 && (
        <ol className="queue">
          {queue.map((job, i) => <li key={`${i} ${job}`}>{job}</li>)}
        </ol>
      )}
    </Card>
  )
}

const wear = (item: Stack) => (item.durability === null ? null : `${Math.round(item.durability * 100)}%`)

function Inventory({ player }: { player: Player }) {
  // Tools stay separate, since each has its own wear; everything else is added up by name.
  const tools = player.inventory.filter((i) => i.durability !== null)
  const counts = new Map<string, number>()
  for (const item of player.inventory) {
    if (item.durability === null) counts.set(item.name, (counts.get(item.name) ?? 0) + item.count)
  }
  const items = [...counts].sort((a, b) => b[1] - a[1])
  return (
    <Card title="Inventory" aside={`${player.free_slots} of 36 slots free`}>
      {tools.length + items.length === 0 && <Empty>Nothing in the inventory.</Empty>}
      <ul className="items">
        {tools.map((item, i) => {
          const low = (item.durability ?? 1) < 0.15
          return (
            <li key={`${i} ${item.name}`}>
              {words(item.name)}
              <span className="muted">{low && <><Sign tone="low" /> </>}{wear(item)} left</span>
            </li>
          )
        })}
        {items.map(([name, count]) => (
          <li key={name}>{words(name)} <strong>{count}</strong></li>
        ))}
      </ul>
      <h3>Wearing</h3>
      <dl className="facts">
        {equipmentNames.map(([slot, name]) => {
          const item = player.equipment[slot]
          return (
            <div key={slot}>
              <dt>{name}</dt>
              <dd>{item ? <>{words(item.name)} {wear(item) && <span className="muted">{wear(item)} left</span>}</> : <span className="muted">nothing</span>}</dd>
            </div>
          )
        })}
      </dl>
    </Card>
  )
}

function Nearby({ player }: { player: Player }) {
  return (
    <Card title="Nearby" aside="within 32 blocks">
      {player.nearby_entities.length === 0 && <Empty>Nobody and nothing around.</Empty>}
      <ul className="lines">
        {player.nearby_entities.slice(0, 10).map((e, i) => (
          <li key={`${i} ${e.name}`}>
            <span>{e.kind === 'hostile' && <><Sign tone="low" /> </>}{e.kind === 'player' ? e.name : words(e.name)}{e.count ? ` × ${e.count}` : ''}</span>
            <span className="muted">{e.kind}, {e.distance.toFixed(0)} blocks</span>
          </li>
        ))}
      </ul>
    </Card>
  )
}

export function Now({ status, world }: { status: Status | undefined; world: string }) {
  const events = usePoll<JournalEvent[]>(`/events?limit=12&world=${encodeURIComponent(world)}`, 5000)
  const player = status?.state === 'online' ? status.report?.player : null
  return (
    <>
      <Problem of={[events]} />
      <div className="grid">
        {status && !player && (
          <Card title="Bot" wide>
            {status.state === 'connecting' ? (
              <Empty>
                The bot is running, but can't get into the world at {status.report?.server}. Open the world to LAN and check
                that MC_HOST and MC_PORT in backend/.env match; the bot keeps trying.
              </Empty>
            ) : (
              <Empty>
                {status.seen_at ? `Last heard from the bot ${ago(status.seen_at)}. ` : "The bot hasn't reported since the backend started. "}
                Start it with “npm start” in bot/.
              </Empty>
            )}
          </Card>
        )}
        {player && (
          <>
            <Card title="Condition" aside={doing(player)}>
              <Meter label="Health" value={player.health} max={20} text={`${player.health} / 20`} />
              <Meter label="Food" value={player.food} max={20} text={`${player.food} / 20`} />
              <dl className="facts">
                <div><dt>Position</dt><dd>{place(player.position)}</dd></div>
                <div><dt>Dimension</dt><dd>{dimension(player.dimension)}</dd></div>
                <div><dt>World time</dt><dd>{gameClock(player.time_of_day)}, {weather(player)}</dd></div>
                <div><dt>Holding</dt><dd>{player.held_item ? words(player.held_item) : 'nothing'}</dd></div>
                <div><dt>Level</dt><dd>{player.level}</dd></div>
                <div><dt>Players</dt><dd>{player.players.join(', ') || 'none'}</dd></div>
              </dl>
            </Card>
            <Tasks player={player} />
            <Inventory player={player} />
            <Nearby player={player} />
          </>
        )}
        {status && (
          <Card title="Claude budget" aside="last hour">
            {status.budget_per_hour > 0 ? (
              <Meter
                label="Left to spend"
                value={status.budget_per_hour - status.spent_this_hour}
                max={status.budget_per_hour}
                text={`${dollars(status.spent_this_hour)} of ${dollars(status.budget_per_hour)} spent`}
              />
            ) : (
              <p>{dollars(status.spent_this_hour)} spent, no limit set.</p>
            )}
          </Card>
        )}
        <Card title="Recent activity">
          {events.data?.length === 0 && <Empty>Nothing has happened in this world yet.</Empty>}
          <ul className="lines">
            {events.data?.map((e) => (
              <li key={`${e.at} ${e.text}`}>
                <span>{e.kind === 'death' && <><Sign tone="bad" /> </>}{e.text}</span>
                <time className="muted" title={when(e.at)}>{ago(e.at)}</time>
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </>
  )
}
