import { useEffect, useMemo, useRef, useState } from 'react'
import { usePrefersReducedMotion } from '../../hooks/usePrefersReducedMotion'

export interface AnimatedNumberProps {
  value: number
  decimals?: number
  suffix?: string
  prefix?: string
  durationMs?: number
  className?: string
}

export function AnimatedNumber({
  value,
  decimals = 0,
  suffix = '',
  prefix = '',
  durationMs = 1200,
  className = '',
}: AnimatedNumberProps) {
  const prefersReducedMotion = usePrefersReducedMotion()
  const ref = useRef<HTMLSpanElement | null>(null)
  const hasPlayedRef = useRef(false)

  const formatter = useMemo(
    () =>
      new Intl.NumberFormat('en-US', {
        minimumFractionDigits: decimals,
        maximumFractionDigits: decimals,
      }),
    [decimals],
  )

  const formattedFinal = `${prefix}${formatter.format(value)}${suffix}`
  const [displayValue, setDisplayValue] = useState<number>(() =>
    prefersReducedMotion ? value : 0,
  )

  useEffect(() => {
    if (prefersReducedMotion) {
      hasPlayedRef.current = true
      setDisplayValue(value)
      return
    }

    // If animation already played once on this mount and value changes later,
    // snap/update cleanly without replaying from 0.
    if (hasPlayedRef.current) {
      setDisplayValue(value)
      return
    }

    const el = ref.current
    if (!el || typeof IntersectionObserver === 'undefined') {
      hasPlayedRef.current = true
      setDisplayValue(value)
      return
    }

    let rafId: number | null = null
    const startAnimation = () => {
      if (hasPlayedRef.current) return
      hasPlayedRef.current = true
      const startTime = performance.now()

      const tick = (now: number) => {
        const elapsed = now - startTime
        const t = Math.min(1, elapsed / durationMs)
        // Cubic ease-out
        const eased = 1 - Math.pow(1 - t, 3)
        setDisplayValue(value * eased)
        if (t < 1) {
          rafId = window.requestAnimationFrame(tick)
        } else {
          setDisplayValue(value)
        }
      }

      rafId = window.requestAnimationFrame(tick)
    }

    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            observer.disconnect()
            startAnimation()
            break
          }
        }
      },
      { threshold: 0.1 },
    )

    observer.observe(el)

    return () => {
      observer.disconnect()
      if (rafId !== null) {
        window.cancelAnimationFrame(rafId)
      }
    }
  }, [durationMs, prefersReducedMotion, value])

  return (
    <span
      ref={ref}
      aria-label={formattedFinal}
      className={`tabular-mono ${className}`}
    >
      <span aria-hidden="true">
        {prefix}
        {formatter.format(displayValue)}
        {suffix}
      </span>
    </span>
  )
}
