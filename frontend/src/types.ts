export type SensitivityKey = 'fpr_1pct' | 'fpr_0_1pct'

export type ApiStatus = 'checking' | 'waking' | 'online' | 'unreachable'

export interface HealthResponse {
  status: string
  stub: boolean
  models: string[]
}

export interface Thresholds {
  fpr_1pct: number
  fpr_0_1pct: number
}

export interface RealizedFpr {
  fpr_1pct: number
  fpr_0_1pct: number
}

export interface PerFamilyMetric {
  n: number
  recall_at_fpr_1pct: number
  recall_at_fpr_0_1pct: number
}

export interface ModelMetrics {
  pr_auc: number
  recall_at_fpr_1pct: number
  recall_at_fpr_0_1pct: number
  realized_fpr: RealizedFpr
  per_family: Record<string, PerFamilyMetric>
  attempted: PerFamilyMetric
}

export interface ModelCost {
  train_seconds: number
  inference_ms_per_1k_rows: number
  model_size_mb: number
  peak_ram_mb: number
}

export interface ModelHardware {
  where: string
  cpu: string
  cores: number
  ram_gb: number
}

export interface ModelInfo {
  id: string
  algorithm: string
  preprocessing: string
  stub: boolean
  thresholds: Thresholds
  metrics: ModelMetrics | null
  cost: ModelCost | null
  hardware: ModelHardware | null
}

export interface ModelsResponse {
  stub: boolean
  models: ModelInfo[]
}

export interface SkippedRow {
  row: number
  reason: string
}

export interface ModelFlags {
  fpr_1pct: number[]
  fpr_0_1pct: number[]
}

export interface ModelSummary {
  flagged_fpr_1pct: number
  flagged_fpr_0_1pct: number
}

export interface ModelPrediction {
  scores: number[]
  flags: ModelFlags
  summary: ModelSummary
}

export interface PredictResponse {
  rows: number
  valid_rows: number
  skipped: SkippedRow[]
  row_index: number[]
  models: Record<string, ModelPrediction>
}

export interface SampleEntry {
  id: string
  title: string
  description: string
  file: string
  rows: number
}

export interface ParsedCsvMetadata {
  rowCount: number
  hasLabel: boolean
  hasFamily: boolean
  labelsByRow: string[]
  familiesByRow: string[]
}

export interface SelectedData {
  source: 'sample' | 'upload'
  name: string
  file: File
  sample?: SampleEntry
  parsed: ParsedCsvMetadata
}
