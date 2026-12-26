import clsx from 'clsx'
import { Check, X } from 'lucide-react'


/** Small status glyph: hollow = queued, rotating arc = working, check, cross. */
export default function StatusIndicator({ status, className }) {
  const box = clsx('relative inline-flex h-4 w-4 shrink-0 items-center justify-center', className)
  if (status === 'done') {
    return (
      <span className={clsx(box, 'rounded-full bg-match/15 text-match')}>
        <Check size={11} strokeWidth={3} />
      </span>
    )
  }
  if (status === 'error') {
    return (
      <span className={clsx(box, 'rounded-full bg-gap/15 text-gap')}>
        <X size={11} strokeWidth={3} />
      </span>
    )
  }
  if (status === 'parsing' || status === 'scoring' || status === 'uploading') {
    return (
      <span className={box} role="status">
        <svg viewBox="0 0 16 16" className="h-4 w-4 animate-spin [animation-duration:900ms]">
          <circle cx="8" cy="8" r="6" fill="none" stroke="rgb(var(--border))" strokeWidth="2" />
          <path
            d="M8 2a6 6 0 0 1 6 6"
            fill="none"
            stroke={status === 'scoring' ? 'rgb(var(--signal))' : 'rgb(var(--steel))'}
            strokeWidth="2"
            strokeLinecap="round"
          />
        </svg>
      </span>
    )
  }
  if (status === 'parsed') {
    return (
      <span className={box}>
        <span className="h-2 w-2 rounded-full bg-steel/70 animate-pulse" />
      </span>
    )
  }
  return (
    <span className={box}>
      <span className="h-2 w-2 rounded-full border border-ink-3" />
    </span>
  )
}
