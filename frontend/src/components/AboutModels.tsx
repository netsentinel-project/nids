import { useState } from 'react'
import type { ModelInfo } from '../types'

interface AboutModelsProps {
  models: ModelInfo[]
}

function fmtNum(value: number | null | undefined, digits = 3): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return value.toFixed(digits)
}

export function AboutModels({ models }: AboutModelsProps) {
  const [open, setOpen] = useState(false)

  return (
    <section
      aria-labelledby="about-models-heading"
      className="rounded-xl border border-slate-200 bg-white"
    >
      <button
        type="button"
        id="about-models-heading"
        aria-expanded={open}
        onClick={() => setOpen((prev) => !prev)}
        className="flex w-full items-center justify-between gap-3 rounded-xl px-5 py-4 text-left text-sm font-semibold text-slate-900 transition hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
      >
        <span>About the models</span>
        <svg
          className={`h-4 w-4 text-slate-500 transition-transform ${open ? 'rotate-180' : ''}`}
          viewBox="0 0 20 20"
          fill="currentColor"
          aria-hidden="true"
        >
          <path
            fillRule="evenodd"
            d="M5.22 8.22a.75.75 0 0 1 1.06 0L10 11.94l3.72-3.72a.75.75 0 1 1 1.06 1.06l-4.25 4.25a.75.75 0 0 1-1.06 0L5.22 9.28a.75.75 0 0 1 0-1.06Z"
            clipRule="evenodd"
          />
        </svg>
      </button>

      {open ? (
        <div className="border-t border-slate-200 overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-xs font-medium text-slate-600 whitespace-nowrap">
                <th className="px-4 py-2.5">Model ID</th>
                <th className="px-4 py-2.5">Algorithm</th>
                <th className="px-4 py-2.5">Preprocessing</th>
                <th className="px-4 py-2.5 text-right">PR-AUC</th>
                <th className="px-4 py-2.5 text-right">Recall @1%</th>
                <th className="px-4 py-2.5 text-right">Recall @0.1%</th>
                <th className="px-4 py-2.5 text-right">Model size (MB)</th>
                <th className="px-4 py-2.5 text-right">Inference ms/1k rows</th>
                <th className="px-4 py-2.5">Trained on</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {models.length === 0 ? (
                <tr>
                  <td colSpan={9} className="px-4 py-5 text-center text-xs text-slate-500">
                    No model metadata loaded.
                  </td>
                </tr>
              ) : (
                models.map((model) => (
                  <tr key={model.id} className="hover:bg-slate-50/70">
                    <td className="whitespace-nowrap px-4 py-2.5 font-medium text-slate-900">
                      {model.id}
                    </td>
                    <td className="whitespace-nowrap px-4 py-2.5 text-slate-700">
                      {model.algorithm}
                    </td>
                    <td className="whitespace-nowrap px-4 py-2.5 text-slate-700">
                      {model.preprocessing}
                    </td>
                    <td className="px-4 py-2.5 text-right tabular-nums text-slate-700">
                      {fmtNum(model.metrics?.pr_auc)}
                    </td>
                    <td className="px-4 py-2.5 text-right tabular-nums text-slate-700">
                      {fmtNum(model.metrics?.recall_at_fpr_1pct)}
                    </td>
                    <td className="px-4 py-2.5 text-right tabular-nums text-slate-700">
                      {fmtNum(model.metrics?.recall_at_fpr_0_1pct)}
                    </td>
                    <td className="px-4 py-2.5 text-right tabular-nums text-slate-700">
                      {fmtNum(model.cost?.model_size_mb, 2)}
                    </td>
                    <td className="px-4 py-2.5 text-right tabular-nums text-slate-700">
                      {fmtNum(model.cost?.inference_ms_per_1k_rows, 2)}
                    </td>
                    <td className="px-4 py-2.5 text-slate-700">
                      {model.hardware?.where ?? '—'}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      ) : null}
    </section>
  )
}
