import { useRef, useState } from 'react'
import clsx from 'clsx'
import { FileText, FileUp, Loader2, Trash2, X } from 'lucide-react'
import StatusIndicator from './StatusIndicator'
import { STATUS_TEXT } from '../lib/status'
import Tooltip from './Tooltip'
import { formatBytes } from '../lib/scoring'

function FileRow({ item, onRemove, locked, score }) {
  const working = item.status === 'parsing' || item.status === 'scoring'
  return (
    <li
      className={clsx(
        'group relative flex items-start gap-2.5 px-3 py-2 animate-row-in',
        item.status === 'error' && 'bg-gap/[0.04]',
      )}
    >
      {working && (
        <span className="pointer-events-none absolute inset-x-0 bottom-0 h-px overflow-hidden">
          <span className="block h-full w-1/3 bg-gradient-to-r from-transparent via-signal/80 to-transparent animate-scan" />
        </span>
      )}
      <StatusIndicator status={item.status} className="mt-0.5" />
      <div className="min-w-0 flex-1">
        <div className="flex items-baseline justify-between gap-2">
          <span className="truncate text-sm text-ink" title={item.name}>
            {item.name}
          </span>
          {item.status === 'done' && score != null ? (
            <span className="num shrink-0 text-xs text-ink-2">{Math.round(score)}</span>
          ) : null}
        </div>
        <div className="flex gap-3 text-2xs text-ink-3">
          <span className="num">{formatBytes(item.size)}</span>
          {item.pages ? <span className="num">{item.pages} {item.pages === 1 ? 'page' : 'pages'}</span> : null}
          {item.words ? <span className="num">{item.words.toLocaleString()} words</span> : null}
          <span className={clsx(item.status === 'error' ? 'text-gap' : working ? 'text-ink-2' : '')}>
            {STATUS_TEXT[item.status]}
          </span>
        </div>
        {item.error && <p className="mt-1 text-xs leading-snug text-gap/90">{item.error}</p>}
      </div>
      {!locked && (
        <button
          type="button"
          onClick={() => onRemove(item.id)}
          className="-mr-1 rounded-xs p-1 text-ink-3 opacity-0 transition hover:bg-raised hover:text-ink group-hover:opacity-100 focus-visible:opacity-100"
          aria-label={`Remove ${item.name}`}
        >
          <X size={14} />
        </button>
      )}
    </li>
  )
}

export default function ResumeUploader({
  items,
  scores,
  onAddFiles,
  onRemove,
  onClear,
  onLoadSamples,
  loadingSamples,
  locked,
  rejected,
  onDismissRejected,
  limits,
}) {
  const inputRef = useRef(null)
  const [dragging, setDragging] = useState(false)
  const depth = useRef(0)

  const openPicker = () => !locked && inputRef.current?.click()

  const onDrop = (e) => {
    e.preventDefault()
    depth.current = 0
    setDragging(false)
    if (locked) return
    onAddFiles(Array.from(e.dataTransfer.files || []))
  }

  return (
    <section aria-labelledby="resumes-heading" className="space-y-3">
      <div className="flex items-baseline justify-between">
        <h2 id="resumes-heading" className="text-md font-semibold tracking-[-0.01em]">
          Resumes
        </h2>
        {items.length > 0 && (
          <span className="num text-2xs text-ink-3">
            {items.length} / {limits.max_files}
          </span>
        )}
      </div>

      <div
        role="button"
        tabIndex={locked ? -1 : 0}
        aria-disabled={locked}
        aria-label="Upload PDF or DOCX resumes: drop files here or press Enter to browse"
        data-active={dragging}
        onClick={openPicker}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault()
            openPicker()
          }
        }}
        onDragEnter={(e) => {
          e.preventDefault()
          depth.current += 1
          setDragging(true)
        }}
        onDragOver={(e) => e.preventDefault()}
        onDragLeave={() => {
          depth.current -= 1
          if (depth.current <= 0) setDragging(false)
        }}
        onDrop={onDrop}
        className={clsx(
          'dropzone relative flex flex-col items-center justify-center rounded-md border px-6 py-7 text-center transition-colors',
          dragging ? 'border-signal/40 bg-signal/[0.06]' : 'border-border bg-surface/40 hover:bg-surface',
          locked ? 'cursor-not-allowed opacity-60' : 'cursor-pointer',
        )}
      >
        <span className="crop crop-tl" />
        <span className="crop crop-tr" />
        <span className="crop crop-bl" />
        <span className="crop crop-br" />
        <FileUp size={20} className={clsx('mb-2 transition-colors', dragging ? 'text-signal' : 'text-ink-3')} />
        <p className="text-sm text-ink">{dragging ? 'Release to add resumes' : 'Drop PDF or DOCX resumes here'}</p>
        <p className="mt-0.5 text-xs text-ink-3">
          or <span className="text-ink-2 underline decoration-ink-3/60 underline-offset-2">browse files</span>, PDF or DOCX up to{' '}
          {limits.max_file_mb} MB each
        </p>
        <input
          ref={inputRef}
          type="file"
          accept="application/pdf,.pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,.docx"
          multiple
          hidden
          onChange={(e) => {
            onAddFiles(Array.from(e.target.files || []))
            e.target.value = ''
          }}
        />
      </div>

      <div className="flex items-center justify-between">
        <Tooltip content="Eight fictional candidates rendered as real PDFs by the API, with a spread of fits across the templates.">
          <button type="button" className="btn-ghost -ml-2 h-7 px-2 text-xs" onClick={onLoadSamples} disabled={locked || loadingSamples}>
            {loadingSamples ? <Loader2 size={13} className="animate-spin" /> : <FileText size={13} />}
            {loadingSamples ? 'Loading samples…' : 'Use sample resumes'}
          </button>
        </Tooltip>
        {items.length > 0 && !locked && (
          <button type="button" className="btn-ghost -mr-2 h-7 px-2 text-xs" onClick={onClear}>
            <Trash2 size={13} />
            Remove all
          </button>
        )}
      </div>

      {rejected.length > 0 && (
        <div role="alert" className="relative rounded-sm border border-soft/25 bg-soft/[0.06] px-3 py-2 pr-8 text-xs text-soft animate-fade-in">
          <ul className="space-y-0.5">
            {rejected.map((r) => (
              <li key={r.name + r.reason}>
                <span className="text-ink">{r.name}</span> was skipped: {r.reason}
              </li>
            ))}
          </ul>
          <button
            type="button"
            className="absolute right-1.5 top-1.5 rounded-xs p-0.5 text-soft/70 hover:text-soft"
            onClick={onDismissRejected}
            aria-label="Dismiss"
          >
            <X size={13} />
          </button>
        </div>
      )}

      {items.length > 0 && (
        <ul
          aria-live="polite"
          className="scroll-thin max-h-[340px] divide-y divide-border/60 overflow-y-auto rounded-md border border-border bg-surface/40"
        >
          {items.map((item) => (
            <FileRow key={item.id} item={item} onRemove={onRemove} locked={locked} score={scores[item.id]} />
          ))}
        </ul>
      )}
    </section>
  )
}
