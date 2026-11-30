import { useMemo } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { HISTOGRAM_BINS } from '../constants'

interface ScoreHistogramProps {
  modelId: string
  scores: number[]
  threshold: number
}

interface HistogramBin {
  label: string
  rangeText: string
  count: number
  isFlaggedBin: boolean
  hasThreshold: boolean
}

function buildHistogramBins(
  scores: number[],
  threshold: number,
  binCount: number,
): { bins: HistogramBin[]; thresholdLabel: string } {
  let minVal = threshold
  let maxVal = threshold
  for (const score of scores) {
    if (score < minVal) minVal = score
    if (score > maxVal) maxVal = score
  }

  if (Math.abs(maxVal - minVal) < 1e-9) {
    minVal -= 0.5
    maxVal += 0.5
  } else {
    const pad = (maxVal - minVal) * 0.02
    minVal -= pad
    maxVal += pad
  }

  const step = (maxVal - minVal) / binCount
  const counts = new Array<number>(binCount).fill(0)

  for (const score of scores) {
    const rawIdx = Math.floor((score - minVal) / step)
    const idx = Math.max(0, Math.min(binCount - 1, rawIdx))
    counts[idx] += 1
  }

  const thrIdx = Math.max(
    0,
    Math.min(binCount - 1, Math.floor((threshold - minVal) / step)),
  )

  const bins: HistogramBin[] = counts.map((count, idx) => {
    const start = minVal + idx * step
    const end = start + step
    const label = start.toFixed(2)
    return {
      label,
      rangeText: `${start.toFixed(3)} – ${end.toFixed(3)}`,
      count,
      isFlaggedBin: start + step * 0.5 > threshold,
      hasThreshold: idx === thrIdx,
    }
  })

  return { bins, thresholdLabel: bins[thrIdx]?.label ?? '0.00' }
}

export function ScoreHistogram({ modelId, scores, threshold }: ScoreHistogramProps) {
  const { bins, thresholdLabel } = useMemo(
    () => buildHistogramBins(scores, threshold, HISTOGRAM_BINS),
    [scores, threshold],
  )

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h4 className="text-sm font-semibold text-slate-900">{modelId}</h4>
        <span className="text-xs tabular-nums text-slate-600">
          Threshold: {threshold.toFixed(4)}
        </span>
      </div>

      {scores.length === 0 ? (
        <div className="flex h-48 items-center justify-center text-xs text-slate-500">
          No valid rows to plot
        </div>
      ) : (
        <div className="h-52 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={bins} margin={{ top: 14, right: 8, left: -16, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
              <XAxis
                dataKey="label"
                tick={{ fontSize: 10, fill: '#64748b' }}
                interval="preserveStartEnd"
                minTickGap={24}
              />
              <YAxis
                allowDecimals={false}
                tick={{ fontSize: 10, fill: '#64748b' }}
              />
              <Tooltip
                formatter={(value) => [String(value ?? 0), 'Rows']}
                labelFormatter={(_label, payload) => {
                  const first = payload?.[0]?.payload as HistogramBin | undefined
                  return first ? `Score ${first.rangeText}` : ''
                }}
                contentStyle={{
                  fontSize: '12px',
                  borderRadius: '8px',
                  borderColor: '#cbd5e1',
                }}
              />
              <ReferenceLine
                x={thresholdLabel}
                stroke="#e11d48"
                strokeWidth={2}
                strokeDasharray="4 3"
                label={{
                  value: 'Thr',
                  position: 'top',
                  fill: '#be123c',
                  fontSize: 10,
                }}
              />
              <Bar dataKey="count" radius={[2, 2, 0, 0]} isAnimationActive={false}>
                {bins.map((bin, idx) => (
                  <Cell
                    key={`${bin.label}-${idx}`}
                    fill={bin.isFlaggedBin ? '#e11d48' : '#4f46e5'}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  )
}
