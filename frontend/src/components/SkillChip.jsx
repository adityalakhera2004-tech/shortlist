import clsx from 'clsx'
import Tooltip from './Tooltip'

const STYLES = {
  matched: 'border-match/30 bg-match/10 text-match',
  missing: 'border-gap/30 bg-gap/10 text-gap',
  'missing-soft': 'border-soft/30 bg-soft/10 text-soft',
  neutral: 'border-border bg-raised/60 text-ink-2',
  required: 'border-ink-3/50 bg-raised text-ink',
  preferred: 'border-dashed border-ink-3/70 text-ink-2',
}

const MARK = { matched: '✓', missing: '✕', 'missing-soft': '–' }

export default function SkillChip({ label, variant = 'neutral', tooltip, implied, className, style }) {
  const chip = (
    <span
      style={style}
      className={clsx(
        'inline-flex items-center gap-1 h-[22px] px-1.5 rounded-xs border text-xs whitespace-nowrap',
        STYLES[variant],
        implied && 'border-dashed',
        className,
      )}
    >
      {MARK[variant] && <span aria-hidden className="text-[10px] opacity-80">{MARK[variant]}</span>}
      {label}
      {variant === 'matched' && <span className="sr-only">(matched)</span>}
      {variant === 'missing' && <span className="sr-only">(missing, required)</span>}
      {variant === 'missing-soft' && <span className="sr-only">(missing, nice to have)</span>}
    </span>
  )
  if (!tooltip) return chip
  return (
    <Tooltip content={tooltip} wide>
      <span tabIndex={0} className="rounded-xs focus-visible:outline-offset-1">{chip}</span>
    </Tooltip>
  )
}
