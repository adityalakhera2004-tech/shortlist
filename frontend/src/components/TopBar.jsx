import clsx from 'clsx'
import Tooltip from './Tooltip'

function Logo() {
  return (
    <svg viewBox="0 0 20 20" className="h-5 w-5" aria-hidden="true">
      <rect x="2" y="3.5" width="16" height="3" rx="1.5" className="fill-signal" />
      <rect x="2" y="8.5" width="11" height="3" rx="1.5" className="fill-steel" />
      <rect x="2" y="13.5" width="6" height="3" rx="1.5" className="fill-ink-3" />
    </svg>
  )
}

function EnginePill({ health }) {
  let dot = 'bg-ink-3'
  let label = 'Connecting…'
  let detail = 'Checking the screening API.'
  if (health.state === 'offline') {
    dot = 'bg-gap'
    label = 'API offline'
    detail = 'Start the backend: uvicorn app.main:app --port 8000'
  } else if (health.data) {
    const { engine_status: status, engine, engine_detail: info } = health.data
    detail = info || ''
    if (status === 'loading') {
      dot = 'bg-soft animate-pulse'
      label = 'Loading model'
      detail = 'Downloading/loading the embedding model. The first start can take a minute.'
    } else if (status === 'fallback') {
      dot = 'bg-soft'
      label = `${engine} (fallback)`
    } else {
      dot = 'bg-match'
      label = engine
    }
  }
  return (
    <Tooltip content={detail} side="bottom" align="end" wide>
      <span
        tabIndex={0}
        className="inline-flex h-7 items-center gap-2 rounded-sm border border-border bg-surface/60 px-2.5 text-xs text-ink-2"
      >
        <span className={clsx('h-1.5 w-1.5 rounded-full', dot)} />
        <span className="hidden sm:inline text-ink-3">Similarity engine</span>
        <span className="text-ink">{label}</span>
      </span>
    </Tooltip>
  )
}

export default function TopBar({ health }) {
  return (
    <header className="sticky top-0 z-30 h-14 border-b border-border/70 bg-canvas/80 backdrop-blur-md supports-[backdrop-filter]:bg-canvas/65">
      <div className="flex h-full items-center justify-between px-4 lg:px-5">
        <div className="flex items-center gap-2.5">
          <Logo />
          <span className="text-md font-semibold tracking-[-0.01em]">Shortlist</span>
          <span className="hidden sm:inline text-sm text-ink-3">Resume screening</span>
        </div>
        <EnginePill health={health} />
      </div>
    </header>
  )
}
