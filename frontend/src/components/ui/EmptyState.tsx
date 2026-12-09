import type { ReactNode } from 'react'

export interface EmptyStateProps {
  icon: ReactNode
  title: string
  description: string
  action?: ReactNode
  className?: string
}

export function EmptyState({
  icon,
  title,
  description,
  action,
  className = '',
}: EmptyStateProps) {
  return (
    <div
      className={`glass flex flex-col items-center justify-center rounded-none px-8 py-16 text-center ${className}`}
    >
      <div
        aria-hidden="true"
        className="mb-6 flex h-20 w-20 items-center justify-center border border-accent/35 bg-[var(--nids-accent-tint)] text-accent"
      >
        {icon}
      </div>
      <h2 className="font-heading text-xl font-semibold text-text">{title}</h2>
      <p className="mt-2 max-w-md text-sm text-muted">{description}</p>
      {action ? <div className="mt-7">{action}</div> : null}
    </div>
  )
}
