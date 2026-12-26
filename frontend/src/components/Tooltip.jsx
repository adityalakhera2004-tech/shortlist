import clsx from 'clsx'

/** Lightweight CSS tooltip: shows on hover and keyboard focus. */
export default function Tooltip({ content, children, side = 'top', align = 'center', className, wide = false }) {
  if (!content) return children
  return (
    <span className={clsx('relative inline-flex group/tt', className)}>
      {children}
      <span
        role="tooltip"
        className={clsx(
          'pointer-events-none absolute z-50 w-max rounded-sm border border-border bg-raised px-2.5 py-1.5',
          'text-xs font-normal text-ink-2 shadow-[0_8px_24px_-8px_rgb(0_0_0/0.6)]',
          'opacity-0 translate-y-0.5 transition duration-150 delay-0',
          'group-hover/tt:opacity-100 group-hover/tt:translate-y-0 group-hover/tt:delay-200',
          'group-focus-within/tt:opacity-100 group-focus-within/tt:translate-y-0',
          wide ? 'max-w-[320px] whitespace-normal' : 'max-w-[240px] whitespace-normal',
          side === 'top' && 'bottom-full mb-2',
          side === 'bottom' && 'top-full mt-2',
          align === 'center' && 'left-1/2 -translate-x-1/2',
          align === 'start' && 'left-0',
          align === 'end' && 'right-0',
        )}
      >
        {content}
      </span>
    </span>
  )
}
