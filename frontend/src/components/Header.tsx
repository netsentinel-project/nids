import type { ApiStatus } from '../types'

interface HeaderProps {
  status: ApiStatus
  stub: boolean
  onRetryHealth: () => void
}

export function Header({ status, stub, onRetryHealth }: HeaderProps) {
  const statusConfig: Record<
    ApiStatus,
    { label: string; dotClass: string; badgeClass: string }
  > = {
    checking: {
      label: 'Checking API…',
      dotClass: 'bg-slate-400 animate-pulse',
      badgeClass: 'border-slate-200 bg-slate-100 text-slate-700',
    },
    waking: {
      label: 'Waking up the server…',
      dotClass: 'bg-slate-400 animate-pulse',
      badgeClass: 'border-slate-200 bg-slate-100 text-slate-700',
    },
    online: {
      label: 'API online',
      dotClass: 'bg-emerald-500',
      badgeClass: 'border-emerald-200 bg-emerald-50 text-emerald-800',
    },
    unreachable: {
      label: 'API unreachable',
      dotClass: 'bg-rose-500',
      badgeClass: 'border-rose-200 bg-rose-50 text-rose-800',
    },
  }

  const current = statusConfig[status]

  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0">
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">
              Network Intrusion Detection
            </h1>
            <p className="mt-1 text-sm text-slate-600 sm:text-base">
              Models trained on normal traffic only. Anything unusual gets a high score.
            </p>
          </div>

          <div className="flex shrink-0 items-center gap-2 self-start">
            <span
              role="status"
              aria-live="polite"
              className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium ${current.badgeClass}`}
            >
              <span className={`h-2 w-2 rounded-full ${current.dotClass}`} aria-hidden="true" />
              <span>{current.label}</span>
            </span>
            {status === 'unreachable' ? (
              <button
                type="button"
                onClick={onRetryHealth}
                className="rounded-full border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 transition hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
              >
                Retry
              </button>
            ) : null}
          </div>
        </div>

        {stub ? (
          <div
            role="note"
            className="mt-4 flex items-center gap-2.5 rounded-lg border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-sm text-amber-900"
          >
            <svg
              className="h-4 w-4 shrink-0 text-amber-600"
              viewBox="0 0 20 20"
              fill="currentColor"
              aria-hidden="true"
            >
              <path
                fillRule="evenodd"
                d="M8.485 2.495c.673-1.167 2.357-1.167 3.03 0l6.28 10.875c.673 1.167-.17 2.625-1.516 2.625H3.72c-1.347 0-2.189-1.458-1.515-2.625L8.485 2.495ZM10 5a.75.75 0 0 1 .75.75v3.5a.75.75 0 0 1-1.5 0v-3.5A.75.75 0 0 1 10 5Zm0 9a1 1 0 1 0 0-2 1 1 0 0 0 0 2Z"
                clipRule="evenodd"
              />
            </svg>
            <span>Demo mode: placeholder models, not real detections.</span>
          </div>
        ) : null}
      </div>
    </header>
  )
}
