export const REPO_URL = 'https://github.com/netsentinel-project/nids'
export const DEFAULT_API_URL = 'http://localhost:8000'
export const WAKEUP_DELAY_MS = 2000
export const COLD_START_NOTICE_MS = 4000

/**
 * Fallback winning algorithm/model prefix when GET /models does not expose
 * an explicit winner/primary flag.
 */
export const PRIMARY_MODEL = 'iforest'

/** Client-side upload validation aligned with api/app/config.py */
export const MAX_UPLOAD_MB = 5
export const MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
export const MAX_ROWS = 5000

export const HISTORY_STORAGE_KEY = 'nids:history:v1'
export const HISTORY_MAX_RUNS = 20
export const HISTORY_MAX_FLOWS_PER_RUN = 500

export const THEME_STORAGE_KEY = 'nids:theme:v1'
export const TABLE_PAGE_SIZE = 25
