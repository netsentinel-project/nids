import { PRIMARY_MODEL } from '../constants'
import type { ModelInfo } from '../types'

export interface WinnerSelection {
  modelId: string
  reason: 'api' | 'config' | 'fallback'
}

function hasExplicitWinnerFlag(model: ModelInfo): boolean {
  const raw = model as unknown as Record<string, unknown>
  return raw.winner === true || raw.is_winner === true || raw.primary === true
}

/**
 * Determine the winning model for an analysis run:
 * 1. Honor an explicit winner/primary flag if the API/manifest provides one.
 * 2. Match PRIMARY_MODEL (defaulting to Isolation Forest / 'iforest').
 * 3. Fallback to highest PR-AUC or the first available model.
 */
export function selectWinnerModel(
  modelIds: string[],
  modelsById: Map<string, ModelInfo>,
): WinnerSelection {
  if (modelIds.length === 0) {
    return { modelId: '', reason: 'fallback' }
  }

  for (const id of modelIds) {
    const info = modelsById.get(id)
    if (info && hasExplicitWinnerFlag(info)) {
      return { modelId: id, reason: 'api' }
    }
  }

  const target = PRIMARY_MODEL.toLowerCase()
  const configMatches = modelIds.filter((id) => {
    const info = modelsById.get(id)
    const alg = info?.algorithm.toLowerCase() ?? ''
    return alg === target || id.toLowerCase().startsWith(target)
  })

  if (configMatches.length > 0) {
    const sorted = [...configMatches].sort((a, b) => {
      const aPr = modelsById.get(a)?.metrics?.pr_auc ?? -1
      const bPr = modelsById.get(b)?.metrics?.pr_auc ?? -1
      if (aPr !== bPr) return bPr - aPr
      if (a.endsWith('-p1') && !b.endsWith('-p1')) return -1
      if (!a.endsWith('-p1') && b.endsWith('-p1')) return 1
      return a.localeCompare(b)
    })
    return { modelId: sorted[0], reason: 'config' }
  }

  const byMetrics = [...modelIds].sort((a, b) => {
    const aPr = modelsById.get(a)?.metrics?.pr_auc ?? -1
    const bPr = modelsById.get(b)?.metrics?.pr_auc ?? -1
    return bPr - aPr
  })

  return { modelId: byMetrics[0], reason: 'fallback' }
}

export function formatModelName(id: string, algorithm?: string): string {
  const alg = (algorithm || id).toLowerCase()
  if (alg === 'iforest' || id.toLowerCase().startsWith('iforest')) {
    return 'Isolation Forest'
  }
  if (alg === 'lof' || id.toLowerCase().startsWith('lof')) {
    return 'Local Outlier Factor'
  }
  if (alg === 'maha' || id.toLowerCase().startsWith('maha')) {
    return 'Mahalanobis Distance'
  }
  if (alg === 'gmm' || id.toLowerCase().startsWith('gmm')) {
    return 'Gaussian Mixture Model'
  }
  if (alg === 'stub' || id.toLowerCase().startsWith('stub')) {
    return `Demo Detector (${id})`
  }
  return id
}
