import {
  ArrowRight,
  ClockCounterClockwise,
  Plus,
  ShieldCheck,
  ShieldWarning,
  Trash,
  Trophy,
} from '@phosphor-icons/react'
import { useState, type CSSProperties } from 'react'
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
    <div className="mx-auto w-full max-w-6xl px-5 py-8 sm:px-8 sm:py-10 lg:px-12 lg:py-12">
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
            {runs.map((run, index) => {
              const winner =
                run.models.find((m) => m.id === run.winnerModelId) ?? run.models[0]
              const anomalies = winner ? getFlaggedCount(winner, 'fpr_1pct') : 0
              const ratePct = run.validRows > 0 ? (anomalies / run.validRows) * 100 : 0
              const hasAnomalies = anomalies > 0
              const confirmingThis = confirmDeleteId === run.id

              return (
                <div key={run.id} className="stagger" style={{ '--i': Math.min(index, 8) } as CSSProperties}>
                  <TiltCard className="flex h-full flex-col justify-between">
                    <div className="space-y-6">
                      {/* Prominent Result First */}
                      <div className="space-y-4">
                        <div className="flex items-center justify-between gap-3">
                          <Badge
                            variant={hasAnomalies ? 'anomaly' : 'benign'}
                            icon={
                              hasAnomalies ? (
                                <ShieldWarning size={13} weight="fill" />
                              ) : (
                                <ShieldCheck size={13} weight="fill" />
                              )
                            }
                          >
                            {hasAnomalies ? 'Anomalies detected' : 'Normal traffic'}
                          </Badge>

                          <span className="tabular-mono text-xs font-semibold text-muted">
                            {ratePct.toFixed(1)}% rate
                          </span>
                        </div>

                        <div className="grid grid-cols-2 gap-6">
                          <div>
                            <span
                              className={`block text-4xl font-semibold sm:text-5xl ${
                                hasAnomalies ? 'text-anomaly' : 'text-benign'
                              }`}
                            >
                              <AnimatedNumber value={anomalies} />
                            </span>
                            <span className="mt-1.5 block font-mono text-xs uppercase tracking-wider text-muted">
                              Anomalies (1% FPR)
                            </span>
                          </div>

                          <div>
                            <span className="block text-4xl font-semibold text-text sm:text-5xl">
                              <AnimatedNumber value={run.validRows} />
                            </span>
                            <span className="mt-1.5 block font-mono text-xs uppercase tracking-wider text-muted">
                              Flows analyzed
                            </span>
                          </div>
                        </div>

                        <div
                          aria-hidden="true"
                          className="h-1.5 w-full border border-border bg-surface-strong overflow-hidden"
                        >
                          <div
                            className={`bar-grow h-full ${hasAnomalies ? 'bg-anomaly' : 'bg-benign'}`}
                            style={{
                              width: `${hasAnomalies ? Math.min(100, Math.max(2, ratePct)) : 100}%`,
                            }}
                          />
                        </div>
                      </div>

                      {/* Secondary Source & Model Metadata */}
                      <div className="space-y-2 border-t border-b border-border py-4">
                        <Link
                          to={`/results/${run.id}`}
                          className="focus-ring group block"
                        >
                          <h2 className="truncate font-heading text-lg font-semibold text-text transition-colors group-hover:text-accent">
                            {run.sourceName}
                          </h2>
                        </Link>

                        <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
                          <span className="font-mono text-xs text-muted">
                            {formatRunDate(run.createdAt)}
                          </span>
                          {winner ? (
                            <span className="inline-flex items-center gap-1 font-mono text-xs text-accent">
                              <Trophy size={12} weight="regular" aria-hidden="true" />
                              <span>{formatModelName(winner.id, winner.algorithm)}</span>
                            </span>
                          ) : null}
                          {run.isStub ? <Badge variant="warning">Demo</Badge> : null}
                        </div>
                      </div>

                      {/* Actions */}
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
                </div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}
