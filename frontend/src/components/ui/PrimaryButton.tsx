import { CircleNotch } from '@phosphor-icons/react'
import type { ButtonHTMLAttributes, ReactNode } from 'react'

export interface PrimaryButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  loading?: boolean
  loadingText?: string
  icon?: ReactNode
}

export function PrimaryButton({
  children,
  loading = false,
  loadingText,
  icon,
  disabled,
  className = '',
  type = 'button',
  ...rest
}: PrimaryButtonProps) {
  const isDisabled = disabled || loading

  return (
    <button
      type={type}
      disabled={isDisabled}
      className={`btn-primary focus-ring inline-flex min-h-[44px] cursor-pointer items-center justify-center gap-2.5 rounded-none px-5 py-2.5 font-heading text-sm font-semibold tracking-wide disabled:cursor-not-allowed disabled:opacity-45 ${className}`}
      {...rest}
    >
      {loading ? (
        <>
          <CircleNotch size={18} weight="regular" className="animate-spin shrink-0" aria-hidden="true" />
          <span>{loadingText ?? children}</span>
        </>
      ) : (
        <>
          {icon ? <span className="shrink-0 flex items-center" aria-hidden="true">{icon}</span> : null}
          <span>{children}</span>
        </>
      )}
    </button>
  )
}
