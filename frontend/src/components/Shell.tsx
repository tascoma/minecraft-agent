import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import type { Status } from '../api/client'
import { Brand } from './Brand'
import { Icon } from './Icon'
import { Pill } from './ui'

const CLOSED_KEY = 'minecraft.sidebarClosed'

const pages = [['now', 'Now'], ['performance', 'Performance'], ['world', 'World'], ['logs', 'Logs']] as const
export type Page = (typeof pages)[number][0]

const states = {
  online: <Pill tone="good">Online</Pill>,
  connecting: <Pill tone="low">Connecting</Pill>,
  offline: <Pill tone="idle">Offline</Pill>,
}

/** The open page, kept in the address (#logs) so a reload or bookmark comes back to it. */
function usePage() {
  const read = () => pages.find(([id]) => `#${id}` === window.location.hash) ?? pages[0]
  const [page, setPage] = useState(read)
  useEffect(() => {
    const update = () => setPage(read())
    window.addEventListener('hashchange', update)
    return () => window.removeEventListener('hashchange', update)
  }, [])
  return page
}

interface ShellProps {
  /** The bot's name in the game, once it has reported. */
  botName?: string
  /** Leave out while it isn't known. */
  state?: Status['state']
  /** The world that is shown, and every world there is to choose from. */
  world: string
  worlds: string[]
  onWorld: (world: string) => void
  children: (page: Page) => ReactNode
}

/** The side menu and the header, around every page. On a small screen the menu slides in. */
export function Shell({ botName, state, world, worlds, onWorld, children }: ShellProps) {
  const [page, title] = usePage()
  const [closed, setClosed] = useState(() => localStorage.getItem(CLOSED_KEY) === 'true')
  const [menuOpen, setMenuOpen] = useState(false) // only on a small screen
  const menu = useRef<HTMLElement>(null)
  const menuButton = useRef<HTMLButtonElement>(null)
  const scroller = useRef<HTMLDivElement>(null)

  // Every page starts at the top, and the arrow keys scroll it straight away.
  useEffect(() => {
    if (!scroller.current) return
    scroller.current.scrollTop = 0
    scroller.current.focus({ preventScroll: true })
  }, [page])

  useEffect(() => {
    if (!menuOpen) return
    menu.current?.querySelector<HTMLElement>('[aria-current]')?.focus()
    function handleKeyDown(e: KeyboardEvent) {
      if (e.key !== 'Escape') return
      setMenuOpen(false)
      menuButton.current?.focus()
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [menuOpen])

  function toggleSidebar() {
    localStorage.setItem(CLOSED_KEY, String(!closed))
    setClosed(!closed)
  }

  const sidebarLabel = closed ? 'Open sidebar' : 'Close sidebar'

  return (
    <div className={`shell${closed ? ' closed' : ''}`}>
      <aside id="menu" ref={menu} className={`sidebar${menuOpen ? ' open' : ''}`}>
        <Brand />
        <nav className="nav" aria-label="Main">
          {pages.map(([id, name]) => (
            <a key={id} href={`#${id}`} aria-current={id === page ? 'page' : undefined} onClick={() => setMenuOpen(false)}>
              <Icon name={id} size={18} />
              {name}
            </a>
          ))}
        </nav>
      </aside>
      {menuOpen && <div className="backdrop" onClick={() => setMenuOpen(false)} />}

      <div className="content">
        <header className="topbar">
          <button
            ref={menuButton}
            type="button"
            className="icon menu-button"
            aria-label="Menu"
            aria-expanded={menuOpen}
            aria-controls="menu"
            onClick={() => setMenuOpen(!menuOpen)}
          >
            <Icon name="menu" size={20} />
          </button>
          <button
            type="button"
            className="icon sidebar-button"
            aria-label={sidebarLabel}
            title={sidebarLabel}
            aria-expanded={!closed}
            aria-controls="menu"
            onClick={toggleSidebar}
          >
            <Icon name="sidebar" size={18} />
          </button>
          <div className="where">
            {worlds.length > 1 ? (
              <>
                <select className="world" aria-label="World" value={world} onChange={(e) => onWorld(e.target.value)}>
                  {worlds.map((id) => <option key={id} value={id}>{id || 'no id'}</option>)}
                </select>
                <span className="muted" aria-hidden="true">/</span>
              </>
            ) : (
              world && (
                <>
                  <span className="where-context">{world}</span>
                  <span className="where-context" aria-hidden="true">/</span>
                </>
              )
            )}
            <strong>{title}</strong>
          </div>
          {botName && <span className="bot-name">{botName}</span>}
          {state && states[state]}
        </header>
        <div className="scroller" ref={scroller} tabIndex={-1}>
          <main>
            <h1>{title}</h1>
            {children(page)}
          </main>
        </div>
      </div>
    </div>
  )
}
