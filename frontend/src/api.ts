import { DEFAULT_API_URL } from './constants'
import type { HealthResponse, ModelsResponse, PredictResponse } from './types'

const API_BASE = (import.meta.env.VITE_API_URL || DEFAULT_API_URL).replace(/\/+$/, '')

export class ApiError extends Error {
  status: number
  missing?: string[]

  constructor(status: number, message: string, missing?: string[]) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.missing = missing
  }
}

async function parseErrorResponse(res: Response): Promise<ApiError> {
  let message = `Request failed (${res.status})`
  let missing: string[] | undefined

  try {
    const body: unknown = await res.json()
    if (body && typeof body === 'object' && 'detail' in body) {
      const detail = (body as { detail: unknown }).detail
      if (typeof detail === 'string') {
        message = detail
      } else if (detail && typeof detail === 'object') {
        const detailObj = detail as { message?: unknown; missing?: unknown }
        if (typeof detailObj.message === 'string') {
          message = detailObj.message
        }
        if (Array.isArray(detailObj.missing)) {
          missing = detailObj.missing.filter((v): v is string => typeof v === 'string')
        }
      }
    }
  } catch {
    // Non-JSON error body; keep status fallback message.
  }

  return new ApiError(res.status, message, missing)
}

export async function getHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE}/health`, { signal, credentials: "include" })
  if (!res.ok) {
    throw await parseErrorResponse(res)
  }
  return (await res.json()) as HealthResponse
}

export async function getModels(signal?: AbortSignal): Promise<ModelsResponse> {
  const res = await fetch(`${API_BASE}/models`, { signal, credentials: "include" })
  if (!res.ok) {
    throw await parseErrorResponse(res)
  }
  return (await res.json()) as ModelsResponse
}

export async function predict(
  file: File,
  modelIds?: string[],
  signal?: AbortSignal,
): Promise<PredictResponse> {
  const url = new URL(`${API_BASE}/predict`)
  if (modelIds && modelIds.length > 0) {
    for (const id of modelIds) {
      url.searchParams.append('model', id)
    }
  }

  const formData = new FormData()
  formData.append('file', file)

  const res = await fetch(url.toString(), {
    method: 'POST',
    body: formData,
    signal,
    credentials: "include"
  })
  if (!res.ok) {
    throw await parseErrorResponse(res)
  }
  return (await res.json()) as PredictResponse
}
