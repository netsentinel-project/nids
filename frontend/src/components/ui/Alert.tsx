import { CheckCircle, Info, Warning, WarningCircle } from '@phosphor-icons/react'
import type { ReactNode } from 'react'

export type AlertVariant = 'error' | 'warning' | 'info' | 'success'

export interface AlertProps {
  variant?: AlertVariant
  title: string
  description?: string
  items?: string[]
  action?: ReactNode
  className?: string
}

const VARIANT_CONFIG: Record<
  AlertVariant,
  { border: string; bg: string; text: string; icon: ReactNode }
> = {
  error: {
    border: 'border-[var(--nids-anomaly-border)]',
    bg: 'bg-[var(--nids-anomaly-tint)]',
    text: 'text-anomaly',
    icon: <WarningCircle size={20} weight="regular" />,
  },
  warning: {
    border: 'border-[var(--nids-warning-border)]',
    bg: 'bg-[var(--nids-warning-tint)]',
    text: 'text-warning',
    icon: <Warning size={20} weight="regular" />,
  },
  info: {
    border: 'border-accent/45',
    bg: 'bg-[var(--nids-accent-tint)]',
    text: 'text-accent',
    icon: <Info size={20} weight="regular" />,
  },
  success: {
    border: 'border-[var(--nids-benign-border)]',
    bg: 'bg-[var(--nids-benign-tint)]',
    text: 'text-benign',
    icon: <CheckCircle size={20} weight="regular" />,
  },
}

export function Alert({
  variant = 'info',
  title,
  description,
  items,
  action,
  className = '',
}: AlertProps) {
  const cfg = VARIANT_CONFIG[variant]

  return (
    <div
      role={variant === 'error' ? 'alert' : 'status'}
      className={`rounded-none border p-5 ${cfg.border} ${cfg.bg} ${className}`}
    >
      <div className="flex items-start gap-3.5">
        <span className={`mt-0.5 shrink-0 ${cfg.text}`} aria-hidden="true">
          {cfg.icon}
        </span>
        <div className="min-w-0 flex-1 space-y-2">
          <p className={`font-heading text-sm font-semibold ${cfg.text}`}>{title}</p>
          {description ? (
            <p className="text-sm text-text/90">{description}</p>
          ) : null}
          {items && items.length > 0 ? (
            <ul className="flex flex-wrap gap-2 pt-1">
              {items.map((item) => (
                <li
                  key={item}
                  className="border border-border bg-surface-strong px-2 py-0.5 font-mono text-xs text-text"
                >
                  {item}
                </li>
              ))}
            </ul>
          ) : null}
          {action ? <div className="pt-2">{action}</div> : null}
        </div>
      </div>
    </div>
  )
}
