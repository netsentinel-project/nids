import { DownloadSimple, WarningCircle } from '@phosphor-icons/react'

export interface DropOverlayProps {
  active: boolean
  invalid: boolean
  limitsLabel: string
}

const BRACKETS = [
  'border-t-2 border-l-2',
  'border-t-2 border-r-2',
  'border-b-2 border-l-2',
  'border-b-2 border-r-2',
]

/** Full-viewport drag target shown while a file is dragged over the page. */
export function DropOverlay({ active, invalid, limitsLabel }: DropOverlayProps) {
  const offset = active ? '0px' : '28px'

  return (
    <div
      aria-hidden="true"
      className={`drop-overlay pointer-events-none fixed inset-0 z-40 flex items-center justify-center p-5 sm:p-10 lg:left-[280px] ${
        active ? 'is-active' : ''
      } ${invalid ? 'text-anomaly' : 'text-accent'}`}
    >
      <div className="absolute inset-0 bg-bg/70 backdrop-blur-md" />

      <div className="drop-overlay-panel relative flex h-full max-h-[560px] w-full max-w-3xl flex-col items-center justify-center gap-5 px-8 text-center">
        <div
          className="absolute inset-0"
          style={{
            backgroundColor: invalid ? 'var(--nids-anomaly-tint)' : 'var(--nids-accent-tint)',
          }}
        />

        {/* Marching dashed frame */}
        <svg className="absolute inset-0 h-full w-full overflow-visible">
          <rect
            x="1"
            y="1"
            style={{ width: 'calc(100% - 2px)', height: 'calc(100% - 2px)' }}
            fill="none"
            stroke="currentColor"
            strokeOpacity="0.55"
            strokeWidth="1.5"
            className="drop-march"
          />
        </svg>

        {/* Corner brackets slide in from the inside */}
        {BRACKETS.map((borders, i) => (
          <span
            key={borders}
            className={`drop-bracket absolute border-current ${borders}`}
            style={{
              width: active ? 32 : 18,
              height: active ? 32 : 18,
              top: i < 2 ? offset : undefined,
              bottom: i >= 2 ? offset : undefined,
              left: i % 2 === 0 ? offset : undefined,
              right: i % 2 === 1 ? offset : undefined,
            }}
          />
        ))}

        <span className="relative flex h-20 w-20 items-center justify-center border border-current bg-[var(--nids-surface-solid)]">
          {invalid ? (
            <WarningCircle size={40} weight="duotone" />
          ) : (
            <DownloadSimple size={40} weight="duotone" className="bob" />
          )}
        </span>

        <div className="relative space-y-2">
          <p className="font-heading text-2xl font-semibold tracking-tight text-text sm:text-3xl">
            {invalid ? 'Only .csv files are supported' : 'Release to scan'}
          </p>
          <p className="font-mono text-xs uppercase tracking-[0.14em]">
            {invalid ? 'Drop a network-flow CSV instead' : limitsLabel}
          </p>
        </div>
      </div>
    </div>
  )
}
