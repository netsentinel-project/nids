import {
  ArrowRight,
  ArrowsClockwise,
  ChartBar,
  Check,
  Cpu,
  FileCsv,
  Play,
  Trash,
  UploadSimple,
} from '@phosphor-icons/react'
import {
  useCallback,
  useEffect,
  useId,
  useRef,
  useState,
  type ChangeEvent,
  type CSSProperties,
  type ReactNode,
} from 'react'
import { useNavigate, useOutletContext } from 'react-router-dom'
import { ApiError, getModels, predict } from '../api'
import { Alert } from '../components/ui/Alert'
import { Badge } from '../components/ui/Badge'
import { DropOverlay } from '../components/ui/DropOverlay'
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
import { formatModelName } from '../utils/winner'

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

const CSV_MIME_TYPES = ['text/csv', 'application/csv', 'application/vnd.ms-excel']

function isCsvFile(file: File): boolean {
  return (
    file.name.toLowerCase().endsWith('.csv') || CSV_MIME_TYPES.includes(file.type.toLowerCase())
  )
}

function dragHasFiles(event: DragEvent): boolean {
  return Array.from(event.dataTransfer?.types ?? []).includes('Files')
}

/** True only when the browser exposes a MIME type during drag and it is clearly not CSV. */
function dragLooksInvalid(event: DragEvent): boolean {
  const item = event.dataTransfer?.items?.[0]
  if (!item || item.kind !== 'file' || !item.type) return false
  return !CSV_MIME_TYPES.includes(item.type.toLowerCase())
}

const LIMITS_LABEL = `CSV · max ${MAX_UPLOAD_MB} MB · ${MAX_ROWS.toLocaleString()} flows`

const STEPS: Array<{ icon: ReactNode; title: string; body: string }> = [
  {
    icon: <UploadSimple size={20} weight="duotone" />,
    title: 'Upload flows',
    body: `A CICFlowMeter-style CSV with up to ${MAX_ROWS.toLocaleString()} rows.`,
  },
  {
    icon: <Cpu size={20} weight="duotone" />,
    title: 'Score every flow',
    body: 'Each detector, trained only on benign traffic, rates how unusual each flow is.',
  },
  {
    icon: <ChartBar size={20} weight="duotone" />,
    title: 'Compare verdicts',
    body: 'Flag flows at a 1% or 0.1% false-positive rate and see where models agree.',
  },
]

function CornerBrackets({ grow = false }: { grow?: boolean }) {
  const size = grow
    ? 'h-4 w-4 transition-[width,height] duration-300 group-hover:h-7 group-hover:w-7'
    : 'h-4 w-4'
  return (
    <>
      <span
        aria-hidden="true"
        className={`pointer-events-none absolute top-0 left-0 border-t-2 border-l-2 border-accent ${size}`}
      />
      <span
        aria-hidden="true"
        className={`pointer-events-none absolute top-0 right-0 border-t-2 border-r-2 border-accent ${size}`}
      />
      <span
        aria-hidden="true"
        className={`pointer-events-none absolute bottom-0 left-0 border-b-2 border-l-2 border-accent ${size}`}
      />
      <span
        aria-hidden="true"
        className={`pointer-events-none absolute bottom-0 right-0 border-b-2 border-r-2 border-accent ${size}`}
      />
    </>
  )
}

export function NewPage() {
  const navigate = useNavigate()
  const api = useOutletContext<ApiContextState>()

  const fileInputId = useId()
  const fileInputRef = useRef<HTMLInputElement | null>(null)
  const abortRef = useRef<AbortController | null>(null)

  const [isDragging, setIsDragging] = useState(false)
  const [dragInvalid, setDragInvalid] = useState(false)
  const dragDepthRef = useRef(0)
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

  // Page-wide drag & drop. A depth counter avoids flicker when the cursor
  // crosses child elements (each fires its own dragenter/dragleave).
  useEffect(() => {
    if (analyzing) return

    function reset() {
      dragDepthRef.current = 0
      setIsDragging(false)
      setDragInvalid(false)
    }
    function onDragEnter(event: DragEvent) {
      if (!dragHasFiles(event)) return
      event.preventDefault()
      dragDepthRef.current += 1
      if (dragDepthRef.current === 1) {
        setIsDragging(true)
        setDragInvalid(dragLooksInvalid(event))
      }
    }
    function onDragOver(event: DragEvent) {
      if (!dragHasFiles(event)) return
      event.preventDefault()
      if (event.dataTransfer) event.dataTransfer.dropEffect = 'copy'
    }
    function onDragLeave(event: DragEvent) {
      if (!dragHasFiles(event)) return
      dragDepthRef.current = Math.max(0, dragDepthRef.current - 1)
      if (dragDepthRef.current === 0) reset()
    }
    function onDrop(event: DragEvent) {
      if (!dragHasFiles(event)) return
      event.preventDefault()
      reset()
      const file = event.dataTransfer?.files?.[0]
      if (file) void validateAndStageFile(file)
    }

    window.addEventListener('dragenter', onDragEnter)
    window.addEventListener('dragover', onDragOver)
    window.addEventListener('dragleave', onDragLeave)
    window.addEventListener('drop', onDrop)
    return () => {
      window.removeEventListener('dragenter', onDragEnter)
      window.removeEventListener('dragover', onDragOver)
      window.removeEventListener('dragleave', onDragLeave)
      window.removeEventListener('drop', onDrop)
      dragDepthRef.current = 0
    }
  }, [analyzing, validateAndStageFile])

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

  const showDetectorSkeleton = api.modelsLoading && api.models.length === 0
  const showDetectors =
    api.status !== 'unreachable' && (showDetectorSkeleton || api.models.length > 0)

  // Full-content Analyzing state
  if (analyzing) {
    return (
      <div className="mx-auto w-full max-w-6xl px-5 py-8 sm:px-8 sm:py-10 lg:px-12 lg:py-12">
        <section
          aria-live="polite"
          aria-busy="true"
          className="mx-auto flex min-h-[70vh] max-w-2xl flex-col items-center justify-center text-center"
        >
          <div className="glass hero-breathe card-selected relative flex h-44 w-full max-w-md items-center justify-center overflow-hidden">
            <span className="hero-scan-beam is-fast" aria-hidden="true" />
            <CornerBrackets />
            <FileCsv size={64} weight="duotone" className="text-accent" aria-hidden="true" />
          </div>
          <div
            aria-hidden="true"
            className="progress-indeterminate mt-5 h-0.5 w-full max-w-md bg-surface-strong"
          />

          <h1 className="mt-10 font-heading text-2xl font-semibold tracking-tight text-text sm:text-3xl">
            Scoring network flows…
          </h1>
          <p className="mt-3 font-mono text-sm text-accent">{analyzingLabel}</p>
          <p className="mt-3 max-w-md text-sm text-muted">
            Running every active anomaly detector and calibrating FPR thresholds.
          </p>

          {showColdStartHint ? (
            <div className="animate-rise mt-8 w-full max-w-lg text-left">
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
    <div className="mx-auto w-full max-w-6xl px-5 py-8 sm:px-8 sm:py-10 lg:px-12 lg:py-16">
      <DropOverlay active={isDragging} invalid={dragInvalid} limitsLabel={LIMITS_LABEL} />

      {/* Hidden file input */}
      <input
        ref={fileInputRef}
        id={fileInputId}
        type="file"
        accept=".csv,text/csv"
        onChange={handleFileInputChange}
        className="sr-only"
      />

      <section className="mx-auto flex max-w-3xl flex-col items-center text-center">
        <span className="font-mono text-[11px] uppercase tracking-[0.18em] text-muted">
          CIC-IDS-2017 · benign-trained anomaly detection
        </span>
        <h1 className="mt-4 font-heading text-3xl font-semibold tracking-tight text-text sm:text-4xl">
          Inspect network flows
        </h1>
        <p className="mt-3 max-w-lg text-base text-muted">
          Upload a CSV of network flows and every detector will score it side by side.
        </p>

        {/* Hero drop zone (the whole page also accepts drops) */}
        <div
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
          aria-busy={validatingFile}
          className={`glass hero-breathe focus-ring group relative mt-10 flex h-56 w-full max-w-xl cursor-pointer flex-col items-center justify-center gap-4 overflow-hidden px-8 transition-[border-color,scale] duration-300 ${
            isDragging ? 'card-selected scale-[1.02]' : 'hover:border-accent/60'
          }`}
        >
          <span
            className={`hero-scan-beam ${isDragging || validatingFile ? 'is-fast' : ''}`}
            aria-hidden="true"
          />
          <span
            aria-hidden="true"
            className="pointer-events-none absolute inset-3 border border-dashed border-accent/25 transition-colors duration-300 group-hover:border-accent/45"
          />
          <CornerBrackets grow />

          <FileCsv
            size={56}
            weight="duotone"
            className="relative text-accent transition-transform duration-300 group-hover:-translate-y-1"
            aria-hidden="true"
          />
          <div className="relative space-y-1.5">
            <p className="font-heading text-base font-medium text-text">
              {validatingFile ? (
                'Reading CSV…'
              ) : (
                <>
                  Drop a CSV here or{' '}
                  <span className="text-accent underline decoration-accent/40 underline-offset-4 group-hover:decoration-accent">
                    browse
                  </span>
                </>
              )}
            </p>
            <p className="font-mono text-xs text-muted">{LIMITS_LABEL}</p>
          </div>
        </div>

        {/* Validation or Run Error */}
        {validationError ? (
          <div className="animate-rise mt-8 w-full text-left">
            <Alert variant="error" title="Invalid CSV file" description={validationError} />
          </div>
        ) : null}

        {runFailure ? (
          <div className="animate-rise mt-8 w-full text-left">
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

        {/* Selected File State */}
        {stagedFile ? (
          <div
            key={stagedFile.file.name + stagedFile.file.lastModified}
            className="glass card-selected animate-rise relative mt-8 w-full p-7 text-left sm:p-8"
          >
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

              <div className="flex shrink-0 flex-wrap items-center gap-3">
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
        ) : null}

        {/* Primary actions */}
        <div className="mt-8 flex flex-col items-center gap-3 sm:flex-row sm:gap-5">
          {stagedFile ? null : (
            <PrimaryButton
              loading={validatingFile}
              loadingText="Reading CSV…"
              onClick={() => fileInputRef.current?.click()}
              icon={<UploadSimple size={18} weight="regular" />}
            >
              Choose CSV file
            </PrimaryButton>
          )}
          <button
            type="button"
            onClick={() => setSampleModalOpen(true)}
            className="focus-ring group inline-flex min-h-[44px] cursor-pointer items-center gap-2 px-2 font-heading text-sm font-medium text-muted transition-colors hover:text-accent"
          >
            <span>or try a sample dataset</span>
            <ArrowRight
              size={14}
              weight="regular"
              aria-hidden="true"
              className="transition-transform duration-300 group-hover:translate-x-1"
            />
          </button>
        </div>
      </section>

      {/* How it works + live detectors */}
      <section aria-labelledby="how-heading" className="mx-auto mt-16 max-w-4xl border-t border-border pt-10">
        <h2
          id="how-heading"
          className="font-mono text-[11px] uppercase tracking-[0.18em] text-muted"
        >
          How it works
        </h2>
        <ol className="relative mt-6 grid gap-8 sm:grid-cols-3 sm:gap-6">
          <span
            aria-hidden="true"
            className="connector-draw absolute top-5 right-10 left-5 hidden h-px bg-linear-to-r from-accent/60 via-accent/25 to-transparent sm:block"
          />
          {STEPS.map((step, i) => (
            <li key={step.title} className="stagger relative" style={{ '--i': i } as CSSProperties}>
              <span
                aria-hidden="true"
                className="relative z-10 flex h-10 w-10 items-center justify-center border border-accent/45 bg-surface-solid text-accent"
              >
                {step.icon}
              </span>
              <p className="mt-4 font-mono text-[11px] text-accent">0{i + 1}</p>
              <h3 className="mt-1 font-heading text-base font-semibold text-text">{step.title}</h3>
              <p className="mt-1.5 text-sm text-muted">{step.body}</p>
            </li>
          ))}
        </ol>

        {showDetectors ? (
          <div className="mt-12">
            <h2 className="font-mono text-[11px] uppercase tracking-[0.18em] text-muted">
              Active detectors
            </h2>
            <ul className="mt-4 flex flex-wrap gap-3">
              {showDetectorSkeleton
                ? [0, 1, 2].map((i) => (
                    <li
                      key={i}
                      aria-hidden="true"
                      className="h-11 w-44 animate-pulse border border-border bg-surface"
                    />
                  ))
                : api.models.map((model, i) => (
                    <li
                      key={model.id}
                      className="stagger inline-flex items-center gap-2.5 border border-border bg-surface px-3.5 py-2.5"
                      style={{ '--i': i } as CSSProperties}
                    >
                      <span aria-hidden="true" className="relative flex h-2 w-2">
                        <span className="absolute inset-0 animate-ping bg-benign opacity-60 motion-reduce:animate-none" />
                        <span className="relative h-2 w-2 bg-benign" />
                      </span>
                      <span className="font-heading text-sm font-medium text-text">
                        {formatModelName(model.id, model.algorithm)}
                      </span>
                      <span className="font-mono text-[11px] text-muted">{model.preprocessing}</span>
                    </li>
                  ))}
            </ul>
          </div>
        ) : null}
      </section>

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
          <div role="radiogroup" aria-label="Sample datasets" className="grid gap-6 sm:grid-cols-2">
            {samples.map((sample, i) => {
              const selected = sample.id === selectedSampleId
              return (
                <div key={sample.id} className="stagger" style={{ '--i': i } as CSSProperties}>
                  <TiltCard
                    role="radio"
                    ariaChecked={selected}
                    selected={selected}
                    onClick={() => setSelectedSampleId(sample.id)}
                    className="h-full"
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
                </div>
              )
            })}
          </div>
        )}
      </Modal>
    </div>
  )
}
