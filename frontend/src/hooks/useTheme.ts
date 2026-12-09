import { useCallback, useEffect, useState } from 'react'
import { THEME_STORAGE_KEY } from '../constants'
import type { ResolvedTheme, ThemePreference } from '../types'

function readStoredPreference(): ThemePreference {
  try {
    const raw = window.localStorage.getItem(THEME_STORAGE_KEY)
    if (raw === 'dark' || raw === 'light' || raw === 'system') {
      return raw
    }
  } catch {
    // Ignore storage read errors
  }
  return 'dark'
}

function resolveSystemTheme(): ResolvedTheme {
  if (typeof window === 'undefined' || !window.matchMedia) return 'dark'
  return window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark'
}

function applyThemeToDom(pref: ThemePreference): ResolvedTheme {
  const resolved: ResolvedTheme = pref === 'system' ? resolveSystemTheme() : pref
  const root = document.documentElement
  root.dataset.theme = resolved
  root.dataset.themePref = pref
  root.style.colorScheme = resolved
  return resolved
}

export function useTheme() {
  const [preference, setPreference] = useState<ThemePreference>(() => readStoredPreference())
  const [resolvedTheme, setResolvedTheme] = useState<ResolvedTheme>(() =>
    applyThemeToDom(readStoredPreference()),
  )

  useEffect(() => {
    const resolved = applyThemeToDom(preference)
    setResolvedTheme(resolved)
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, preference)
    } catch {
      // Ignore storage write errors
    }
  }, [preference])

  useEffect(() => {
    if (preference !== 'system' || !window.matchMedia) return
    const media = window.matchMedia('(prefers-color-scheme: light)')
    const handleChange = () => {
      setResolvedTheme(applyThemeToDom('system'))
    }
    media.addEventListener('change', handleChange)
    return () => media.removeEventListener('change', handleChange)
  }, [preference])

  const updatePreference = useCallback((next: ThemePreference) => {
    setPreference(next)
  }, [])

  return {
    preference,
    resolvedTheme,
    setPreference: updatePreference,
  }
}
