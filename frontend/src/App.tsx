import { useCallback, useEffect, useMemo, useState } from 'react'
import { ApiError, getHealth, getModels, predict } from './api'
import { AboutModels } from './components/AboutModels'
import { DataStep } from './components/DataStep'
import { Footer } from './components/Footer'
import { Header } from './components/Header'
import { ModelStep } from './components/ModelStep'
import { ResultsSection } from './components/ResultsSection'
import { WAKEUP_DELAY_MS } from './constants'
import type {
  ApiStatus,
  ModelInfo,
  ParsedCsvMetadata,
  PredictResponse,
  SelectedData,
  SensitivityKey,
} from './types'

interface RunOutcome {
  response: PredictResponse
  parsedCsv: ParsedCsvMetadata
  modelIds: string[]
}

interface UiError {
  message: string
  missing?: string[]
}

export function App() {
  const [apiStatus, setApiStatus] = useState<ApiStatus>('checking')
  const [isStub, setIsStub] = useState(false)
  const [models, setModels] = useState<ModelInfo[]>([])
  const [modelsLoading, setModelsLoading] = useState(true)
  const [healthAttempt, setHealthAttempt] = useState(0)

  const [selectedData, setSelectedData] = useState<SelectedData | null>(null)
  const [selectedModelIds, setSelectedModelIds] = useState<string[]>([])
  const [sensitivity, setSensitivity] = useState<SensitivityKey>('fpr_1pct')

  const [isRunning, setIsRunning] = useState(false)
  const [runError, setRunError] = useState<UiError | null>(null)
  const [runOutcome, setRunOutcome] = useState<RunOutcome | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    setApiStatus('checking')
    setModelsLoading(true)

    const wakeupTimer = window.setTimeout(() => {
      setApiStatus((current) => (current === 'checking' ? 'waking' : current))
    }, WAKEUP_DELAY_MS)

    async function bootstrap() {
      try {
        const [health, modelsPayload] = await Promise.all([
          getHealth(controller.signal),
          getModels(controller.signal),
        ])
        window.clearTimeout(wakeupTimer)
        setApiStatus('online')
        setIsStub(Boolean(health.stub || modelsPayload.stub))
        setModels(modelsPayload.models)
        setSelectedModelIds(modelsPayload.models.map((m) => m.id))
      } catch (err) {
        window.clearTimeout(wakeupTimer)
        if ((err as Error).name !== 'AbortError') {
          setApiStatus('unreachable')
        }
      } finally {
        if (!controller.signal.aborted) {
          setModelsLoading(false)
        }
      }
    }

    void bootstrap()
    return () => {
      window.clearTimeout(wakeupTimer)
      controller.abort()
    }
  }, [healthAttempt])

  const modelsById = useMemo(
    () => new Map(models.map((model) => [model.id, model])),
    [models],
  )

  const handleToggleModel = useCallback((modelId: string) => {
    setSelectedModelIds((prev) =>
      prev.includes(modelId)
        ? prev.filter((id) => id !== modelId)
        : [...prev, modelId],
    )
  }, [])

  const handleSelectData = useCallback((data: SelectedData | null) => {
    setSelectedData(data)
    setRunError(null)
  }, [])

  async function handleRun() {
    if (!selectedData || selectedModelIds.length === 0 || isRunning) return
    setIsRunning(true)
    setRunError(null)

    try {
      const response = await predict(selectedData.file, selectedModelIds)
      setRunOutcome({
        response,
        parsedCsv: selectedData.parsed,
        modelIds: [...selectedModelIds],
      })
    } catch (err) {
      if (err instanceof ApiError) {
        setRunError({ message: err.message, missing: err.missing })
      } else {
        setRunError({
          message:
            (err as Error).message || 'Could not reach the inference API.',
        })
      }
    } finally {
      setIsRunning(false)
    }
  }

  const canRun =
    Boolean(selectedData) &&
    selectedModelIds.length > 0 &&
    !isRunning &&
    apiStatus === 'online'

  return (
    <div className="flex min-h-screen flex-col bg-slate-50 text-slate-900">
      <Header
        status={apiStatus}
        stub={isStub}
        onRetryHealth={() => setHealthAttempt((n) => n + 1)}
      />

      <main className="mx-auto w-full max-w-6xl flex-1 space-y-6 px-4 py-6 sm:px-6 sm:py-8">
        <DataStep selectedData={selectedData} onSelectData={handleSelectData} />

        <ModelStep
          models={models}
          modelsLoading={modelsLoading}
          selectedModelIds={selectedModelIds}
          onToggleModel={handleToggleModel}
          sensitivity={sensitivity}
          onChangeSensitivity={setSensitivity}
        />

        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="text-xs text-slate-600">
            {!selectedData
              ? 'Select a sample or upload a CSV file to enable scoring.'
              : selectedModelIds.length === 0
                ? 'Select at least one model to score.'
                : apiStatus !== 'online'
                  ? 'Waiting for the API to come online.'
                  : `Ready to score ${selectedData.parsed.rowCount.toLocaleString()} rows across ${selectedModelIds.length} model${selectedModelIds.length === 1 ? '' : 's'}.`}
          </div>

          <button
            type="button"
            disabled={!canRun}
            onClick={() => void handleRun()}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-300 disabled:text-slate-500 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
          >
            {isRunning ? (
              <>
                <span
                  aria-hidden="true"
                  className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent"
                />
                <span>Scoring flows…</span>
              </>
            ) : (
              <span>Run detection</span>
            )}
          </button>
        </div>

        {runError ? (
          <div
            role="alert"
            className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3.5 text-sm text-rose-900"
          >
            <p className="font-semibold">{runError.message}</p>
            {runError.missing && runError.missing.length > 0 ? (
              <div className="mt-2">
                <p className="text-xs font-medium text-rose-800">
                  Missing required columns:
                </p>
                <ul className="mt-1.5 flex flex-wrap gap-1.5">
                  {runError.missing.map((col) => (
                    <li
                      key={col}
                      className="rounded border border-rose-200 bg-white px-2 py-0.5 font-mono text-xs text-rose-900"
                    >
                      {col}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
          </div>
        ) : null}

        {runOutcome ? (
          <ResultsSection
            result={runOutcome.response}
            modelsById={modelsById}
            selectedModelIds={runOutcome.modelIds}
            sensitivity={sensitivity}
            parsedCsv={runOutcome.parsedCsv}
          />
        ) : null}

        <AboutModels models={models} />
      </main>

      <Footer />
    </div>
  )
}

export default App
