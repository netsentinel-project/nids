import { useCallback, useEffect, useState } from 'react'
import { getHealth, getModels } from '../api'
import { WAKEUP_DELAY_MS } from '../constants'
import type { ApiStatus, ModelInfo } from '../types'

export interface ApiContextState {
  status: ApiStatus
  isStub: boolean
  models: ModelInfo[]
  modelsLoading: boolean
  retry: () => void
}

export function useApiStatus(): ApiContextState {
  const [status, setStatus] = useState<ApiStatus>('checking')
  const [isStub, setIsStub] = useState(false)
  const [models, setModels] = useState<ModelInfo[]>([])
  const [modelsLoading, setModelsLoading] = useState(true)
  const [attempt, setAttempt] = useState(0)

  const retry = useCallback(() => {
    setAttempt((n) => n + 1)
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    setStatus('checking')
    setModelsLoading(true)

    const wakeupTimer = window.setTimeout(() => {
      setStatus((curr) => (curr === 'checking' ? 'waking' : curr))
    }, WAKEUP_DELAY_MS)

    async function load() {
      try {
        const [health, modelsPayload] = await Promise.all([
          getHealth(controller.signal),
          getModels(controller.signal),
        ])
        window.clearTimeout(wakeupTimer)
        setStatus('online')
        setIsStub(Boolean(health.stub || modelsPayload.stub))
        setModels(modelsPayload.models)
      } catch (err) {
        window.clearTimeout(wakeupTimer)
        if ((err as Error).name !== 'AbortError') {
          setStatus('unreachable')
        }
      } finally {
        if (!controller.signal.aborted) {
          setModelsLoading(false)
        }
      }
    }

    void load()
    return () => {
      window.clearTimeout(wakeupTimer)
      controller.abort()
    }
  }, [attempt])

  return {
    status,
    isStub,
    models,
    modelsLoading,
    retry,
  }
}
