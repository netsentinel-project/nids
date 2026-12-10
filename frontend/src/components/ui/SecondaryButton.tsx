import type { ButtonHTMLAttributes, ReactNode } from 'react'

export interface SecondaryButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  icon?: ReactNode
}

export function SecondaryButton({
  children,
  icon,
  className = '',
  type = 'button',
  ...rest
}: SecondaryButtonProps) {
  return (
    <button
      type={type}
      className={`glass focus-ring inline-flex min-h-[44px] cursor-pointer items-center justify-center gap-2 rounded-none px-4 py-2.5 font-heading text-sm font-medium text-text transition-colors hover:border-border-strong hover:bg-white/8 disabled:cursor-not-allowed disabled:opacity-45 ${className}`}
      {...rest}
    >
      {icon ? <span className="shrink-0 flex items-center" aria-hidden="true">{icon}</span> : null}
      <span>{children}</span>
    </button>
  )
}
