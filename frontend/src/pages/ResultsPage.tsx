import {
  ArrowDown,
  ArrowLeft,
  ArrowUp,
  CaretLeft,
  CaretRight,
  Gauge,
  Plus,
  Rows,
  ShieldCheck,
  ShieldWarning,
  Timer,
  Trophy,
  WarningCircle,
} from '@phosphor-icons/react'
import { useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Alert } from '../components/ui/Alert'
import { AnimatedNumber } from '../components/ui/AnimatedNumber'
import { Badge } from '../components/ui/Badge'
import { EmptyState } from '../components/ui/EmptyState'
import { PrimaryButton } from '../components/ui/PrimaryButton'
import { SegmentedControl, type SegmentedOption } from '../components/ui/SegmentedControl'
import { TiltCard } from '../components/ui/TiltCard'
import { TABLE_PAGE_SIZE } from '../constants'
import type { SensitivityKey } from '../types'
import {
  getAgreementPct,
  getEstimatedLatencyMs,
  getFlaggedCount,
} from '../utils/analysisAdapter'
import { getHistoryRunById } from '../utils/history'
import { formatModelName } from '../utils/winner'

type FlowFilter = 'all' | 'anomalies'
type FlowSort = 'score_desc' | 'score_asc' | 'row_asc'

const SENSITIVITY_OPTIONS: Array<SegmentedOption<SensitivityKey>> = [
  { value: 'fpr_1pct', label: '1% FPR' },
  { value: 'fpr_0_1pct', label: '0.1% FPR' },
]

const FILTER_OPTIONS: Array<SegmentedOption<FlowFilter>> = [
  { value: 'all', label: 'All' },
  { value: 'anomalies', label: 'Anomalies' },
]

function formatTimestamp(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return new Intl.DateTimeFormat('en-US', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date)
}

export function ResultsPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()

  const run = useMemo(() => (id ? getHistoryRunById(id) : null), [id])

  const [sensitivity, setSensitivity] = useState<SensitivityKey>('fpr_1pct')
  const [filter, setFilter] = useState<FlowFilter>('all')
  const [sort, setSort] = useState<FlowSort>('score_desc')
  const [page, setPage] = useState(1)

  const winnerModel = useMemo(() => {
    if (!run) return undefined
    return run.models.find((m) => m.id === run.winnerModelId) ?? run.models[0]
  }, [run])

  const otherModels = useMemo(() => {
    if (!run || !winnerModel) return []
    return run.models.filter((m) => m.id !== winnerModel.id)
  }, [run, winnerModel])

  const filteredSortedFlows = useMemo(() => {
    if (!run || !winnerModel) return []
    const winnerId = winnerModel.id

    const filtered =
      filter === 'anomalies'
        ? run.flows.filter((flow) => (flow.flags[sensitivity]?.[winnerId] ?? 0) === 1)
        : run.flows

    const copy = [...filtered]
    copy.sort((a, b) => {
      if (sort === 'row_asc') return a.csvRow - b.csvRow
      const scoreA = a.scores[winnerId] ?? a.winnerScore
      const scoreB = b.scores[winnerId] ?? b.winnerScore
      return sort === 'score_asc' ? scoreA - scoreB : scoreB - scoreA
    })
    return copy
  }, [filter, run, sensitivity, sort, winnerModel])

  const totalPages = Math.max(1, Math.ceil(filteredSortedFlows.length / TABLE_PAGE_SIZE))
  const safePage = Math.min(page, totalPages)
  const pageFlows = useMemo(() => {
    const start = (safePage - 1) * TABLE_PAGE_SIZE
    return filteredSortedFlows.slice(start, start + TABLE_PAGE_SIZE)
  }, [filteredSortedFlows, safePage])

  if (!run || !winnerModel) {
    return (
      <div className="mx-auto w-full max-w-6xl px-5 py-8 sm:px-8 sm:py-10 lg:px-12 lg:py-12">
        <div className="mx-auto max-w-2xl py-12">
          <EmptyState
            icon={<WarningCircle size={40} weight="duotone" />}
            title="Analysis run not found"
            description="This result ID does not exist in local browser history or was removed."
            action={
              <div className="flex flex-wrap justify-center gap-3">
                <PrimaryButton
                  onClick={() => navigate('/')}
                  icon={<Plus size={16} weight="regular" />}
                >
                  New analysis
                </PrimaryButton>
              </div>
            }
          />
        </div>
      </div>
    )
  }

  const winnerFlagged = getFlaggedCount(winnerModel, sensitivity)
  const hasAnomalies = winnerFlagged > 0
  const winnerRatePct = run.validRows > 0 ? (winnerFlagged / run.validRows) * 100 : 0
  const winnerEstLatency = getEstimatedLatencyMs(winnerModel, run.validRows)
  const winnerLatencyMs = winnerEstLatency ?? run.requestLatencyMs
  const winnerLatencyDecimals = winnerEstLatency !== null && winnerEstLatency < 10 ? 1 : 0
  const fprLabel = sensitivity === 'fpr_1pct' ? '1% FPR' : '0.1% FPR'

  return (
    <div>
      {/* First Element: Flush Edge-to-Edge Solid Verdict Banner + Compact Stats List */}
      <section
        aria-labelledby="result-heading"
        className={`w-full ${
          hasAnomalies
            ? 'bg-solid-danger-bg text-solid-danger-fg'
            : 'bg-solid-success-bg text-solid-success-fg'
        }`}
      >
        <div className="mx-auto w-full max-w-6xl px-5 py-6 sm:px-8 sm:py-7 lg:px-12">
          <div className="flex flex-col gap-6 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-start gap-4 sm:items-center">
              <span
                aria-hidden="true"
                className="flex h-14 w-14 shrink-0 items-center justify-center border border-current/30 bg-black/10"
              >
                {hasAnomalies ? (
                  <ShieldWarning size={36} weight="duotone" />
                ) : (
                  <ShieldCheck size={36} weight="duotone" />
                )}
              </span>

              <div className="space-y-1">
                <span className="block font-mono text-xs font-semibold uppercase tracking-[0.14em] opacity-90">
                  {hasAnomalies ? 'Detection verdict · Threat alert' : 'Detection verdict · Clean'}
                </span>
                <h1
                  id="result-heading"
                  className="font-heading text-2xl font-bold tracking-tight sm:text-4xl"
                >
                  {hasAnomalies
                    ? `${winnerFlagged.toLocaleString()} ${winnerFlagged === 1 ? 'anomaly' : 'anomalies'} detected`
                    : 'No anomalies detected'}
                </h1>
                <p className="font-mono text-xs opacity-90">
                  {run.sourceName} · {fprLabel} threshold ({winnerModel.thresholds[sensitivity].toFixed(3)})
                </p>
              </div>
            </div>

            <div className="border-t border-current/25 pt-4 sm:border-t-0 sm:border-l sm:pt-0 sm:pl-8 sm:text-right">
              <span className="block font-mono text-xs uppercase tracking-wider opacity-85">
                Anomaly rate
              </span>
              <span className="mt-1 block text-4xl font-bold sm:text-5xl">
                <AnimatedNumber value={winnerRatePct} decimals={1} suffix="%" />
              </span>
            </div>
          </div>

          {/* Compact Stats List inside Top Result Card */}
          <ul className="mt-5 flex flex-wrap items-center gap-x-6 gap-y-2 border-t border-current/20 pt-4 font-mono text-xs">
            <li className="inline-flex items-center gap-1.5">
              {hasAnomalies ? (
                <ShieldWarning size={14} weight="regular" aria-hidden="true" />
              ) : (
                <ShieldCheck size={14} weight="regular" aria-hidden="true" />
              )}
              <span className="opacity-85">Anomalies:</span>
              <span className="font-semibold">
                <AnimatedNumber value={winnerFlagged} />
              </span>
            </li>

            <li className="inline-flex items-center gap-1.5">
              <Gauge size={14} weight="regular" aria-hidden="true" />
              <span className="opacity-85">Rate:</span>
              <span className="font-semibold">
                <AnimatedNumber value={winnerRatePct} decimals={1} suffix="%" />
              </span>
            </li>

            <li className="inline-flex items-center gap-1.5">
              <Rows size={14} weight="regular" aria-hidden="true" />
              <span className="opacity-85">Flows:</span>
              <span className="font-semibold">
                <AnimatedNumber value={run.validRows} />
              </span>
            </li>

            <li className="inline-flex items-center gap-1.5">
              <Timer size={14} weight="regular" aria-hidden="true" />
              <span className="opacity-85">
                {winnerEstLatency !== null ? 'Est. latency:' : 'Latency:'}
              </span>
              <span className="font-semibold">
                <AnimatedNumber
                  value={winnerLatencyMs}
                  decimals={winnerLatencyDecimals}
                  suffix=" ms"
                />
              </span>
            </li>
          </ul>
        </div>
      </section>

      {/* Padded Main Body */}
      <div className="mx-auto w-full max-w-6xl space-y-16 px-5 py-8 sm:px-8 sm:py-10 lg:px-12 lg:py-12">
        {/* Controls & Run Metadata */}
        <header className="space-y-6 border-b border-border pb-8">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <Link
              to="/history"
              className="focus-ring inline-flex min-h-[44px] items-center gap-2 border border-border bg-surface px-3.5 py-2 font-heading text-sm font-medium text-muted transition-colors hover:border-border-strong hover:text-text"
            >
              <ArrowLeft size={16} weight="regular" aria-hidden="true" />
              <span>Back to History</span>
            </Link>

            <div className="flex flex-wrap items-center gap-4">
              <SegmentedControl
                value={sensitivity}
                options={SENSITIVITY_OPTIONS}
                onChange={(next) => {
                  setSensitivity(next)
                  setPage(1)
                }}
                ariaLabel="Detection sensitivity threshold"
              />
              <PrimaryButton
                onClick={() => navigate('/')}
                icon={<Plus size={16} weight="regular" />}
              >
                New analysis
              </PrimaryButton>
            </div>
          </div>

          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2.5">
              <Badge variant="neutral">
                {run.sourceType === 'sample' ? 'Sample dataset' : 'CSV upload'}
              </Badge>
              {run.isStub ? <Badge variant="warning">Demo mode (stub)</Badge> : null}
              <span className="font-mono text-xs text-muted">
                {formatTimestamp(run.createdAt)}
              </span>
            </div>
            <p className="font-heading text-2xl font-semibold tracking-tight text-text">
              {run.sourceName}
            </p>
          </div>

          {run.skippedCount > 0 ? (
            <Alert
              variant="warning"
              title={`${run.skippedCount.toLocaleString()} row${run.skippedCount === 1 ? '' : 's'} skipped due to non-numeric or non-finite values`}
              description={
                run.skippedPreview.length > 0
                  ? run.skippedPreview
                      .slice(0, 3)
                      .map((s) => `Row ${s.row}: ${s.reason}`)
                      .join(' · ')
                  : undefined
              }
            />
          ) : null}
        </header>

        {/* Model Comparison Section */}
        <section aria-labelledby="comparison-heading" className="space-y-8">
          <div className="space-y-2">
            <h2 id="comparison-heading" className="font-heading text-2xl font-semibold text-text">
              Model comparison
            </h2>
            <p className="text-sm text-muted">
              Every detector scored all {run.validRows.toLocaleString()} valid flows simultaneously.
            </p>
          </div>

          <div className="grid gap-6 lg:grid-cols-3 lg:gap-8">
            {/* Winner First & Larger */}
            <TiltCard selected className="lg:col-span-3">
              <div className="flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between pr-6">
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <Badge variant="winner" icon={<Trophy size={13} weight="fill" />}>
                      Best model
                    </Badge>
                    <span className="font-mono text-xs text-muted">
                      {winnerModel.id} · prep {winnerModel.preprocessing}
                    </span>
                    {winnerModel.prAuc !== null ? (
                      <span className="font-mono text-xs text-accent">
                        PR-AUC {winnerModel.prAuc.toFixed(3)}
                      </span>
                    ) : null}
                  </div>
                  <h3 className="font-heading text-xl font-semibold text-text">
                    {formatModelName(winnerModel.id, winnerModel.algorithm)}
                  </h3>
                  <p className="font-mono text-xs text-muted">
                    Primary detector &amp; baseline reference for cross-model agreement
                  </p>
                </div>

                <div className="grid grid-cols-3 gap-6 sm:gap-10">
                  <div>
                    <span className="block font-mono text-[11px] uppercase text-muted">
                      Flagged
                    </span>
                    <span className="mt-1 block text-2xl font-semibold text-text">
                      <AnimatedNumber value={winnerFlagged} />
                    </span>
                  </div>
                  <div>
                    <span className="block font-mono text-[11px] uppercase text-muted">
                      Rate
                    </span>
                    <span className="mt-1 block text-2xl font-semibold text-text">
                      <AnimatedNumber value={winnerRatePct} decimals={1} suffix="%" />
                    </span>
                  </div>
                  <div>
                    <span className="block font-mono text-[11px] uppercase text-muted">
                      Latency
                    </span>
                    <span className="mt-1 block tabular-mono text-2xl font-semibold text-accent">
                      {winnerEstLatency !== null
                        ? `${winnerEstLatency.toFixed(winnerEstLatency < 10 ? 1 : 0)} ms`
                        : `${run.requestLatencyMs} ms`}
                    </span>
                  </div>
                </div>
              </div>

              <div className="mt-6 space-y-1.5">
                <div className="flex justify-between font-mono text-[11px] text-muted">
                  <span>Anomaly proportion</span>
                  <span>{winnerRatePct.toFixed(1)}%</span>
                </div>
                <div
                  aria-hidden="true"
                  className="h-2 w-full border border-border bg-surface-strong overflow-hidden"
                >
                  <div
                    className="h-full bg-anomaly"
                    style={{ width: `${Math.min(100, Math.max(winnerRatePct > 0 ? 1.5 : 0, winnerRatePct))}%` }}
                  />
                </div>
              </div>
            </TiltCard>

            {/* Other Models (Compact Cards) */}
            {otherModels.map((model) => {
              const flagged = getFlaggedCount(model, sensitivity)
              const ratePct = run.validRows > 0 ? (flagged / run.validRows) * 100 : 0
              const agreement = getAgreementPct(model, sensitivity)
              const estMs = getEstimatedLatencyMs(model, run.validRows)

              return (
                <TiltCard key={model.id} className={otherModels.length === 2 ? 'lg:col-span-1' : ''}>
                  <div className="space-y-5">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <span className="font-mono text-xs text-muted">{model.id}</span>
                        <h3 className="mt-1 font-heading text-lg font-semibold text-text">
                          {formatModelName(model.id, model.algorithm)}
                        </h3>
                      </div>
                      <Badge variant="neutral">
                        {agreement.toFixed(1)}% agree
                      </Badge>
                    </div>

                    <div className="grid grid-cols-3 gap-4 border-t border-border pt-4">
                      <div>
                        <span className="block font-mono text-[11px] uppercase text-muted">
                          Flagged
                        </span>
                        <span className="mt-1 block text-lg font-semibold text-text">
                          <AnimatedNumber value={flagged} />
                        </span>
                      </div>
                      <div>
                        <span className="block font-mono text-[11px] uppercase text-muted">
                          Rate
                        </span>
                        <span className="mt-1 block tabular-mono text-lg font-semibold text-text">
                          {ratePct.toFixed(1)}%
                        </span>
                      </div>
                      <div>
                        <span className="block font-mono text-[11px] uppercase text-muted">
                          Latency
                        </span>
                        <span className="mt-1 block tabular-mono text-lg font-semibold text-text">
                          {estMs !== null ? `${estMs.toFixed(estMs < 10 ? 1 : 0)} ms` : '—'}
                        </span>
                      </div>
                    </div>

                    <div className="space-y-1.5">
                      <div
                        aria-hidden="true"
                        className="h-1.5 w-full border border-border bg-surface-strong overflow-hidden"
                      >
                        <div
                          className="h-full bg-anomaly"
                          style={{
                            width: `${Math.min(100, Math.max(ratePct > 0 ? 1.5 : 0, ratePct))}%`,
                          }}
                        />
                      </div>
                      <div className="flex justify-between font-mono text-[11px] text-muted">
                        <span>Agreement with {winnerModel.id}</span>
                        <span>{agreement.toFixed(1)}%</span>
                      </div>
                    </div>
                  </div>
                </TiltCard>
              )
            })}
          </div>
        </section>

        {/* Per-Flow Table Section (No backdrop blur on tables!) */}
        <section aria-labelledby="flows-heading" className="space-y-6">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
            <div className="space-y-1">
              <h2 id="flows-heading" className="font-heading text-2xl font-semibold text-text">
                Flow inspection
              </h2>
              <p className="font-mono text-xs text-muted">
                Showing {filteredSortedFlows.length.toLocaleString()} flow
                {filteredSortedFlows.length === 1 ? '' : 's'} · sorted by{' '}
                {sort === 'row_asc'
                  ? 'CSV row index'
                  : `${winnerModel.id} score (${sort === 'score_desc' ? 'high → low' : 'low → high'})`}
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <SegmentedControl
                value={filter}
                options={FILTER_OPTIONS}
                onChange={(next) => {
                  setFilter(next)
                  setPage(1)
                }}
                ariaLabel="Filter flows"
              />

              <button
                type="button"
                onClick={() => {
                  setSort((prev) =>
                    prev === 'score_desc'
                      ? 'score_asc'
                      : prev === 'score_asc'
                        ? 'row_asc'
                        : 'score_desc',
                  )
                  setPage(1)
                }}
                className="focus-ring inline-flex min-h-[44px] cursor-pointer items-center gap-2 border border-border bg-surface-solid px-3.5 py-2 font-mono text-xs text-text hover:border-border-strong"
              >
                {sort === 'score_asc' ? (
                  <ArrowUp size={14} weight="regular" aria-hidden="true" />
                ) : (
                  <ArrowDown size={14} weight="regular" aria-hidden="true" />
                )}
                <span>
                  {sort === 'score_desc'
                    ? 'Score ↓'
                    : sort === 'score_asc'
                      ? 'Score ↑'
                      : 'Row #'}
                </span>
              </button>
            </div>
          </div>

          {run.flowsTruncated ? (
            <Alert
              variant="info"
              title={`Stored rows capped at ${run.flows.length.toLocaleString()} of ${run.validRows.toLocaleString()} flows`}
              description={`History keeps full summary statistics and the top ${run.flows.length.toLocaleString()} flows ranked by ${winnerModel.id} anomaly score.`}
            />
          ) : null}

          <div className="border border-border bg-surface-solid">
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b border-border bg-surface font-mono text-[11px] uppercase tracking-wider text-muted whitespace-nowrap">
                    <th className="px-5 py-3.5">Row</th>
                    <th className="px-5 py-3.5">{winnerModel.id} Verdict</th>
                    <th className="px-5 py-3.5 text-right">{winnerModel.id} Score</th>
                    {otherModels.map((m) => (
                      <th key={m.id} className="px-5 py-3.5">
                        {m.id}
                      </th>
                    ))}
                    {run.hasLabels ? <th className="px-5 py-3.5">Label</th> : null}
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {pageFlows.length === 0 ? (
                    <tr>
                      <td
                        colSpan={3 + otherModels.length + (run.hasLabels ? 1 : 0)}
                        className="px-6 py-12 text-center text-sm text-muted"
                      >
                        No flows match the current filter.
                      </td>
                    </tr>
                  ) : (
                    pageFlows.map((flow) => {
                      const winnerFlag = flow.flags[sensitivity]?.[winnerModel.id] === 1
                      const winnerScore = flow.scores[winnerModel.id] ?? flow.winnerScore

                      return (
                        <tr key={flow.csvRow} className="hover:bg-surface">
                          <td className="px-5 py-3.5 tabular-mono text-xs text-muted">
                            #{flow.csvRow}
                          </td>
                          <td className="px-5 py-3.5">
                            {winnerFlag ? (
                              <Badge variant="anomaly">Anomaly</Badge>
                            ) : (
                              <Badge variant="benign">Benign</Badge>
                            )}
                          </td>
                          <td
                            className={`px-5 py-3.5 text-right tabular-mono text-xs font-semibold ${
                              winnerFlag ? 'text-anomaly' : 'text-text'
                            }`}
                          >
                            {winnerScore.toFixed(4)}
                          </td>
                          {otherModels.map((m) => {
                            const isFlagged = flow.flags[sensitivity]?.[m.id] === 1
                            const mScore = flow.scores[m.id]
                            return (
                              <td key={m.id} className="px-5 py-3.5 whitespace-nowrap">
                                <div className="flex items-center gap-2">
                                  <Badge variant={isFlagged ? 'anomaly' : 'benign'}>
                                    {isFlagged ? 'Anomaly' : 'Benign'}
                                  </Badge>
                                  {typeof mScore === 'number' ? (
                                    <span className="tabular-mono text-[11px] text-muted">
                                      {mScore.toFixed(3)}
                                    </span>
                                  ) : null}
                                </div>
                              </td>
                            )
                          })}
                          {run.hasLabels ? (
                            <td className="px-5 py-3.5 font-mono text-xs text-text whitespace-nowrap">
                              {flow.label || '—'}
                            </td>
                          ) : null}
                        </tr>
                      )
                    })
                  )}
                </tbody>
              </table>
            </div>

            {/* Pagination */}
            {totalPages > 1 ? (
              <div className="flex flex-wrap items-center justify-between gap-4 border-t border-border px-5 py-4">
                <span className="font-mono text-xs text-muted">
                  Page {safePage} of {totalPages}
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={safePage <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    className="focus-ring inline-flex min-h-[44px] cursor-pointer items-center gap-1.5 border border-border bg-surface px-3.5 py-2 font-mono text-xs text-text hover:border-border-strong disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    <CaretLeft size={14} weight="regular" aria-hidden="true" />
                    <span>Previous</span>
                  </button>
                  <button
                    type="button"
                    disabled={safePage >= totalPages}
                    onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                    className="focus-ring inline-flex min-h-[44px] cursor-pointer items-center gap-1.5 border border-border bg-surface px-3.5 py-2 font-mono text-xs text-text hover:border-border-strong disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    <span>Next</span>
                    <CaretRight size={14} weight="regular" aria-hidden="true" />
                  </button>
                </div>
              </div>
            ) : null}
          </div>
        </section>
      </div>
    </div>
  )
}
