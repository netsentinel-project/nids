import type { ReactNode } from 'react'

export type BadgeVariant = 'anomaly' | 'benign' | 'winner' | 'warning' | 'neutral'

export interface BadgeProps {
  variant?: BadgeVariant
  children: ReactNode
  icon?: ReactNode
  className?: string
}

const VARIANT_CLASSES: Record<BadgeVariant, string> = {
  anomaly:
    'border-[var(--nids-anomaly-border)] bg-[var(--nids-anomaly-tint)] text-anomaly',
  benign:
    'border-[var(--nids-benign-border)] bg-[var(--nids-benign-tint)] text-benign',
  winner:
    'border-accent bg-[var(--nids-accent-tint)] text-accent',
  warning:
    'border-[var(--nids-warning-border)] bg-[var(--nids-warning-tint)] text-warning',
  neutral:
    'border-border bg-surface text-muted',
}

export function Badge({
  variant = 'neutral',
  children,
  icon,
  className = '',
}: BadgeProps) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-none border px-2 py-0.5 font-mono text-xs font-medium tracking-wide uppercase ${VARIANT_CLASSES[variant]} ${className}`}
    >
      {icon ? <span className="shrink-0 flex items-center" aria-hidden="true">{icon}</span> : null}
      <span>{children}</span>
    </span>
  )
}
