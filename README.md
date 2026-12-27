# minecraft-agent

A Claude-powered companion that joins your Minecraft world and plays with you.

```
You (in Minecraft) ⇄ Minecraft server ⇄ Mineflayer bot (bot/, Node)
                                              ⇅ HTTP
                                       FastAPI + Pydantic AI agent (backend/, Python)
                                              ⇅
                              Pydantic AI Gateway ⇄ Claude
```

- **`bot/`**: a [Mineflayer](https://github.com/PrismarineJS/mineflayer) bot. It sends your chat (plus a snapshot of its health, inventory and surroundings) to the backend, says the reply, and carries out the agent's actions as jobs (gathering, crafting, farming, building, storage). Reflexes like following, eating, fighting and backing off from mobs run here with no tokens.
- **`backend/`**: FastAPI app with the Pydantic AI agent (`app/agents/agent.py`), its tools (`app/tools/`), a `POST /chat` endpoint, and per-world memory (saved places, chest contents, notes, a journal) in Postgres. Its skills live in `app/skills/`: `SKILL.md` files the agent loads only when it needs them (for example `survive-first-night`). Every model call goes through [Pydantic AI Gateway](https://pydantic.dev/docs/ai/overview/gateway/); the model is chosen in `app/agents/models.py`. With a Logfire token, agent runs are traced in [Pydantic Logfire](https://pydantic.dev/logfire). The Python project (`pyproject.toml`, `uv.lock`) and `.env` live here too.
- **`frontend/`**: a dashboard (React, Vite) to watch it all: health, inventory, current and queued tasks, costs and response times, chests and the journal, and the logs. Read-only.
- **`docs/`**: [architecture](docs/architecture.md) (how it fits together), the [survival functionality plan](docs/plans/archive/survival-functionality-plan.md) (archived: what was planned and built), the [optimization plan](docs/plans/archive/optimization-plan.md) (archived: how it got cheaper and quicker, with the measurements) and a [glossary](docs/glossary.md).

Requires **Minecraft Java Edition**. Mineflayer does not support Bedrock.

## Setup

You need [uv](https://docs.astral.sh/uv/), Node.js and PostgreSQL (`brew install postgresql@18 && brew services start postgresql@18`).

```sh
createdb minecraft_agent
cd backend
cp .env.example .env        # then set PYDANTIC_AI_GATEWAY_API_KEY (the bot reads this file too)
uv sync                     # Python deps
uv run alembic upgrade head # database tables; run again after pulling changes
cd ../bot && npm install    # Node deps
cd ../frontend && npm install
```

Coming from a version that kept its memory in `backend/data/`? Run `uv run python scripts/import-json-data.py` in `backend/` once to copy it into the database. It leaves the files alone; delete `backend/data/` when you're happy with the result.

## Run

1. Open a Java Edition world to LAN (Esc → Open to LAN) or start a local server in offline mode. Set `MC_HOST` / `MC_PORT` in `backend/.env` to match. Open to LAN picks a random port and shows it in chat.
2. Start the backend:
   ```sh
   cd backend
   uv run python -m app.main
   ```
3. Start the bot in another terminal:
   ```sh
   cd bot
   npm start
   ```
4. Type in Minecraft chat. The bot replies.
5. To watch it, start the dashboard and open http://localhost:5173:
   ```sh
   cd frontend
   npm run dev
   ```

Each world keeps its own saved places, chest contents and chat memory. The bot tells worlds apart by their seed, so reopening a world on a new LAN port is still the same world; the id is logged on join (`world: seed-…`). Two worlds with the same seed share data unless you name them with `MC_WORLD` in `backend/.env`.

Claude costs are capped at `BUDGET_DOLLARS_PER_HOUR` in `backend/.env` (default $0.50). Past it, the bot stops asking Claude for the rest of that hour but still follows, stays, comes when called, fights and eats. Prompt caching keeps a message that reaches Claude to about three hundredths of a cent (the first one after an hour of quiet, with the cache cold, about two tenths); exact commands ("stop", "follow me", "come here") and small talk ("lol", "thanks") never reach Claude and cost nothing. Ask the bot "how much have you spent?" to see what it has cost in the last hour. `EFFORT=low` in `backend/.env` trims about a quarter more. `REACT_TO_EVENTS=true` lets the bot's agent speak up by itself when a job fails or the bot dies (off by default, since each reaction costs a little).

Teleporting (`"tp to me"`) needs commands allowed: choose **Allow Cheats: ON** when you open the world to LAN.

## What you can ask

Talk to it in plain chat; these are examples, not fixed commands.

| | |
|---|---|
| Moving | "follow me", "stay here", "come here", "go to 100 64 -200", "remember this as home", "go home", "tp to me" |
| Looking | "what do you have?", "what's around?", "where are we?", "where's my iron?" |
| Gathering and making | "get 20 cobblestone", "make a stone pickaxe", "make 8 torches", "give me the logs" |
| Fighting | "kill that zombie", "guard this spot", "guard home" (it fights back and defends you by itself) |
| Food and farming | "hunt 2 cows", "make cooked beef", "harvest the wheat", "plant 16 wheat", "breed the cows", "catch 5 fish", "shear the sheep" |
| Building | "build a shelter", "build a hut out of wood at home", "put a chest here", "light up the area", "bridge 10 blocks east", "pillar up 5" |
| Storage | "put everything away", "put away the cobblestone", "grab 10 iron", "check the chests", "sort the chests" |
| Progression | "get me full iron gear", "go mining for diamonds", "build a nether portal", "go through the portal", "hunt 6 blazes", "throw an eye of ender", "what does the villager sell?", "buy bread from the villager" |
| Exploring | "explore 100 blocks north", "go see what's east", "pick up the items around you" |
| Memory | "remember that the mine floods", "forget about the mine", "what did you do earlier?", "did the sticks work out?" |
| Stopping | "stop": any new request also replaces the current job (several things asked for at once run one after another) |

By itself, with no tokens, it follows you, eats, wears the best armor it has, backs off when badly hurt, gets out of lava and water, sleeps when you sleep, fights mobs that attack you or it, backs away from creepers, raises a shield at arrows, and takes a full inventory to a chest at a saved place, and follows you through Nether portals. It also warns you about creepers sneaking up on you, thunderstorms and low health, and points out diamonds in view. After a fight it picks up what the mob dropped, and it makes a new tool before the old one breaks mid-job.

## Test

```sh
cd backend && uv run pytest    # needs Postgres; uses its own minecraft_agent_test database
                               # backend: tools, places, chests, memory, errors, status text
cd bot && npm test             # bot: movement rules, digging targets, jobs, crafting planner, combat and bow aim,
                               #      farming, building blueprints, storage
cd frontend && npm run build && npm run lint
```

In-game checks drive a second player, **ClaudeTester**, through real situations and print PASS or FAIL. They need the backend and bot running and a world with **cheats on**. They change the world, so a test world is safest, but they're written to clean up after themselves:

- They set the time to day, give the bot items, summon mobs, and the survival check kills the bot once.
- Every mob they summon is tagged, and only tagged mobs are ever killed.
- The gathering and crafting checks really chop trees and mine near the bot, and that isn't put back.
- The farming, building and storage checks work on a patch of open grass near the bot (levelling it if needed), record every block there first, and put each one back exactly at the end.
- Tools and armor they give are taken back; stackable items (blocks, arrows, food) stay with the bot, since `/clear` can't tell them from the bot's own.
- The checks stop the bot following you first, and the combat check costs you half a heart if you're standing near the bot.

```sh
cd bot
npm run check:survival     # commands ignored, armor, backing off, death and item recovery
npm run check:gathering    # logs, pickaxe needed, progress, stop, giving items
npm run check:crafting     # stone pickaxe from nothing, torches, iron ingots with a furnace
npm run check:combat       # fights back, defends you, creepers, kills on request, spares villagers, bow, shield, guarding
npm run check:farming      # hunt, cook, breed, shear, harvest and replant, plant by water, fish
npm run check:building     # chest, shelter with door, torches, pillar, bridge
npm run check:storage      # look in, find, sort, put away, take out, forget broken chests
npm run check:progression  # two jobs in turn, Nether portal built and lit, eye of ender, villager trades
npm run check:companion    # notes, the journal of finished jobs, creeper and diamond tips (needs you near the bot)
npm run check:extras       # worn pickaxe replaced, drops picked up after a kill and on request, exploring
```

## Roadmap

The full list is in [docs/plans/archive/survival-functionality-plan.md](docs/plans/archive/survival-functionality-plan.md).

- [x] Chat buddy: joins the world and talks through the agent, with errors shown in chat
- [x] World awareness: health, inventory, nearby blocks and mobs, time of day passed to the agent (Phase 1)
- [x] Movement: follow, stay, come here, go to coordinates, named places, doors, teleport (Phase 2)
- [x] Staying alive: eat, wear armor, back off when hurt, sleep, get items back after dying (Phase 3)
- [x] Gathering: chop trees, mine stone and ores, dig sand and dirt, hand items over, never near your base (Phase 4)
- [x] Crafting and smelting: "make a stone pickaxe" from nothing, torches, iron ingots; gathers what's missing (Phase 5)
- [x] Combat: fight back, defend you, back away from creepers, attack on request, never hit players, villagers or pets; guard a place, shoot with a bow, block arrows with a shield (Phase 6)
- [x] Food and farming: hunt, cook, harvest and replant, plant a field by water, breed, fish, shear (Phase 7)
- [x] Building: place blocks, light an area, emergency shelter or hut with a door, bridge, pillar up (Phase 8)
- [x] Base and storage: put away, take out, remember and sort chests, drop off a full inventory at the base (Phase 9)
- [x] Progression: several jobs per request, mining trips for diamonds and ores, Nether portals (and following you through), blazes and endermen, eyes of ender, villager trading (Phase 10)
- [x] Being a good companion: remembers notes and what happened across sessions, tips (creepers by you, diamonds in view, storms), a spending limit per hour (Phase 11)
