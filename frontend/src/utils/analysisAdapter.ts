import { HISTORY_MAX_FLOWS_PER_RUN } from '../constants'
import type {
  AnalysisRun,
  ModelInfo,
  ParsedCsvMetadata,
  PredictResponse,
  SavedFlowRow,
  SavedModelAggregate,
  SensitivityKey,
} from '../types'
import { selectWinnerModel } from './winner'

function generateRunId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID().slice(0, 12)
  }
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`
}

function computeAgreement(
  winnerFlags: number[],
  otherFlags: number[],
  total: number,
): number {
  if (total === 0) return 100
  let matches = 0
  for (let i = 0; i < total; i += 1) {
    if (winnerFlags[i] === otherFlags[i]) matches += 1
  }
  return (matches / total) * 100
}

export interface BuildAnalysisRunParams {
  response: PredictResponse
  modelsInfo: ModelInfo[]
  parsedCsv: ParsedCsvMetadata
  sourceType: 'upload' | 'sample'
  sourceName: string
  sampleId?: string
  isStub: boolean
  requestLatencyMs: number
}

export function buildAnalysisRun({
  response,
  modelsInfo,
  parsedCsv,
  sourceType,
  sourceName,
  sampleId,
  isStub,
  requestLatencyMs,
}: BuildAnalysisRunParams): AnalysisRun {
  const modelsById = new Map(modelsInfo.map((m) => [m.id, m]))
  const responseModelIds = Object.keys(response.models)
  const winnerSelection = selectWinnerModel(responseModelIds, modelsById)
  const winnerId = winnerSelection.modelId
  const winnerPred = response.models[winnerId]

  const orderedIds = [
    ...(winnerId ? [winnerId] : []),
    ...responseModelIds.filter((id) => id !== winnerId),
  ]

  const models: SavedModelAggregate[] = orderedIds.map((id) => {
    const pred = response.models[id]
    const meta = modelsById.get(id)
    const n = response.valid_rows
    const agreement1 =
      id === winnerId || !winnerPred
        ? 100
        : computeAgreement(winnerPred.flags.fpr_1pct, pred.flags.fpr_1pct, n)
    const agreement01 =
      id === winnerId || !winnerPred
        ? 100
        : computeAgreement(winnerPred.flags.fpr_0_1pct, pred.flags.fpr_0_1pct, n)

    return {
      id,
      algorithm: meta?.algorithm ?? (isStub ? 'stub' : id),
      preprocessing: meta?.preprocessing ?? 'none',
      stub: meta?.stub ?? isStub,
      thresholds: meta?.thresholds ?? { fpr_1pct: 0.8, fpr_0_1pct: 0.95 },
      flagged_fpr_1pct: pred.summary.flagged_fpr_1pct,
      flagged_fpr_0_1pct: pred.summary.flagged_fpr_0_1pct,
      agreement_fpr_1pct: agreement1,
      agreement_fpr_0_1pct: agreement01,
      inferenceMsPer1kRows: meta?.cost?.inference_ms_per_1k_rows ?? null,
      prAuc: meta?.metrics?.pr_auc ?? null,
      recallAt1Pct: meta?.metrics?.recall_at_fpr_1pct ?? null,
    }
  })

  const positions = response.row_index.map((_, pos) => pos)
  if (winnerPred) {
    positions.sort((a, b) => winnerPred.scores[b] - winnerPred.scores[a])
  }

  const keptPositions = positions.slice(0, HISTORY_MAX_FLOWS_PER_RUN)
  const flows: SavedFlowRow[] = keptPositions.map((pos) => {
    const csvRow = response.row_index[pos]
    const scores: Record<string, number> = {}
    const flags1: Record<string, number> = {}
    const flags01: Record<string, number> = {}

    for (const id of orderedIds) {
      const pred = response.models[id]
      scores[id] = pred.scores[pos]
      flags1[id] = pred.flags.fpr_1pct[pos]
      flags01[id] = pred.flags.fpr_0_1pct[pos]
    }

    return {
      csvRow,
      winnerScore: winnerPred ? winnerPred.scores[pos] : 0,
      scores,
      flags: { fpr_1pct: flags1, fpr_0_1pct: flags01 },
      ...(parsedCsv.hasLabel ? { label: parsedCsv.labelsByRow[csvRow] ?? '' } : {}),
      ...(parsedCsv.hasFamily ? { family: parsedCsv.familiesByRow[csvRow] ?? '' } : {}),
    }
  })

  return {
    version: 1,
    id: generateRunId(),
    createdAt: new Date().toISOString(),
    sourceType,
    sourceName,
    sampleId,
    isStub,
    totalRows: response.rows,
    validRows: response.valid_rows,
    skippedCount: response.skipped.length,
    skippedPreview: response.skipped.slice(0, 10),
    requestLatencyMs: Math.max(1, Math.round(requestLatencyMs)),
    winnerModelId: winnerId,
    winnerReason: winnerSelection.reason,
    hasLabels: parsedCsv.hasLabel,
    hasFamily: parsedCsv.hasFamily,
    models,
    flows,
    flowsTruncated: response.valid_rows > flows.length,
  }
}

export function getFlaggedCount(
  model: SavedModelAggregate,
  sensitivity: SensitivityKey,
): number {
  return sensitivity === 'fpr_1pct' ? model.flagged_fpr_1pct : model.flagged_fpr_0_1pct
}

export function getAgreementPct(
  model: SavedModelAggregate,
  sensitivity: SensitivityKey,
): number {
  return sensitivity === 'fpr_1pct'
    ? model.agreement_fpr_1pct
    : model.agreement_fpr_0_1pct
}

export function getEstimatedLatencyMs(
  model: SavedModelAggregate | undefined,
  validRows: number,
): number | null {
  if (!model || model.inferenceMsPer1kRows === null) return null
  return (validRows / 1000) * model.inferenceMsPer1kRows
}
