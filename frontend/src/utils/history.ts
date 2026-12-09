import { HISTORY_MAX_FLOWS_PER_RUN, HISTORY_MAX_RUNS, HISTORY_STORAGE_KEY } from '../constants'
import type { AnalysisRun } from '../types'

interface HistoryPayloadV1 {
  version: 1
  runs: AnalysisRun[]
}

function isValidRun(item: unknown): item is AnalysisRun {
  if (!item || typeof item !== 'object') return false
  const run = item as Partial<AnalysisRun>
  return (
    run.version === 1 &&
    typeof run.id === 'string' &&
    typeof run.createdAt === 'string' &&
    typeof run.sourceName === 'string' &&
    typeof run.validRows === 'number' &&
    typeof run.winnerModelId === 'string' &&
    Array.isArray(run.models) &&
    Array.isArray(run.flows)
  )
}

export function loadHistoryRuns(): AnalysisRun[] {
  try {
    const raw = window.localStorage.getItem(HISTORY_STORAGE_KEY)
    if (!raw) return []
    const parsed: unknown = JSON.parse(raw)
    if (
      !parsed ||
      typeof parsed !== 'object' ||
      (parsed as Partial<HistoryPayloadV1>).version !== 1 ||
      !Array.isArray((parsed as Partial<HistoryPayloadV1>).runs)
    ) {
      return []
    }
    return (parsed as HistoryPayloadV1).runs
      .filter(isValidRun)
      .slice(0, HISTORY_MAX_RUNS)
  } catch {
    return []
  }
}

function persistRuns(runs: AnalysisRun[]): void {
  const trimmed = runs.slice(0, HISTORY_MAX_RUNS)
  const payload: HistoryPayloadV1 = { version: 1, runs: trimmed }
  try {
    window.localStorage.setItem(HISTORY_STORAGE_KEY, JSON.stringify(payload))
  } catch {
    // QuotaExceededError or restricted storage: progressively evict oldest runs
    let candidate = [...trimmed]
    while (candidate.length > 1) {
      candidate = candidate.slice(0, candidate.length - 1)
      try {
        window.localStorage.setItem(
          HISTORY_STORAGE_KEY,
          JSON.stringify({ version: 1, runs: candidate }),
        )
        return
      } catch {
        // continue evicting
      }
    }
    // Last-resort: keep summary of newest run without flow rows
    if (candidate.length === 1) {
      try {
        const compactNewest: AnalysisRun = {
          ...candidate[0],
          flows: [],
          flowsTruncated: candidate[0].validRows > 0,
        }
        window.localStorage.setItem(
          HISTORY_STORAGE_KEY,
          JSON.stringify({ version: 1, runs: [compactNewest] }),
        )
      } catch {
        // Ignore if storage is completely unavailable
      }
    }
  }
}

export function saveHistoryRun(run: AnalysisRun): AnalysisRun[] {
  const existing = loadHistoryRuns().filter((item) => item.id !== run.id)
  const boundedRun: AnalysisRun = {
    ...run,
    flows: run.flows.slice(0, HISTORY_MAX_FLOWS_PER_RUN),
    flowsTruncated: run.validRows > Math.min(run.flows.length, HISTORY_MAX_FLOWS_PER_RUN),
  }
  const updated = [boundedRun, ...existing].slice(0, HISTORY_MAX_RUNS)
  persistRuns(updated)
  return updated
}

export function getHistoryRunById(id: string): AnalysisRun | null {
  const runs = loadHistoryRuns()
  return runs.find((run) => run.id === id) ?? null
}

export function deleteHistoryRun(id: string): AnalysisRun[] {
  const updated = loadHistoryRuns().filter((run) => run.id !== id)
  persistRuns(updated)
  return updated
}

export function clearHistoryRuns(): void {
  try {
    window.localStorage.removeItem(HISTORY_STORAGE_KEY)
  } catch {
    // Ignore storage errors
  }
}
