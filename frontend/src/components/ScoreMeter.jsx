import { useEffect, useState } from 'react'
import clsx from 'clsx'

/**
 * Graduated meter: the fill is split into the semantic contribution (iris) and
 * the keyword contribution (steel), so the bar shows *why* a score is what it
 * is. An optional threshold line mirrors the minimum-score filter.
 */
export default function ScoreMeter({ semantic, keyword, weight, threshold = 0, size = 'md', className }) {
  const [mounted, setMounted] = useState(false)
  useEffect(() => {
    const id = requestAnimationFrame(() => setMounted(true))
    return () => cancelAnimationFrame(id)
  }, [])

  const w = weight / 100
  const semPart = mounted ? w * semantic : 0
  const kwPart = mounted ? (1 - w) * keyword : 0
  const height = size === 'lg' ? 'h-3' : 'h-2'

  return (
    <div className={clsx('relative w-full', className)} aria-hidden="true">
      <div className={clsx('meter-track relative flex overflow-hidden rounded-xs', height)}>
        <div
          className="h-full bg-signal transition-[width] duration-700 ease-[cubic-bezier(.2,.8,.2,1)]"
          style={{ width: `${semPart}%` }}
        />
        <div
          className="h-full bg-steel/80 transition-[width] duration-700 delay-75 ease-[cubic-bezier(.2,.8,.2,1)]"
          style={{ width: `${kwPart}%` }}
        />
        <div className="meter-ticks pointer-events-none absolute inset-0" />
      </div>
      {threshold > 0 && (
        <div
          className="absolute -top-1 -bottom-1 w-px bg-ink/70 transition-[left] duration-150"
          style={{ left: `${threshold}%` }}
        />
      )}
    </div>
  )
}
