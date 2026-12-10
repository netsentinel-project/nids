import { Check } from '@phosphor-icons/react'
import type { KeyboardEvent, ReactNode } from 'react'
import { useTilt } from '../../hooks/useTilt'

export interface TiltCardProps {
  children: ReactNode
  selected?: boolean
  disabled?: boolean
  onClick?: () => void
  role?: 'radio' | 'button'
  ariaChecked?: boolean
  ariaPressed?: boolean
  ariaLabel?: string
  className?: string
}

export function TiltCard({
  children,
  selected = false,
  disabled = false,
  onClick,
  role,
  ariaChecked,
  ariaPressed,
  ariaLabel,
  className = '',
}: TiltCardProps) {
  const interactive = typeof onClick === 'function' && !disabled
  const { ref, cardStyle, glareStyle, handlers } = useTilt(!interactive && disabled)

  function handleKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (!interactive) return
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      onClick?.()
    }
  }

  return (
    <div
      ref={ref}
      style={cardStyle}
      onMouseEnter={handlers.onMouseEnter}
      onMouseMove={handlers.onMouseMove}
      onMouseLeave={handlers.onMouseLeave}
      onClick={interactive ? onClick : undefined}
      onKeyDown={interactive ? handleKeyDown : undefined}
      role={interactive ? (role ?? 'button') : undefined}
      tabIndex={interactive ? 0 : undefined}
      aria-checked={role === 'radio' ? ariaChecked : undefined}
      aria-pressed={role !== 'radio' ? ariaPressed : undefined}
      aria-label={ariaLabel}
      aria-disabled={disabled || undefined}
      className={`glass relative overflow-hidden rounded-none p-7 sm:p-8 ${
        interactive ? 'focus-ring cursor-pointer transition-colors hover:border-border-strong' : ''
      } ${selected ? 'card-selected' : ''} ${disabled ? 'opacity-50 cursor-not-allowed' : ''} ${className}`}
    >
      {/* Subtle cyan pointer glare */}
      <div
        aria-hidden="true"
        style={glareStyle}
        className="pointer-events-none absolute inset-0 z-0"
      />

      {selected ? (
        <span
          aria-hidden="true"
          className="absolute top-3 right-3 z-10 flex h-5 w-5 items-center justify-center border border-accent bg-accent text-accent-contrast"
        >
          <Check size={12} weight="bold" />
        </span>
      ) : null}

      <div className="relative z-10">{children}</div>
    </div>
  )
}
