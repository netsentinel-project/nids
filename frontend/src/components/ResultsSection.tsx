import { useMemo } from 'react'
import { TOP_ANOMALOUS_LIMIT } from '../constants'
import type { ModelInfo, ParsedCsvMetadata, PredictResponse, SensitivityKey } from '../types'
import { isAttackLabel, isBenignLabel } from '../utils/csv'
import { ScoreHistogram } from './ScoreHistogram'

interface ResultsSectionProps {
  result: PredictResponse
  modelsById: Map<string, ModelInfo>
  selectedModelIds: string[]
  sensitivity: SensitivityKey
  parsedCsv: ParsedCsvMetadata
}

export function ResultsSection({
  result,
  modelsById,
  selectedModelIds,
  sensitivity,
  parsedCsv,
}: ResultsSectionProps) {
  const orderedModelIds = useMemo(
    () => selectedModelIds.filter((id) => id in result.models),
    [selectedModelIds, result.models],
  )

  const labelBreakdown = useMemo(() => {
    if (!parsedCsv.hasLabel) return null

    let totalAttacks = 0
    let totalBenign = 0
    for (const csvRowIdx of result.row_index) {
      const label = parsedCsv.labelsByRow[csvRowIdx] ?? ''
      if (isAttackLabel(label)) totalAttacks += 1
      else if (isBenignLabel(label)) totalBenign += 1
    }

    const perModel = new Map<string, { flaggedAttacks: number; flaggedBenign: number }>()
    for (const modelId of orderedModelIds) {
      const flags = result.models[modelId]?.flags[sensitivity] ?? []
      let flaggedAttacks = 0
      let flaggedBenign = 0
      for (let i = 0; i < result.row_index.length; i += 1) {
        if (flags[i] !== 1) continue
        const label = parsedCsv.labelsByRow[result.row_index[i]] ?? ''
        if (isAttackLabel(label)) flaggedAttacks += 1
        else if (isBenignLabel(label)) flaggedBenign += 1
      }
      perModel.set(modelId, { flaggedAttacks, flaggedBenign })
    }

    return { totalAttacks, totalBenign, perModel }
  }, [orderedModelIds, parsedCsv, result, sensitivity])

  const primaryModelId = orderedModelIds[0]

  const topRows = useMemo(() => {
    if (!primaryModelId || !result.models[primaryModelId]) return []
    const primaryScores = result.models[primaryModelId].scores
    const indices = result.row_index.map((_, pos) => pos)
    indices.sort((a, b) => primaryScores[b] - primaryScores[a])
    return indices.slice(0, TOP_ANOMALOUS_LIMIT).map((pos) => {
      const csvRow = result.row_index[pos]
      return {
        pos,
        csvRow,
        label: parsedCsv.hasLabel ? parsedCsv.labelsByRow[csvRow] ?? '' : undefined,
        family: parsedCsv.hasFamily ? parsedCsv.familiesByRow[csvRow] ?? '' : undefined,
      }
    })
  }, [parsedCsv, primaryModelId, result])

  return (
    <section aria-labelledby="results-heading" className="space-y-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="results-heading" className="text-lg font-semibold text-slate-900">
          Results
        </h2>
        <p className="text-sm tabular-nums text-slate-600">
          Scored {result.valid_rows.toLocaleString()} of {result.rows.toLocaleString()} rows
        </p>
      </div>

      {result.skipped.length > 0 ? (
        <div
          role="status"
          className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900"
        >
          <p className="font-medium">
            Skipped {result.skipped.length} row{result.skipped.length === 1 ? '' : 's'} with
            non-numeric or non-finite values:
          </p>
          <ul className="mt-1.5 list-disc pl-5 text-xs text-amber-800">
            {result.skipped.slice(0, 5).map((item) => (
              <li key={`${item.row}-${item.reason}`}>
                Row {item.row}: {item.reason}
              </li>
            ))}
            {result.skipped.length > 5 ? (
              <li>and {result.skipped.length - 5} more…</li>
            ) : null}
          </ul>
        </div>
      ) : null}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {orderedModelIds.map((modelId) => {
          const pred = result.models[modelId]
          const meta = modelsById.get(modelId)
          const flaggedCount =
            sensitivity === 'fpr_1pct'
              ? pred.summary.flagged_fpr_1pct
              : pred.summary.flagged_fpr_0_1pct
          const pct =
            result.valid_rows > 0 ? ((flaggedCount / result.valid_rows) * 100).toFixed(1) : '0.0'
          const counts = labelBreakdown?.perModel.get(modelId)

          return (
            <div
              key={modelId}
              className="rounded-xl border border-slate-200 bg-white p-4"
            >
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-slate-900">{modelId}</h3>
                {meta ? (
                  <span className="text-xs tabular-nums text-slate-500">
                    thr {meta.thresholds[sensitivity].toFixed(3)}
                  </span>
                ) : null}
              </div>

              <div className="mt-2 flex items-baseline gap-2">
                <span className="text-2xl font-semibold tabular-nums text-slate-900">
                  {flaggedCount.toLocaleString()}
                </span>
                <span className="text-sm tabular-nums text-slate-600">
                  flagged ({pct}%)
                </span>
              </div>

              {labelBreakdown && counts ? (
                <div className="mt-3 grid grid-cols-2 gap-2 border-t border-slate-100 pt-3 text-xs">
                  <div>
                    <span className="block text-slate-500">Attacks flagged</span>
                    <span className="font-semibold tabular-nums text-rose-700">
                      {counts.flaggedAttacks} / {labelBreakdown.totalAttacks}
                    </span>
                  </div>
                  <div>
                    <span className="block text-slate-500">Benign flagged</span>
                    <span className="font-semibold tabular-nums text-slate-800">
                      {counts.flaggedBenign} / {labelBreakdown.totalBenign}
                    </span>
                  </div>
                </div>
              ) : null}
            </div>
          )
        })}
      </div>

      <div>
        <h3 className="mb-3 text-sm font-semibold text-slate-900">Score distributions</h3>
        <div className="grid gap-4 lg:grid-cols-3">
          {orderedModelIds.map((modelId) => {
            const pred = result.models[modelId]
            const threshold = modelsById.get(modelId)?.thresholds[sensitivity] ?? 0
            return (
              <ScoreHistogram
                key={modelId}
                modelId={modelId}
                scores={pred.scores}
                threshold={threshold}
              />
            )
          })}
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white">
        <div className="border-b border-slate-200 px-4 py-3 sm:px-5">
          <h3 className="text-sm font-semibold text-slate-900">
            Top {topRows.length} most anomalous rows
          </h3>
          {primaryModelId ? (
            <p className="mt-0.5 text-xs text-slate-600">
              Sorted by {primaryModelId} anomaly score (0-based CSV row index).
            </p>
          ) : null}
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-xs font-medium text-slate-600 whitespace-nowrap">
                <th className="px-4 py-2.5">Row</th>
                {orderedModelIds.map((modelId) => (
                  <th key={modelId} className="px-4 py-2.5 text-right">
                    {modelId}
                  </th>
                ))}
                <th className="px-4 py-2.5">Status</th>
                {parsedCsv.hasLabel ? <th className="px-4 py-2.5">Label</th> : null}
                {parsedCsv.hasFamily ? <th className="px-4 py-2.5">Family</th> : null}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {topRows.length === 0 ? (
                <tr>
                  <td
                    colSpan={
                      2 +
                      orderedModelIds.length +
                      (parsedCsv.hasLabel ? 1 : 0) +
                      (parsedCsv.hasFamily ? 1 : 0)
                    }
                    className="px-4 py-6 text-center text-sm text-slate-500"
                  >
                    No valid rows scored.
                  </td>
                </tr>
              ) : (
                topRows.map((row) => {
                  const primaryFlagged =
                    primaryModelId !== undefined &&
                    result.models[primaryModelId]?.flags[sensitivity]?.[row.pos] === 1
                  return (
                    <tr key={row.csvRow} className="hover:bg-slate-50/70">
                      <td className="px-4 py-2.5 font-mono text-xs tabular-nums text-slate-700">
                        {row.csvRow}
                      </td>
                      {orderedModelIds.map((modelId) => {
                        const score = result.models[modelId].scores[row.pos]
                        const flagged = result.models[modelId].flags[sensitivity][row.pos] === 1
                        return (
                          <td
                            key={modelId}
                            className={`px-4 py-2.5 text-right font-mono text-xs tabular-nums ${
                              flagged ? 'font-semibold text-rose-700' : 'text-slate-700'
                            }`}
                          >
                            {score.toFixed(4)}
                          </td>
                        )
                      })}
                      <td className="px-4 py-2.5">
                        {primaryFlagged ? (
                          <span className="inline-flex rounded-full bg-rose-100 px-2 py-0.5 text-xs font-medium text-rose-800">
                            Flagged
                          </span>
                        ) : (
                          <span className="inline-flex rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
                            Normal
                          </span>
                        )}
                      </td>
                      {parsedCsv.hasLabel ? (
                        <td className="px-4 py-2.5 text-xs text-slate-700">
                          {row.label || '—'}
                        </td>
                      ) : null}
                      {parsedCsv.hasFamily ? (
                        <td className="px-4 py-2.5 text-xs text-slate-700">
                          {row.family || '—'}
                        </td>
                      ) : null}
                    </tr>
                  )
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  )
}
