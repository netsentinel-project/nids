import {
  ArrowLeft,
  ArrowsClockwise,
  ClockCounterClockwise,
  Desktop,
  List,
  Moon,
  Scan,
  ShieldCheck,
  Sun,
  Warning,
  X,
} from '@phosphor-icons/react'
import { useEffect, useState } from 'react'
import { Link, Outlet, useLocation } from 'react-router-dom'
import { useApiStatus, type ApiContextState } from '../hooks/useApiStatus'
import { useTheme } from '../hooks/useTheme'
import type { ApiStatus, ThemePreference } from '../types'
import { SegmentedControl, type SegmentedOption } from './ui/SegmentedControl'

const THEME_OPTIONS: Array<SegmentedOption<ThemePreference>> = [
  { value: 'dark', label: 'Dark theme', icon: <Moon size={22} weight="regular" /> },
  { value: 'light', label: 'Light theme', icon: <Sun size={22} weight="regular" /> },
  { value: 'system', label: 'System theme', icon: <Desktop size={22} weight="regular" /> },
]

const STATUS_META: Record<ApiStatus, { label: string; dotClass: string; textClass: string }> = {
  checking: {
    label: 'Checking API…',
    dotClass: 'bg-accent animate-pulse',
    textClass: 'text-muted',
  },
  waking: {
    label: 'Waking engine…',
    dotClass: 'bg-accent animate-pulse',
    textClass: 'text-accent',
  },
  online: {
    label: 'Engine online',
    dotClass: 'bg-benign',
    textClass: 'text-benign',
  },
  unreachable: {
    label: 'Engine offline',
    dotClass: 'bg-anomaly',
    textClass: 'text-anomaly',
  },
}

export function Layout() {
  const location = useLocation()
  const api = useApiStatus()
  const { preference, setPreference } = useTheme()
  const [drawerOpen, setDrawerOpen] = useState(false)

  const isNewActive = location.pathname === '/'
  const isResultsRoute = location.pathname.startsWith('/results/')
  const isHistoryActive = location.pathname === '/history' || isResultsRoute

  useEffect(() => {
    setDrawerOpen(false)
  }, [location.pathname])

  useEffect(() => {
    if (!drawerOpen) return
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setDrawerOpen(false)
      }
    }
    const prevOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    window.addEventListener('keydown', handleKeyDown)
    return () => {
      document.body.style.overflow = prevOverflow
      window.removeEventListener('keydown', handleKeyDown)
    }
  }, [drawerOpen])

  const statusMeta = STATUS_META[api.status]

  const sidebarContent = (isMobileDrawer: boolean) => (
    <div className="flex h-full flex-col justify-between p-6">
      <div className="space-y-8">
        {/* Brand */}
        <div className="flex items-start justify-between gap-3">
          <Link
            to="/"
            className="focus-ring group flex items-start gap-3 rounded-none"
          >
            <span
              aria-hidden="true"
              className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center border border-accent/45 bg-[var(--nids-accent-tint)] text-accent transition-colors group-hover:border-accent"
            >
              <ShieldCheck size={20} weight="duotone" />
            </span>
            <span className="min-w-0">
              <span className="block font-brand text-[11px] leading-[1.45] tracking-[0.08em] text-text uppercase">
                Network Intrusion Detection
              </span>
              <span className="mt-1 block font-mono text-[10px] tracking-[0.14em] text-muted uppercase">
                CIC-IDS-2017
              </span>
            </span>
          </Link>

          {isMobileDrawer ? (
            <button
              type="button"
              onClick={() => setDrawerOpen(false)}
              aria-label="Close navigation menu"
              className="focus-ring flex min-h-[44px] min-w-[44px] shrink-0 cursor-pointer items-center justify-center border border-border bg-surface text-muted hover:border-border-strong hover:text-text"
            >
              <X size={20} weight="regular" />
            </button>
          ) : null}
        </div>

        {/* Navigation */}
        <nav aria-label="Primary navigation" className="space-y-3">
          {isResultsRoute ? (
            <Link
              to="/history"
              className="focus-ring mb-4 flex min-h-[48px] items-center gap-3 border border-border bg-surface px-5 py-3 font-heading text-sm font-semibold text-text transition-colors hover:border-accent hover:text-accent"
            >
              <ArrowLeft size={18} weight="regular" aria-hidden="true" />
              <span>Back to History</span>
            </Link>
          ) : null}

          <Link
            to="/"
            aria-current={isNewActive ? 'page' : undefined}
            className={`focus-ring flex min-h-[54px] items-center gap-3.5 border px-5 py-3.5 font-heading text-base font-semibold transition-colors ${
              isNewActive
                ? 'border-accent bg-accent text-accent-contrast'
                : 'border-transparent text-muted hover:border-border hover:bg-surface hover:text-text'
            }`}
          >
            <Scan
              size={22}
              weight="regular"
              className={isNewActive ? 'text-accent-contrast' : 'text-muted'}
              aria-hidden="true"
            />
            <span>New</span>
          </Link>

          <Link
            to="/history"
            aria-current={isHistoryActive ? 'page' : undefined}
            className={`focus-ring flex min-h-[54px] items-center gap-3.5 border px-5 py-3.5 font-heading text-base font-semibold transition-colors ${
              isHistoryActive
                ? 'border-accent bg-accent text-accent-contrast'
                : 'border-transparent text-muted hover:border-border hover:bg-surface hover:text-text'
            }`}
          >
            <ClockCounterClockwise
              size={22}
              weight="regular"
              className={isHistoryActive ? 'text-accent-contrast' : 'text-muted'}
              aria-hidden="true"
            />
            <span>History</span>
          </Link>
        </nav>
      </div>

      {/* Footer: API Status + Theme */}
      <div className="space-y-5 pt-6 border-t border-border">
        <div className="border border-border bg-surface p-3.5 space-y-2.5">
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-2 font-mono text-xs">
              <span
                aria-hidden="true"
                className={`h-2 w-2 shrink-0 ${statusMeta.dotClass}`}
              />
              <span className={statusMeta.textClass}>{statusMeta.label}</span>
            </span>

            {api.status === 'unreachable' ? (
              <button
                type="button"
                onClick={api.retry}
                aria-label="Retry API connection"
                className="focus-ring inline-flex min-h-[44px] cursor-pointer items-center gap-1.5 border border-border px-3 py-1 font-mono text-[11px] text-text hover:border-accent hover:text-accent"
              >
                <ArrowsClockwise size={12} weight="regular" aria-hidden="true" />
                <span>Retry</span>
              </button>
            ) : null}
          </div>

          {api.status === 'online' ? (
            <p className="font-mono text-[11px] text-muted">
              {api.models.length} detector{api.models.length === 1 ? '' : 's'} ready
            </p>
          ) : null}

          {api.isStub ? (
            <p className="flex items-start gap-1.5 border-t border-border pt-2 font-mono text-[11px] text-warning">
              <Warning size={14} weight="regular" className="mt-0.5 shrink-0" aria-hidden="true" />
              <span>Demo mode: stub models</span>
            </p>
          ) : null}
        </div>

        <div className="space-y-2">
          <span className="block font-mono text-[11px] tracking-wider text-muted uppercase">
            Theme
          </span>
          <SegmentedControl
            value={preference}
            options={THEME_OPTIONS}
            onChange={setPreference}
            ariaLabel="Color theme"
            iconOnly
            fullWidth
          />
        </div>
      </div>
    </div>
  )

  return (
    <div className="relative min-h-screen text-text">
      <div className="ambient-canvas" aria-hidden="true" />

      {/* Desktop Fixed Sidebar (>= 1024px) */}
      <aside
        aria-label="Sidebar"
        className="glass !border-0 !shadow-none fixed inset-y-0 left-0 z-30 hidden w-[280px] lg:block"
      >
        {sidebarContent(false)}
      </aside>

      {/* Mobile / Tablet Top Bar (< 1024px) */}
      <header className="glass !border-0 !shadow-none sticky top-0 z-30 flex min-h-[64px] items-center justify-between gap-3 px-4 sm:px-6 lg:hidden">
        <div className="flex items-center gap-3 min-w-0">
          <button
            type="button"
            onClick={() => setDrawerOpen(true)}
            aria-label="Open navigation menu"
            aria-expanded={drawerOpen}
            className="focus-ring flex min-h-[44px] min-w-[44px] shrink-0 cursor-pointer items-center justify-center bg-surface text-text hover:text-accent"
          >
            <List size={22} weight="regular" />
          </button>

          {isResultsRoute ? (
            <Link
              to="/history"
              aria-label="Back to History"
              className="focus-ring inline-flex min-h-[44px] shrink-0 items-center gap-2 border border-border bg-surface px-3 py-2 font-heading text-xs font-semibold text-text hover:border-accent hover:text-accent"
            >
              <ArrowLeft size={16} weight="regular" aria-hidden="true" />
              <span>Back to History</span>
            </Link>
          ) : (
            <Link to="/" className="focus-ring flex items-center gap-2.5 min-w-0">
              <ShieldCheck size={20} weight="duotone" className="shrink-0 text-accent" aria-hidden="true" />
              <span className="truncate font-brand text-[11px] tracking-[0.06em] text-text uppercase">
                Network Intrusion Detection
              </span>
            </Link>
          )}
        </div>

        <span
          className="flex shrink-0 items-center gap-1.5 font-mono text-[11px] text-muted"
          role="status"
          aria-live="polite"
        >
          <span aria-hidden="true" className={`h-2 w-2 ${statusMeta.dotClass}`} />
          <span className="hidden sm:inline">{statusMeta.label}</span>
        </span>
      </header>

      {/* Mobile Glass Drawer with Slide-in / Slide-out Transition */}
      <div
        className={`fixed inset-0 z-50 lg:hidden transition-[visibility] duration-300 motion-reduce:transition-none ${
          drawerOpen ? 'visible pointer-events-auto' : 'invisible pointer-events-none'
        }`}
        role="dialog"
        aria-modal="true"
        aria-hidden={!drawerOpen}
        aria-label="Navigation drawer"
      >
        <div
          aria-hidden="true"
          onClick={() => setDrawerOpen(false)}
          className={`fixed inset-0 bg-black/60 backdrop-blur-xs transition-opacity duration-300 ease-out motion-reduce:transition-none ${
            drawerOpen ? 'opacity-100' : 'opacity-0'
          }`}
        />
        <aside
          className={`glass-strong !border-0 !shadow-none relative z-10 h-full w-[280px] max-w-[85vw] transition-transform duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none ${
            drawerOpen ? 'translate-x-0' : '-translate-x-full'
          }`}
        >
          {sidebarContent(true)}
        </aside>
      </div>

      {/* Main Content */}
      <div className="relative z-10 lg:pl-[280px]">
        <main className="w-full">
          <Outlet context={api satisfies ApiContextState} />
        </main>
      </div>
    </div>
  )
}
