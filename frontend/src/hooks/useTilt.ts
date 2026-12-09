import { useCallback, useEffect, useRef, useState, type CSSProperties, type MouseEvent } from 'react'
import { usePrefersReducedMotion } from './usePrefersReducedMotion'

const MAX_TILT_DEG = 6
const REST_TRANSFORM = 'perspective(900px) rotateX(0deg) rotateY(0deg) scale3d(1, 1, 1)'

export interface TiltResult {
  ref: React.RefObject<HTMLDivElement | null>
  cardStyle: CSSProperties
  glareStyle: CSSProperties
  handlers: {
    onMouseEnter: () => void
    onMouseMove: (event: MouseEvent<HTMLElement>) => void
    onMouseLeave: () => void
  }
}

export function useTilt(disabled = false): TiltResult {
  const prefersReducedMotion = usePrefersReducedMotion()
  const [canHover, setCanHover] = useState(true)

  useEffect(() => {
    if (typeof window === 'undefined' || !window.matchMedia) return
    const media = window.matchMedia('(hover: none)')
    setCanHover(!media.matches)
    const onChange = (event: MediaQueryListEvent) => setCanHover(!event.matches)
    media.addEventListener('change', onChange)
    return () => media.removeEventListener('change', onChange)
  }, [])

  const enabled = !disabled && !prefersReducedMotion && canHover

  const ref = useRef<HTMLDivElement | null>(null)
  const glareRef = useRef<HTMLDivElement | null>(null)
  const rafRef = useRef<number | null>(null)
  const rectRef = useRef<DOMRect | null>(null)
  const [active, setActive] = useState(false)
  const [transform, setTransform] = useState(REST_TRANSFORM)
  const [glarePos, setGlarePos] = useState<{ x: number; y: number; visible: boolean }>({
    x: 50,
    y: 50,
    visible: false,
  })

  useEffect(() => {
    return () => {
      if (rafRef.current !== null) {
        window.cancelAnimationFrame(rafRef.current)
      }
    }
  }, [])

  const onMouseEnter = useCallback(() => {
    if (!enabled) return
    if (ref.current) {
      rectRef.current = ref.current.getBoundingClientRect()
    }
    setActive(true)
  }, [enabled])

  const onMouseMove = useCallback(
    (event: MouseEvent<HTMLElement>) => {
      if (!enabled || !ref.current) return
      const clientX = event.clientX
      const clientY = event.clientY

      if (rafRef.current !== null) {
        window.cancelAnimationFrame(rafRef.current)
      }

      rafRef.current = window.requestAnimationFrame(() => {
        const rect = rectRef.current ?? ref.current?.getBoundingClientRect()
        if (!rect || rect.width === 0 || rect.height === 0) return

        const px = Math.max(0, Math.min(1, (clientX - rect.left) / rect.width))
        const py = Math.max(0, Math.min(1, (clientY - rect.top) / rect.height))

        const rotateY = (px - 0.5) * 2 * MAX_TILT_DEG
        const rotateX = (0.5 - py) * 2 * MAX_TILT_DEG

        setTransform(
          `perspective(900px) rotateX(${rotateX.toFixed(2)}deg) rotateY(${rotateY.toFixed(2)}deg) scale3d(1.014, 1.014, 1.014)`,
        )
        setGlarePos({
          x: Math.round(px * 100),
          y: Math.round(py * 100),
          visible: true,
        })
      })
    },
    [enabled],
  )

  const onMouseLeave = useCallback(() => {
    if (rafRef.current !== null) {
      window.cancelAnimationFrame(rafRef.current)
      rafRef.current = null
    }
    rectRef.current = null
    setActive(false)
    setTransform(REST_TRANSFORM)
    setGlarePos((prev) => (prev.visible ? { ...prev, visible: false } : prev))
  }, [])

  // Expose glareRef unused prevention via style computation
  void glareRef

  const cardStyle: CSSProperties = enabled
    ? {
        transform,
        transition: active
          ? 'transform 90ms cubic-bezier(0.22, 1, 0.36, 1)'
          : 'transform 420ms cubic-bezier(0.22, 1, 0.36, 1)',
        willChange: active ? 'transform' : 'auto',
      }
    : {}

  const glareStyle: CSSProperties = enabled
    ? {
        opacity: glarePos.visible ? 1 : 0,
        backgroundImage: `radial-gradient(260px circle at ${glarePos.x}% ${glarePos.y}%, var(--nids-glare), transparent 68%)`,
        transition: 'opacity 240ms ease',
      }
    : { opacity: 0 }

  return {
    ref,
    cardStyle,
    glareStyle,
    handlers: {
      onMouseEnter,
      onMouseMove,
      onMouseLeave,
    },
  }
}
