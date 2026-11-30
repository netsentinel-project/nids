import { useEffect, useId, useRef, useState, type ChangeEvent, type DragEvent } from 'react'
import type { SampleEntry, SelectedData } from '../types'
import { parseCsvMetadata } from '../utils/csv'

interface DataStepProps {
  selectedData: SelectedData | null
  onSelectData: (data: SelectedData | null) => void
}

type DataTab = 'samples' | 'upload'

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

export function DataStep({ selectedData, onSelectData }: DataStepProps) {
  const [activeTab, setActiveTab] = useState<DataTab>('samples')
  const [samples, setSamples] = useState<SampleEntry[]>([])
  const [samplesStatus, setSamplesStatus] = useState<'loading' | 'ready' | 'empty'>('loading')
  const [loadingSampleId, setLoadingSampleId] = useState<string | null>(null)
  const [isDragging, setIsDragging] = useState(false)
  const [dataError, setDataError] = useState<string | null>(null)

  const fileInputId = useId()
  const fileInputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    const controller = new AbortController()

    async function loadSamples() {
      try {
        const res = await fetch('/samples/index.json', { signal: controller.signal })
        if (!res.ok) {
          setSamplesStatus('empty')
          return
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
        setSamples(valid)
        setSamplesStatus(valid.length > 0 ? 'ready' : 'empty')
      } catch (err) {
        if ((err as Error).name !== 'AbortError') {
          setSamplesStatus('empty')
        }
      }
    }

    void loadSamples()
    return () => controller.abort()
  }, [])

  async function handleSelectSample(sample: SampleEntry) {
    setDataError(null)
    setLoadingSampleId(sample.id)
    try {
      const res = await fetch(`/samples/${encodeURIComponent(sample.file)}`)
      if (!res.ok) {
        throw new Error(`Could not load sample file (${res.status})`)
      }
      const text = await res.text()
      const file = new File([text], sample.file, { type: 'text/csv' })
      const parsed = await parseCsvMetadata(file)
      onSelectData({
        source: 'sample',
        name: sample.title,
        file,
        sample,
        parsed,
      })
    } catch (err) {
      setDataError((err as Error).message || 'Failed to load sample CSV')
    } finally {
      setLoadingSampleId(null)
    }
  }

  async function handleChosenFile(file: File) {
    setDataError(null)
    if (!file.name.toLowerCase().endsWith('.csv') && file.type !== 'text/csv') {
      setDataError('Please choose a .csv file.')
      return
    }
    try {
      const parsed = await parseCsvMetadata(file)
      onSelectData({
        source: 'upload',
        name: file.name,
        file,
        parsed,
      })
    } catch (err) {
      setDataError((err as Error).message || 'Could not read CSV file.')
    }
  }

  function handleFileInputChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    if (file) {
      void handleChosenFile(file)
    }
    event.target.value = ''
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault()
    setIsDragging(false)
    const file = event.dataTransfer.files?.[0]
    if (file) {
      void handleChosenFile(file)
    }
  }

  return (
    <section
      aria-labelledby="step-data-heading"
      className="rounded-xl border border-slate-200 bg-white p-5 sm:p-6"
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <h2 id="step-data-heading" className="text-base font-semibold text-slate-900">
          Step 1 — Choose data
        </h2>

        <div
          role="tablist"
          aria-label="Data source"
          className="inline-flex rounded-lg border border-slate-200 bg-slate-100 p-1 self-start"
        >
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'samples'}
            onClick={() => setActiveTab('samples')}
            className={`rounded-md px-3 py-1.5 text-sm font-medium transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600 ${
              activeTab === 'samples'
                ? 'bg-white text-slate-900 shadow-xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Samples
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'upload'}
            onClick={() => setActiveTab('upload')}
            className={`rounded-md px-3 py-1.5 text-sm font-medium transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600 ${
              activeTab === 'upload'
                ? 'bg-white text-slate-900 shadow-xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Upload
          </button>
        </div>
      </div>

      {activeTab === 'samples' ? (
        <div role="tabpanel" className="mt-4">
          {samplesStatus === 'loading' ? (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              <div className="h-24 animate-pulse rounded-lg border border-slate-200 bg-slate-100" />
            </div>
          ) : samplesStatus === 'empty' ? (
            <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 px-4 py-6 text-center text-sm text-slate-600">
              No samples available yet
            </div>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {samples.map((sample) => {
                const isSelected =
                  selectedData?.source === 'sample' && selectedData.sample?.id === sample.id
                const isLoading = loadingSampleId === sample.id
                return (
                  <button
                    key={sample.id}
                    type="button"
                    onClick={() => void handleSelectSample(sample)}
                    disabled={isLoading}
                    aria-pressed={isSelected}
                    className={`flex flex-col items-start rounded-lg border p-4 text-left transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600 ${
                      isSelected
                        ? 'border-indigo-600 bg-indigo-50/60 ring-1 ring-indigo-600'
                        : 'border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50'
                    }`}
                  >
                    <div className="flex w-full items-start justify-between gap-2">
                      <span className="text-sm font-semibold text-slate-900">{sample.title}</span>
                      <span className="shrink-0 rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium tabular-nums text-slate-700">
                        {sample.rows} rows
                      </span>
                    </div>
                    <p className="mt-1.5 text-xs leading-relaxed text-slate-600">
                      {sample.description}
                    </p>
                    <span className="mt-3 text-xs font-medium text-indigo-700">
                      {isLoading
                        ? 'Loading sample…'
                        : isSelected
                          ? 'Selected'
                          : 'Use this sample'}
                    </span>
                  </button>
                )
              })}
            </div>
          )}
        </div>
      ) : (
        <div role="tabpanel" className="mt-4">
          <div
            onDragOver={(e) => {
              e.preventDefault()
              setIsDragging(true)
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={handleDrop}
            className={`flex flex-col items-center justify-center rounded-lg border-2 border-dashed px-4 py-8 text-center transition ${
              isDragging
                ? 'border-indigo-500 bg-indigo-50/70'
                : 'border-slate-300 bg-slate-50/70 hover:border-slate-400'
            }`}
          >
            <svg
              className="h-8 w-8 text-slate-400"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.75"
              aria-hidden="true"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M12 16V4m0 0-4 4m4-4 4 4M4 16v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"
              />
            </svg>
            <p className="mt-2 text-sm font-medium text-slate-900">
              Drag and drop a CSV file here
            </p>
            <p className="mt-1 text-xs text-slate-600">
              Up to 5 MB and 5,000 rows. Extra columns such as label or family are kept locally for display.
            </p>
            <input
              ref={fileInputRef}
              id={fileInputId}
              type="file"
              accept=".csv,text/csv"
              onChange={handleFileInputChange}
              className="sr-only"
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="mt-4 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-800 transition hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
            >
              Browse CSV file
            </button>
          </div>
        </div>
      )}

      {dataError ? (
        <p role="alert" className="mt-3 text-sm font-medium text-rose-700">
          {dataError}
        </p>
      ) : null}

      {selectedData ? (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-slate-700">
            <span className="font-medium text-slate-900">{selectedData.name}</span>
            <span className="tabular-nums text-xs text-slate-600">
              {selectedData.parsed.rowCount.toLocaleString()} rows ·{' '}
              {formatFileSize(selectedData.file.size)}
            </span>
            {selectedData.parsed.hasLabel ? (
              <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-700">
                label column detected
              </span>
            ) : null}
          </div>
          <button
            type="button"
            onClick={() => onSelectData(null)}
            className="text-xs font-medium text-slate-600 underline underline-offset-2 hover:text-slate-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
          >
            Clear selection
          </button>
        </div>
      ) : null}
    </section>
  )
}
