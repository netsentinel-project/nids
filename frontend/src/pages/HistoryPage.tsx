import {
  ArrowRight,
  ClockCounterClockwise,
  Plus,
  Trash,
  Trophy,
} from '@phosphor-icons/react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { AnimatedNumber } from '../components/ui/AnimatedNumber'
import { Badge } from '../components/ui/Badge'
import { EmptyState } from '../components/ui/EmptyState'
import { PrimaryButton } from '../components/ui/PrimaryButton'
import { SecondaryButton } from '../components/ui/SecondaryButton'
import { TiltCard } from '../components/ui/TiltCard'
import type { AnalysisRun } from '../types'
import { getFlaggedCount } from '../utils/analysisAdapter'
import { clearHistoryRuns, deleteHistoryRun, loadHistoryRuns } from '../utils/history'
import { formatModelName } from '../utils/winner'

function formatRunDate(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return new Intl.DateTimeFormat('en-US', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date)
}

export function HistoryPage() {
  const navigate = useNavigate()
  const [runs, setRuns] = useState<AnalysisRun[]>(() => loadHistoryRuns())
  const [confirmClearAll, setConfirmClearAll] = useState(false)
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null)

  function handleDelete(id: string) {
    setRuns(deleteHistoryRun(id))
    setConfirmDeleteId(null)
  }

  function handleClearAll() {
    clearHistoryRuns()
    setRuns([])
    setConfirmClearAll(false)
  }

  return (
    <div className="space-y-12">
      <header className="flex flex-col gap-6 border-b border-border pb-8 sm:flex-row sm:items-end sm:justify-between">
        <div className="space-y-2">
          <h1 className="font-heading text-3xl font-semibold tracking-tight text-text sm:text-4xl">
            Analysis history
          </h1>
          <p className="font-mono text-xs text-muted">
            {runs.length === 0
              ? 'No saved runs in this browser'
              : `${runs.length} saved run${runs.length === 1 ? '' : 's'} · stored locally (max 20)`}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {runs.length > 0 ? (
            confirmClearAll ? (
              <div className="flex flex-wrap items-center gap-2 border border-[var(--nids-anomaly-border)] bg-[var(--nids-anomaly-tint)] px-3 py-1.5">
                <span className="font-mono text-xs text-anomaly">Clear all runs?</span>
                <button
                  type="button"
                  onClick={handleClearAll}
                  className="focus-ring min-h-[44px] cursor-pointer border border-[var(--nids-anomaly-border)] bg-anomaly px-3 py-2 font-heading text-xs font-semibold text-white"
                >
                  Confirm
                </button>
                <button
                  type="button"
                  onClick={() => setConfirmClearAll(false)}
                  className="focus-ring min-h-[44px] cursor-pointer border border-border bg-surface px-3 py-2 font-heading text-xs font-medium text-text"
                >
                  Cancel
                </button>
              </div>
            ) : (
              <SecondaryButton
                onClick={() => setConfirmClearAll(true)}
                icon={<Trash size={16} weight="regular" />}
              >
                Clear all
              </SecondaryButton>
            )
          ) : null}

          <PrimaryButton
            onClick={() => navigate('/')}
            icon={<Plus size={16} weight="regular" />}
          >
            New analysis
          </PrimaryButton>
        </div>
      </header>

      {runs.length === 0 ? (
        <EmptyState
          icon={<ClockCounterClockwise size={40} weight="duotone" />}
          title="No analyses recorded yet"
          description="Upload a network flow CSV or run a bundled sample to compare models and save results here."
          action={
            <PrimaryButton
              onClick={() => navigate('/')}
              icon={<Plus size={16} weight="regular" />}
            >
              Start new analysis
            </PrimaryButton>
          }
        />
      ) : (
        <div className="grid gap-6 md:grid-cols-2 lg:gap-8">
          {runs.map((run) => {
            const winner =
              run.models.find((m) => m.id === run.winnerModelId) ?? run.models[0]
            const anomalies = winner ? getFlaggedCount(winner, 'fpr_1pct') : 0
            const confirmingThis = confirmDeleteId === run.id

            return (
              <TiltCard key={run.id} className="flex flex-col justify-between">
                <div className="space-y-6">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0 space-y-2">
                      <div className="flex flex-wrap items-center gap-2">
                        {winner ? (
                          <Badge
                            variant="winner"
                            icon={<Trophy size={12} weight="fill" />}
                          >
                            {formatModelName(winner.id, winner.algorithm)}
                          </Badge>
                        ) : null}
                        {run.isStub ? <Badge variant="warning">Demo</Badge> : null}
                      </div>

                      <Link
                        to={`/results/${run.id}`}
                        className="focus-ring group block"
                      >
                        <h2 className="truncate font-heading text-xl font-semibold text-text transition-colors group-hover:text-accent">
                          {run.sourceName}
                        </h2>
                      </Link>
                      <p className="font-mono text-xs text-muted">
                        {formatRunDate(run.createdAt)}
                      </p>
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-6 border-t border-b border-border py-5">
                    <div>
                      <span className="block font-mono text-[11px] uppercase tracking-wider text-muted">
                        Flows analyzed
                      </span>
                      <span className="mt-1.5 block text-2xl font-semibold text-text">
                        <AnimatedNumber value={run.validRows} />
                      </span>
                    </div>
                    <div>
                      <span className="block font-mono text-[11px] uppercase tracking-wider text-muted">
                        Anomalies (1% FPR)
                      </span>
                      <span
                        className={`mt-1.5 block text-2xl font-semibold ${
                          anomalies > 0 ? 'text-anomaly' : 'text-benign'
                        }`}
                      >
                        <AnimatedNumber value={anomalies} />
                      </span>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <Link
                      to={`/results/${run.id}`}
                      className="focus-ring inline-flex min-h-[44px] items-center gap-2 border border-border bg-surface px-4 py-2 font-heading text-xs font-semibold tracking-wide text-accent transition-colors hover:border-accent"
                    >
                      <span>Open results</span>
                      <ArrowRight size={14} weight="regular" aria-hidden="true" />
                    </Link>

                    {confirmingThis ? (
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => handleDelete(run.id)}
                          className="focus-ring min-h-[44px] cursor-pointer border border-[var(--nids-anomaly-border)] bg-anomaly px-3 py-2 font-heading text-xs font-semibold text-white"
                        >
                          Delete
                        </button>
                        <button
                          type="button"
                          onClick={() => setConfirmDeleteId(null)}
                          className="focus-ring min-h-[44px] cursor-pointer border border-border bg-surface px-3 py-2 font-heading text-xs font-medium text-text"
                        >
                          Cancel
                        </button>
                      </div>
                    ) : (
                      <button
                        type="button"
                        onClick={() => setConfirmDeleteId(run.id)}
                        aria-label={`Delete ${run.sourceName}`}
                        className="focus-ring inline-flex min-h-[44px] cursor-pointer items-center gap-1.5 border border-transparent px-3 py-2 font-mono text-xs text-muted transition-colors hover:border-[var(--nids-anomaly-border)] hover:text-anomaly"
                      >
                        <Trash size={15} weight="regular" aria-hidden="true" />
                        <span>Delete</span>
                      </button>
                    )}
                  </div>
                </div>
              </TiltCard>
            )
          })}
        </div>
      )}
    </div>
  )
}
