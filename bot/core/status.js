// Tells the backend how the bot is doing every couple of seconds, for the dashboard. Unlike the
// snapshot sent with a chat (state.js) it never scans blocks, so it is cheap enough to send often.
import { currentFight } from '../reflexes/combat.js'
import { describeFetchError, postStatus } from './backend.js'
import { log } from './log.js'
import { nearbyEntities, point, round1 } from './state.js'
import { currentTask, queuedTasks } from './tasks.js'
import { timed } from './perf.js'
import { currentWorldId } from './world.js'

const reportEveryMs = 2000
const equipmentSlots = ['head', 'torso', 'legs', 'feet', 'off-hand']

function stack(item) {
  const max = item.maxDurability
  return { name: item.name, count: item.count, durability: max ? 1 - (item.durabilityUsed ?? 0) / max : null }
}

/** The bot's state while it is in a world. */
export function playerStatus(bot, { following = null } = {}) {
  const task = currentTask()
  const equipment = {}
  for (const slot of equipmentSlots) {
    const item = bot.inventory.slots[bot.getEquipmentDestSlot(slot)]
    if (item) equipment[slot] = stack(item)
  }
  return {
    health: round1(bot.health),
    food: bot.food,
    level: bot.experience?.level ?? 0,
    position: point(bot.entity.position),
    dimension: bot.game.dimension,
    time_of_day: bot.time.timeOfDay,
    raining: Boolean(bot.isRaining),
    thundering: bot.thunderState > 0,
    held_item: bot.heldItem?.name ?? null,
    equipment,
    inventory: bot.inventory.items().map(stack),
    free_slots: bot.inventory.emptySlotCount(),
    nearby_entities: nearbyEntities(bot),
    players: Object.keys(bot.players).filter((name) => name !== bot.username),
    following,
    fighting: currentFight(),
    task: task && { description: task.description, progress: task.progress, started_at: task.startedAt / 1000 },
    queue: queuedTasks(),
  }
}

/**
 * Report every 2 seconds, in a world or not. `current()` gives { bot, inWorld, following }. Never
 * throws, and logs a failure only when it starts, so a stopped backend doesn't fill the log.
 */
export function startStatusReports({ username, server, current }, { send = postStatus, everyMs = reportEveryMs, warn = (message) => log('WARN', message) } = {}) {
  let sending = false
  let failing = false
  const build = timed('status', () => {
    const { bot, inWorld, following } = current()
    return { username, server, world_id: currentWorldId(), player: inWorld ? playerStatus(bot, { following }) : null }
  })
  const timer = setInterval(async () => {
    if (sending) return // the last one is still on its way
    sending = true
    try {
      await send(build())
      failing = false
    } catch (err) {
      if (!failing) warn(`couldn't report status to the backend (${describeFetchError(err)}); trying on`)
      failing = true
    } finally {
      sending = false
    }
  }, everyMs)
  timer.unref()
  return () => clearInterval(timer)
}
