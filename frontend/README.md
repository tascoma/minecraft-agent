# Dashboard

Watches the bot through the backend's read-only `/api` routes. See the [main README](../README.md) for setup.

```sh
npm run dev      # http://localhost:5173, passes /api on to http://127.0.0.1:8000 (or BACKEND_URL)
npm run build    # typecheck and build
npm run lint
```

- **Now**: health, food, position, current and queued tasks, inventory, what's nearby, recent activity
- **Performance**: cost, response times, tools and every message handled; the bot's event loop lag and memory
- **World**: chests (with item search), saved places, notes and the journal
- **Logs**: `agent.log` and `bot.log` together, newest first

The folders in `src/` are the same as in the other home apps. The brand guide for look, layout and folders is the ["Home apps design system"](https://claude.ai/artifact/DTBzbZxptsStBzUERtk3Up).
