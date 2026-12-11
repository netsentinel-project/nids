import { X } from '@phosphor-icons/react'
import { useEffect, useId, type ReactNode } from 'react'

export interface ModalProps {
  open: boolean
  onClose: () => void
  title: string
  subtitle?: string
  children: ReactNode
  footer?: ReactNode
}

export function Modal({
  open,
  onClose,
  title,
  subtitle,
  children,
  footer,
}: ModalProps) {
  const titleId = useId()

  useEffect(() => {
    if (!open) return
    const handleKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        onClose()
      }
    }
    const prevOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    window.addEventListener('keydown', handleKey)

    return () => {
      document.body.style.overflow = prevOverflow
      window.removeEventListener('keydown', handleKey)
    }
  }, [open, onClose])

  if (!open) return null

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6"
      role="dialog"
      aria-modal="true"
      aria-labelledby={titleId}
    >
      {/* Backdrop */}
      <div
        aria-hidden="true"
        onClick={onClose}
        className="modal-backdrop-in fixed inset-0 bg-black/65 backdrop-blur-xs"
      />

      {/* Panel */}
      <div className="modal-panel-in glass-strong relative z-10 flex max-h-[90vh] w-full max-w-3xl flex-col rounded-none border border-border-strong">
        <div className="flex items-start justify-between gap-4 border-b border-border px-7 py-6 sm:px-8">
          <div>
            <h2 id={titleId} className="font-heading text-xl font-semibold text-text">
              {title}
            </h2>
            {subtitle ? <p className="mt-1 text-sm text-muted">{subtitle}</p> : null}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="focus-ring flex min-h-[44px] min-w-[44px] cursor-pointer items-center justify-center border border-border bg-surface text-muted transition-colors hover:border-border-strong hover:text-text"
          >
            <X size={20} weight="regular" />
          </button>
        </div>

        <div className="overflow-y-auto px-7 py-6 sm:px-8">{children}</div>

        {footer ? (
          <div className="flex flex-wrap items-center justify-end gap-3 border-t border-border px-7 py-5 sm:px-8">
            {footer}
          </div>
        ) : null}
      </div>
    </div>
  )
}
