import {
  ArrowsClockwise,
  Check,
  Database,
  FileCsv,
  Play,
  Trash,
  UploadSimple,
} from '@phosphor-icons/react'
import { useCallback, useEffect, useId, useRef, useState, type ChangeEvent, type DragEvent } from 'react'
import { useNavigate, useOutletContext } from 'react-router-dom'
import { ApiError, getModels, predict } from '../api'
import { Alert } from '../components/ui/Alert'
import { Badge } from '../components/ui/Badge'
import { Modal } from '../components/ui/Modal'
import { PrimaryButton } from '../components/ui/PrimaryButton'
import { SecondaryButton } from '../components/ui/SecondaryButton'
import { TiltCard } from '../components/ui/TiltCard'
import { COLD_START_NOTICE_MS, MAX_ROWS, MAX_UPLOAD_BYTES, MAX_UPLOAD_MB } from '../constants'
import type { ApiContextState } from '../hooks/useApiStatus'
import type { ModelInfo, ParsedCsvMetadata, SampleEntry } from '../types'
import { buildAnalysisRun } from '../utils/analysisAdapter'
import { parseCsvMetadata } from '../utils/csv'
import { saveHistoryRun } from '../utils/history'

interface StagedFile {
  file: File
  parsed: ParsedCsvMetadata
}

interface RunFailure {
  message: string
  missing?: string[]
  sourceType: 'upload' | 'sample'
  sample?: SampleEntry
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

function isCsvFile(file: File): boolean {
  const lower = file.name.toLowerCase()
  const type = file.type.toLowerCase()
  return (
    lower.endsWith('.csv') ||
    type === 'text/csv' ||
    type === 'application/csv' ||
    type === 'application/vnd.ms-excel'
  )
}

export function NewPage() {
  const navigate = useNavigate()
  const api = useOutletContext<ApiContextState>()

  const fileInputId = useId()
  const fileInputRef = useRef<HTMLInputElement | null>(null)
  const abortRef = useRef<AbortController | null>(null)

  const [isDragging, setIsDragging] = useState(false)
  const [validatingFile, setValidatingFile] = useState(false)
  const [validationError, setValidationError] = useState<string | null>(null)
  const [stagedFile, setStagedFile] = useState<StagedFile | null>(null)

  // Sample picker modal state
  const [sampleModalOpen, setSampleModalOpen] = useState(false)
  const [samples, setSamples] = useState<SampleEntry[]>([])
  const [samplesStatus, setSamplesStatus] = useState<'idle' | 'loading' | 'ready' | 'error'>('idle')
  const [selectedSampleId, setSelectedSampleId] = useState<string | null>(null)
  const [sampleLoadError, setSampleLoadError] = useState<string | null>(null)
  const samplesLoadedRef = useRef(false)

  // Analysis execution state
  const [analyzing, setAnalyzing] = useState(false)
  const [analyzingLabel, setAnalyzingLabel] = useState<string>('')
  const [showColdStartHint, setShowColdStartHint] = useState(false)
  const [runFailure, setRunFailure] = useState<RunFailure | null>(null)

  useEffect(() => {
    return () => {
      abortRef.current?.abort()
    }
  }, [])

  // Fetch sample index lazily the first time the modal opens
  useEffect(() => {
    if (!sampleModalOpen || samplesLoadedRef.current) return
    const controller = new AbortController()
    setSamplesStatus('loading')
    setSampleLoadError(null)

    async function loadSamples() {
      try {
        const res = await fetch('/samples/index.json', { signal: controller.signal })
        if (!res.ok) {
          throw new Error(`Could not load sample catalog (${res.status})`)
        }
        const raw: unknown = await res.json()
        const list = Array.isArray(raw)
          ? raw
          : raw && typeof raw === 'object' && 'samples' in raw && Array.isArray(raw.samples)
            ? raw.samples
            : []
        const valid = list.filter(
          (item): item is SampleEntry =>
            Boolean(item) &&
            typeof item === 'object' &&
            typeof (item as SampleEntry).id === 'string' &&
            typeof (item as SampleEntry).title === 'string' &&
            typeof (item as SampleEntry).file === 'string',
        )
        samplesLoadedRef.current = true
        setSamples(valid)
        setSamplesStatus('ready')
        if (valid.length > 0) {
          setSelectedSampleId((prev) => prev ?? valid[0].id)
        }
      } catch (err) {
        if ((err as Error).name !== 'AbortError') {
          setSamplesStatus('error')
          setSampleLoadError((err as Error).message || 'Could not load sample files.')
        }
      }
    }

    void loadSamples()
    return () => controller.abort()
  }, [sampleModalOpen])

  const validateAndStageFile = useCallback(async (file: File) => {
    setValidationError(null)
    setRunFailure(null)

    if (!isCsvFile(file)) {
      setValidationError('Unsupported file type. Please upload a .csv file of network flows.')
      return
    }
    if (file.size === 0) {
      setValidationError('The selected CSV file is empty.')
      return
    }
    if (file.size > MAX_UPLOAD_BYTES) {
      setValidationError(
        `File exceeds the ${MAX_UPLOAD_MB} MB API limit (${formatFileSize(file.size)}).`,
      )
      return
    }

    setValidatingFile(true)
    try {
      const parsed = await parseCsvMetadata(file)
      if (parsed.rowCount === 0) {
        setValidationError('This CSV contains a header but zero flow rows.')
        return
      }
      if (parsed.rowCount > MAX_ROWS) {
        setValidationError(
          `CSV has ${parsed.rowCount.toLocaleString()} rows, exceeding the ${MAX_ROWS.toLocaleString()}-row API limit.`,
        )
        return
      }
      setStagedFile({ file, parsed })
    } catch (err) {
      setValidationError((err as Error).message || 'Could not parse CSV file.')
    } finally {
      setValidatingFile(false)
    }
  }, [])

  function handleFileInputChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    if (file) {
      void validateAndStageFile(file)
    }
    event.target.value = ''
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault()
    setIsDragging(false)
    const file = event.dataTransfer.files?.[0]
    if (file) {
      void validateAndStageFile(file)
    }
  }

  async function executeAnalysis(params: {
    file: File
    parsed: ParsedCsvMetadata
    sourceType: 'upload' | 'sample'
    sourceName: string
    sample?: SampleEntry
  }) {
    abortRef.current?.abort()
    const controller = new AbortController()
    abortRef.current = controller

    setRunFailure(null)
    setAnalyzing(true)
    setAnalyzingLabel(params.sourceName)
    setShowColdStartHint(false)

    const coldTimer = window.setTimeout(() => {
      setShowColdStartHint(true)
    }, COLD_START_NOTICE_MS)

    const startTime = performance.now()
    try {
      let modelsInfo: ModelInfo[] = api.models
      let isStub = api.isStub

      if (modelsInfo.length === 0) {
        try {
          const catalog = await getModels(controller.signal)
          modelsInfo = catalog.models
          isStub = catalog.stub
        } catch {
          // Proceed with predict; if API is unreachable, predict will surface the error
        }
      }

      const response = await predict(params.file, undefined, controller.signal)
      const requestLatencyMs = performance.now() - startTime
      window.clearTimeout(coldTimer)

      const run = buildAnalysisRun({
        response,
        modelsInfo,
        parsedCsv: params.parsed,
        sourceType: params.sourceType,
        sourceName: params.sourceName,
        sampleId: params.sample?.id,
        isStub,
        requestLatencyMs,
      })

      saveHistoryRun(run)
      navigate(`/results/${run.id}`)
    } catch (err) {
      window.clearTimeout(coldTimer)
      if ((err as Error).name === 'AbortError') return

      if (err instanceof ApiError) {
        setRunFailure({
          message: err.message,
          missing: err.missing,
          sourceType: params.sourceType,
          sample: params.sample,
        })
      } else {
        setRunFailure({
          message: (err as Error).message || 'Could not reach the inference engine.',
          sourceType: params.sourceType,
          sample: params.sample,
        })
      }
      setAnalyzing(false)
    }
  }

  async function handleAnalyzeSample() {
    const sample = samples.find((s) => s.id === selectedSampleId)
    if (!sample) return
    setSampleLoadError(null)
    setSampleModalOpen(false)
    setAnalyzing(true)
    setAnalyzingLabel(sample.title)
    setRunFailure(null)

    try {
      const res = await fetch(`/samples/${encodeURIComponent(sample.file)}`)
      if (!res.ok) {
        throw new Error(`Could not fetch sample CSV (${res.status})`)
      }
      const text = await res.text()
      const file = new File([text], sample.file, { type: 'text/csv' })
      const parsed = await parseCsvMetadata(file)

      await executeAnalysis({
        file,
        parsed,
        sourceType: 'sample',
        sourceName: sample.title,
        sample,
      })
    } catch (err) {
      setAnalyzing(false)
      setRunFailure({
        message: (err as Error).message || 'Failed to prepare sample dataset.',
        sourceType: 'sample',
        sample,
      })
    }
  }

  function handleRetry() {
    if (!runFailure) return
    if (runFailure.sourceType === 'sample' && runFailure.sample) {
      setSelectedSampleId(runFailure.sample.id)
      void handleAnalyzeSample()
      return
    }
    if (stagedFile) {
      void executeAnalysis({
        file: stagedFile.file,
        parsed: stagedFile.parsed,
        sourceType: 'upload',
        sourceName: stagedFile.file.name,
      })
    }
  }

  // Full-content Analyzing state
  if (analyzing) {
    return (
      <div className="mx-auto w-full max-w-6xl px-5 py-8 sm:px-8 sm:py-10 lg:px-12 lg:py-12">
        <section
          aria-live="polite"
          aria-busy="true"
          className="mx-auto flex min-h-[70vh] max-w-2xl flex-col items-center justify-center text-center"
        >
        <div className="glass hero-breathe card-selected relative flex h-40 w-40 items-center justify-center overflow-hidden">
          <span className="hero-scan-beam" aria-hidden="true" />
          <span className="pointer-events-none absolute top-0 left-0 h-4 w-4 border-t-2 border-l-2 border-accent" />
          <span className="pointer-events-none absolute top-0 right-0 h-4 w-4 border-t-2 border-r-2 border-accent" />
          <span className="pointer-events-none absolute bottom-0 left-0 h-4 w-4 border-b-2 border-l-2 border-accent" />
          <span className="pointer-events-none absolute bottom-0 right-0 h-4 w-4 border-b-2 border-r-2 border-accent" />
          <FileCsv size={64} weight="duotone" className="text-accent" aria-hidden="true" />
        </div>

        <h1 className="mt-10 font-heading text-2xl font-semibold tracking-tight text-text sm:text-3xl">
          Scoring network flows…
        </h1>
        <p className="mt-3 font-mono text-sm text-accent">{analyzingLabel}</p>
        <p className="mt-3 max-w-md text-sm text-muted">
          Running every active anomaly detector and calibrating FPR thresholds.
        </p>

        {showColdStartHint ? (
          <div className="mt-8 w-full max-w-lg text-left">
            <Alert
              variant="info"
              title="Waking up the analysis engine — the first request can take a few seconds."
            />
          </div>
        ) : null}

        <div className="mt-8">
          <SecondaryButton
            onClick={() => {
              abortRef.current?.abort()
              setAnalyzing(false)
              setShowColdStartHint(false)
            }}
          >
            Cancel
          </SecondaryButton>
        </div>
      </section>
      </div>
    )
  }

  return (
    <div className="mx-auto w-full max-w-6xl px-5 py-8 sm:px-8 sm:py-10 lg:px-12 lg:py-12">
    <section className="mx-auto flex min-h-[74vh] max-w-2xl flex-col items-center justify-center text-center">
      {/* Hidden file input */}
      <input
        ref={fileInputRef}
        id={fileInputId}
        type="file"
        accept=".csv,text/csv"
        onChange={handleFileInputChange}
        className="sr-only"
      />

      {/* 160px Hero Drop Zone */}
      <div
        onDragOver={(e) => {
          e.preventDefault()
          setIsDragging(true)
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault()
            fileInputRef.current?.click()
          }
        }}
        role="button"
        tabIndex={0}
        aria-label="Drop a CSV file here or press Enter to browse"
        className={`glass hero-breathe focus-ring group relative flex h-40 w-40 cursor-pointer items-center justify-center overflow-hidden transition-colors ${
          isDragging ? 'card-selected' : 'hover:border-accent/60'
        }`}
      >
        <span className="hero-scan-beam" aria-hidden="true" />
        {/* Square CSS corner brackets */}
        <span
          aria-hidden="true"
          className="pointer-events-none absolute top-0 left-0 h-4 w-4 border-t-2 border-l-2 border-accent"
        />
        <span
          aria-hidden="true"
          className="pointer-events-none absolute top-0 right-0 h-4 w-4 border-t-2 border-r-2 border-accent"
        />
        <span
          aria-hidden="true"
          className="pointer-events-none absolute bottom-0 left-0 h-4 w-4 border-b-2 border-l-2 border-accent"
        />
        <span
          aria-hidden="true"
          className="pointer-events-none absolute bottom-0 right-0 h-4 w-4 border-b-2 border-r-2 border-accent"
        />

        <FileCsv
          size={64}
          weight="duotone"
          className="text-accent transition-transform duration-300 group-hover:scale-105"
          aria-hidden="true"
        />
      </div>

      {/* Headline & Supporting Copy */}
      <div className="mt-10 space-y-4">
        <h1 className="font-heading text-3xl font-semibold tracking-tight text-text sm:text-4xl">
          Inspect network flows
        </h1>
        <p className="mx-auto max-w-lg text-base text-muted">
          Upload a CSV of network flows and all models will score it.
        </p>
      </div>

      {/* Validation or Run Error */}
      {validationError ? (
        <div className="mt-8 w-full text-left">
          <Alert variant="error" title="Invalid CSV file" description={validationError} />
        </div>
      ) : null}

      {runFailure ? (
        <div className="mt-8 w-full text-left">
          <Alert
            variant="error"
            title="Analysis failed"
            description={runFailure.message}
            items={runFailure.missing}
            action={
              <div className="flex flex-wrap gap-3">
                <PrimaryButton
                  onClick={handleRetry}
                  icon={<ArrowsClockwise size={16} weight="regular" />}
                >
                  Retry analysis
                </PrimaryButton>
                <SecondaryButton onClick={() => setRunFailure(null)}>Dismiss</SecondaryButton>
              </div>
            }
          />
        </div>
      ) : null}

      {/* Selected File State OR Primary Action */}
      {stagedFile ? (
        <div className="glass card-selected relative mt-8 w-full p-7 text-left sm:p-8">
          <span
            aria-hidden="true"
            className="absolute top-3 right-3 flex h-5 w-5 items-center justify-center border border-accent bg-accent text-accent-contrast"
          >
            <Check size={12} weight="bold" />
          </span>

          <div className="flex flex-col gap-6 sm:flex-row sm:items-center sm:justify-between">
            <div className="min-w-0 space-y-2 pr-8">
              <div className="flex flex-wrap items-center gap-2.5">
                <Badge variant="winner">CSV Ready</Badge>
                {stagedFile.parsed.hasLabel ? (
                  <Badge variant="neutral">Labels detected</Badge>
                ) : null}
              </div>
              <p className="truncate font-heading text-lg font-semibold text-text">
                {stagedFile.file.name}
              </p>
              <p className="font-mono text-xs text-muted">
                {stagedFile.parsed.rowCount.toLocaleString()} flows ·{' '}
                {formatFileSize(stagedFile.file.size)}
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-3 shrink-0">
              <PrimaryButton
                onClick={() =>
                  void executeAnalysis({
                    file: stagedFile.file,
                    parsed: stagedFile.parsed,
                    sourceType: 'upload',
                    sourceName: stagedFile.file.name,
                  })
                }
                icon={<Play size={16} weight="regular" />}
              >
                Analyze
              </PrimaryButton>
              <SecondaryButton
                onClick={() => {
                  setStagedFile(null)
                  setValidationError(null)
                  setRunFailure(null)
                }}
                icon={<Trash size={16} weight="regular" />}
              >
                Remove
              </SecondaryButton>
            </div>
          </div>
        </div>
      ) : (
        <div className="mt-8 flex flex-col items-center gap-4">
          <PrimaryButton
            loading={validatingFile}
            loadingText="Reading CSV…"
            onClick={() => fileInputRef.current?.click()}
            icon={<UploadSimple size={18} weight="regular" />}
          >
            Choose CSV file
          </PrimaryButton>
          <p className="font-mono text-xs text-muted">
            Drag &amp; drop supported · Max {MAX_UPLOAD_MB} MB / {MAX_ROWS.toLocaleString()} flows
          </p>
        </div>
      )}

      {/* Sample Picker Prompt */}
      <div className="mt-12 flex flex-col items-center gap-3 border-t border-border pt-8 w-full max-w-sm">
        <p className="text-sm text-muted">Not having something right now?</p>
        <SecondaryButton
          onClick={() => setSampleModalOpen(true)}
          icon={<Database size={16} weight="regular" />}
        >
          Pick a sample
        </SecondaryButton>
      </div>

      {/* Sample Picker Modal */}
      <Modal
        open={sampleModalOpen}
        onClose={() => setSampleModalOpen(false)}
        title="Pick a sample dataset"
        subtitle="Pre-packaged CIC-IDS-2017 traffic windows ready for immediate multi-model scoring."
        footer={
          <>
            <SecondaryButton onClick={() => setSampleModalOpen(false)}>Cancel</SecondaryButton>
            <PrimaryButton
              disabled={!selectedSampleId || samplesStatus !== 'ready'}
              onClick={() => void handleAnalyzeSample()}
              icon={<Play size={16} weight="regular" />}
            >
              Analyze sample
            </PrimaryButton>
          </>
        }
      >
        {sampleLoadError ? (
          <Alert variant="error" title="Failed to load samples" description={sampleLoadError} />
        ) : null}

        {samplesStatus === 'loading' ? (
          <div className="grid gap-6 sm:grid-cols-2">
            <div className="glass h-36 animate-pulse p-7" />
            <div className="glass h-36 animate-pulse p-7" />
          </div>
        ) : samples.length === 0 && samplesStatus === 'ready' ? (
          <Alert
            variant="warning"
            title="No sample datasets found"
            description="Add CSV files under public/samples/index.json or upload your own CSV."
          />
        ) : (
          <div
            role="radiogroup"
            aria-label="Sample datasets"
            className="grid gap-6 sm:grid-cols-2"
          >
            {samples.map((sample) => {
              const selected = sample.id === selectedSampleId
              return (
                <TiltCard
                  key={sample.id}
                  role="radio"
                  ariaChecked={selected}
                  selected={selected}
                  onClick={() => setSelectedSampleId(sample.id)}
                >
                  <div className="space-y-3 pr-6">
                    <span className="inline-block border border-border bg-surface px-2 py-0.5 font-mono text-xs text-muted">
                      {sample.rows.toLocaleString()} flows
                    </span>
                    <h3 className="font-heading text-base font-semibold text-text">
                      {sample.title}
                    </h3>
                    <p className="text-sm text-muted">{sample.description}</p>
                  </div>
                </TiltCard>
              )
            })}
          </div>
        )}
      </Modal>
    </section>
    </div>
  )
}
