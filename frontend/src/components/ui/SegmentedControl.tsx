import type { KeyboardEvent, ReactNode } from 'react'

export interface SegmentedOption<T extends string> {
  value: T
  label: string
  icon?: ReactNode
}

export interface SegmentedControlProps<T extends string> {
  value: T
  options: Array<SegmentedOption<T>>
  onChange: (next: T) => void
  ariaLabel: string
  compact?: boolean
  fullWidth?: boolean
  iconOnly?: boolean
  className?: string
}

export function SegmentedControl<T extends string>({
  value,
  options,
  onChange,
  ariaLabel,
  compact = false,
  fullWidth = false,
  iconOnly = false,
  className = '',
}: SegmentedControlProps<T>) {
  function handleKeyDown(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    if (event.key === 'ArrowRight' || event.key === 'ArrowDown') {
      event.preventDefault()
      const next = options[(index + 1) % options.length]
      onChange(next.value)
    } else if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') {
      event.preventDefault()
      const prev = options[(index - 1 + options.length) % options.length]
      onChange(prev.value)
    }
  }

  return (
    <div
      role="radiogroup"
      aria-label={ariaLabel}
      className={`${fullWidth ? 'grid w-full grid-flow-col auto-cols-fr' : 'inline-flex'} border border-border bg-surface p-1 rounded-none ${className}`}
    >
      {options.map((opt, idx) => {
        const active = opt.value === value
        return (
          <button
            key={opt.value}
            type="button"
            role="radio"
            aria-checked={active}
            aria-label={iconOnly ? opt.label : undefined}
            title={iconOnly ? opt.label : undefined}
            tabIndex={active ? 0 : -1}
            onClick={() => onChange(opt.value)}
            onKeyDown={(e) => handleKeyDown(e, idx)}
            className={`focus-ring inline-flex min-h-[44px] cursor-pointer items-center justify-center gap-1.5 rounded-none border text-xs font-medium whitespace-nowrap transition-colors ${
              iconOnly ? 'px-2.5 py-2.5' : compact ? 'px-2 py-2' : 'px-3.5 py-2'
            } ${
              active
                ? 'border-accent bg-[var(--nids-accent-tint)] text-accent'
                : 'border-transparent text-muted hover:text-text'
            }`}
          >
            {opt.icon ? (
              <span className="shrink-0 flex items-center" aria-hidden="true">
                {opt.icon}
              </span>
            ) : null}
            {iconOnly ? null : <span>{opt.label}</span>}
          </button>
        )
      })}
    </div>
  )
}
