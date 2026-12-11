import type { ApiStatus } from '../types'

const STATUS_META: Record<ApiStatus, { label: string; colorClass: string }> = {
  checking: { label: 'Checking engine…', colorClass: 'text-muted' },
  waking: { label: 'Waking engine…', colorClass: 'text-accent' },
  online: { label: 'Engine online', colorClass: 'text-benign' },
  unreachable: { label: 'Engine offline', colorClass: 'text-anomaly' },
}

function statusDetail(status: ApiStatus, modelCount: number): string {
  switch (status) {
    case 'checking':
      return 'Pinging the inference API'
    case 'waking':
      return 'Cold start · can take ~30 s'
    case 'online':
      return `${modelCount} detector${modelCount === 1 ? '' : 's'} ready`
    case 'unreachable':
      return "Can't reach the inference API"
  }
}

const ECG_PATH = 'M6 20 H13.5 L16 13 L20 28 L23.5 15 L25.5 20 H34'

/** Animated SVG glyph: every state layer is always mounted and cross-faded. */
function EngineGlyph({ status, size }: { status: ApiStatus; size: 'sm' | 'md' }) {
  const px = size === 'sm' ? 18 : 40

  return (
    <svg
      viewBox="0 0 40 40"
      width={px}
      height={px}
      aria-hidden="true"
      className={`es-glyph shrink-0 overflow-visible ${size === 'sm' ? 'es-sm' : ''}`}
    >
      {/* checking: radar sweep */}
      <g className="es-layer" data-on={status === 'checking'}>
        <circle cx="20" cy="20" r="16" className="es-stroke" opacity="0.35" />
        <circle cx="20" cy="20" r="9" className="es-stroke" opacity="0.22" />
        <g className="es-radar">
          <path d="M20 20 L20 4 A16 16 0 0 1 33.86 12 Z" fill="currentColor" opacity="0.22" />
          <line x1="20" y1="20" x2="20" y2="4" className="es-stroke" />
        </g>
        <circle cx="20" cy="20" r="2" fill="currentColor" />
      </g>

      {/* waking: sonar pings + charging arc */}
      <g className="es-layer" data-on={status === 'waking'}>
        <circle cx="20" cy="20" r="16" className="es-stroke" opacity="0.18" />
        <circle
          cx="20"
          cy="20"
          r="16"
          pathLength={100}
          transform="rotate(-90 20 20)"
          className="es-stroke es-charge"
        />
        <circle cx="20" cy="20" r="4.5" className="es-stroke es-sonar" />
        <circle cx="20" cy="20" r="4.5" className="es-stroke es-sonar es-delay" />
        <circle cx="20" cy="20" r="3.5" fill="currentColor" className="es-core-pulse" />
      </g>

      {/* online: breathing halo + heartbeat trace */}
      <g className="es-layer" data-on={status === 'online'}>
        <circle cx="20" cy="20" r="16" fill="currentColor" className="es-halo" />
        <circle cx="20" cy="20" r="16" className="es-stroke" opacity="0.45" />
        <path d={ECG_PATH} className="es-stroke" opacity="0.28" />
        <path d={ECG_PATH} pathLength={100} className="es-stroke es-ecg" />
      </g>

      {/* unreachable: broken ring + flickering cross */}
      <g className="es-layer" data-on={status === 'unreachable'}>
        <circle
          cx="20"
          cy="20"
          r="16"
          strokeDasharray="7 5.5"
          className="es-stroke es-broken"
          opacity="0.6"
        />
        <path d="M15 15 L25 25 M25 15 L15 25" className="es-stroke es-flicker" />
      </g>
    </svg>
  )
}

export interface EngineStatusProps {
  status: ApiStatus
  modelCount: number
  variant?: 'card' | 'compact'
}

export function EngineStatus({ status, modelCount, variant = 'card' }: EngineStatusProps) {
  const meta = STATUS_META[status]

  if (variant === 'compact') {
    return (
      <span
        role="status"
        aria-live="polite"
        className={`flex shrink-0 items-center gap-2 font-mono text-[11px] ${meta.colorClass}`}
      >
        <EngineGlyph status={status} size="sm" />
        <span className="hidden sm:inline">{meta.label}</span>
        <span className="sr-only sm:hidden">{meta.label}</span>
      </span>
    )
  }

  return (
    <div role="status" aria-live="polite" className="flex items-center gap-3">
      <span className={meta.colorClass}>
        <EngineGlyph status={status} size="md" />
      </span>
      <span className="min-w-0">
        <span className={`block font-mono text-xs font-semibold ${meta.colorClass}`}>
          {meta.label}
        </span>
        <span className="mt-0.5 block font-mono text-[11px] text-muted">
          {statusDetail(status, modelCount)}
        </span>
      </span>
    </div>
  )
}
