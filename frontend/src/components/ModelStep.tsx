import type { ModelInfo, SensitivityKey } from '../types'

interface ModelStepProps {
  models: ModelInfo[]
  modelsLoading: boolean
  selectedModelIds: string[]
  onToggleModel: (modelId: string) => void
  sensitivity: SensitivityKey
  onChangeSensitivity: (value: SensitivityKey) => void
}

const SENSITIVITY_OPTIONS: Array<{
  value: SensitivityKey
  label: string
  explanation: string
}> = [
  {
    value: 'fpr_1pct',
    label: 'Balanced (1% false alarms)',
    explanation: 'Catches more anomalies using the 1% benign false-alarm threshold.',
  },
  {
    value: 'fpr_0_1pct',
    label: 'Strict (0.1% false alarms)',
    explanation: 'Flags only stronger outliers using the stricter 0.1% false-alarm threshold.',
  },
]

export function ModelStep({
  models,
  modelsLoading,
  selectedModelIds,
  onToggleModel,
  sensitivity,
  onChangeSensitivity,
}: ModelStepProps) {
  return (
    <section
      aria-labelledby="step-models-heading"
      className="rounded-xl border border-slate-200 bg-white p-5 sm:p-6"
    >
      <h2 id="step-models-heading" className="text-base font-semibold text-slate-900">
        Step 2 — Choose models and sensitivity
      </h2>

      <div className="mt-4 grid gap-6 lg:grid-cols-2">
        <div>
          <p className="text-sm font-medium text-slate-800">Models</p>
          {modelsLoading ? (
            <div className="mt-2.5 space-y-2">
              <div className="h-12 animate-pulse rounded-lg border border-slate-200 bg-slate-100" />
              <div className="h-12 animate-pulse rounded-lg border border-slate-200 bg-slate-100" />
            </div>
          ) : models.length === 0 ? (
            <p className="mt-2.5 text-sm text-slate-600">
              No models available until the API responds.
            </p>
          ) : (
            <div className="mt-2.5 space-y-2">
              {models.map((model) => {
                const checked = selectedModelIds.includes(model.id)
                const threshold = model.thresholds[sensitivity]
                return (
                  <label
                    key={model.id}
                    className={`flex cursor-pointer items-center justify-between gap-3 rounded-lg border px-3.5 py-2.5 transition ${
                      checked
                        ? 'border-indigo-300 bg-indigo-50/40'
                        : 'border-slate-200 bg-white hover:bg-slate-50'
                    }`}
                  >
                    <span className="flex items-center gap-3">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => onToggleModel(model.id)}
                        className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
                      />
                      <span>
                        <span className="block text-sm font-medium text-slate-900">
                          {model.id}
                        </span>
                        <span className="block text-xs text-slate-600">
                          {model.algorithm} · prep {model.preprocessing}
                        </span>
                      </span>
                    </span>
                    <span className="text-xs tabular-nums text-slate-600">
                      thr {threshold.toFixed(3)}
                    </span>
                  </label>
                )
              })}
            </div>
          )}
        </div>

        <div>
          <p id="sensitivity-group-label" className="text-sm font-medium text-slate-800">
            Sensitivity
          </p>
          <div
            role="radiogroup"
            aria-labelledby="sensitivity-group-label"
            className="mt-2.5 space-y-2.5"
          >
            {SENSITIVITY_OPTIONS.map((option) => {
              const active = sensitivity === option.value
              return (
                <button
                  key={option.value}
                  type="button"
                  role="radio"
                  aria-checked={active}
                  onClick={() => onChangeSensitivity(option.value)}
                  title={option.explanation}
                  className={`flex w-full flex-col rounded-lg border px-3.5 py-2.5 text-left transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600 ${
                    active
                      ? 'border-indigo-600 bg-indigo-50/60 ring-1 ring-indigo-600'
                      : 'border-slate-200 bg-white hover:bg-slate-50'
                  }`}
                >
                  <span className="flex items-center justify-between gap-2">
                    <span className="text-sm font-medium text-slate-900">{option.label}</span>
                    <span
                      aria-hidden="true"
                      className={`h-4 w-4 rounded-full border flex items-center justify-center ${
                        active ? 'border-indigo-600' : 'border-slate-300'
                      }`}
                    >
                      {active ? <span className="h-2 w-2 rounded-full bg-indigo-600" /> : null}
                    </span>
                  </span>
                  <span className="mt-1 text-xs text-slate-600">{option.explanation}</span>
                </button>
              )
            })}
          </div>
        </div>
      </div>
    </section>
  )
}
