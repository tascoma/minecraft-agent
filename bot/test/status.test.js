import assert from 'node:assert/strict'
import { afterEach, describe, it } from 'node:test'
import { playerStatus, startStatusReports } from '../core/status.js'
import { cancelTask, queued, startTask } from '../core/tasks.js'
import { Vec3, registry } from './helpers.js'

const require = (await import('node:module')).createRequire(import.meta.url)
const Item = require('prismarine-item')(registry)
const windows = require('prismarine-windows')(registry)

const item = (name, count = 1) => new Item(registry.itemsByName[name].id, count)
const slots = { head: 5, torso: 6, legs: 7, feet: 8, 'off-hand': 45 }

function fakeBot() {
  const inventory = windows.createWindow(0, 'minecraft:inventory', 'Inventory')
  return {
    username: 'Claude',
    health: 17.46,
    food: 12,
    experience: { level: 3 },
    entity: { position: new Vec3(1.7, 64, -2.2) },
    entities: {},
    players: { Claude: {}, Steve: {} },
    game: { dimension: 'overworld' },
    time: { timeOfDay: 6000 },
    isRaining: false,
    thunderState: 0,
    heldItem: null,
    inventory,
    getEquipmentDestSlot: (slot) => slots[slot],
  }
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms))

describe('status', () => {
  afterEach(() => cancelTask())

  it('has the job, the queue, worn armor and how worn tools are', () => {
    const bot = fakeBot()
    const pickaxe = item('iron_pickaxe')
    pickaxe.durabilityUsed = pickaxe.maxDurability / 2
    bot.inventory.updateSlot(6, item('iron_chestplate'))
    bot.inventory.updateSlot(10, pickaxe)
    bot.inventory.updateSlot(11, item('cobblestone', 64))
    const forever = () => new Promise(() => {})
    startTask('getting 20 iron', forever, { log() {} })
    queued(() => startTask('making 8 torch', forever, { log() {} }))

    const status = playerStatus(bot, { following: 'Steve' })
    assert.equal(status.health, 17.5)
    assert.deepEqual(status.position, { x: 1, y: 64, z: -3 })
    assert.equal(status.equipment.torso.name, 'iron_chestplate')
    assert.deepEqual(status.inventory, [
      { name: 'iron_pickaxe', count: 1, durability: 0.5 },
      { name: 'cobblestone', count: 64, durability: null },
    ])
    assert.equal(status.free_slots, 34)
    assert.deepEqual(status.players, ['Steve'])
    assert.equal(status.task.description, 'getting 20 iron')
    assert.ok(Math.abs(status.task.started_at - Date.now() / 1000) < 1)
    assert.deepEqual(status.queue, ['making 8 torch'])
  })

  it('reports without a player outside a world, and keeps going when a report fails', async () => {
    const sent = []
    const warnings = []
    const stop = startStatusReports(
      { username: 'Claude', server: 'localhost:1', current: () => ({ bot: undefined, inWorld: false, following: null }) },
      { everyMs: 5, warn: (m) => warnings.push(m), send: async (status) => { sent.push(status); if (sent.length <= 2) throw new Error('down') } },
    )
    const keepAlive = setInterval(() => {}, 5) // the reports' own timer doesn't keep the process running
    while (sent.length < 4) await wait(5)
    clearInterval(keepAlive)
    stop()
    assert.equal(warnings.length, 1, 'a repeated failure is logged once')
    assert.equal(sent[0].player, null)
    assert.equal(sent[0].server, 'localhost:1')
  })
})
