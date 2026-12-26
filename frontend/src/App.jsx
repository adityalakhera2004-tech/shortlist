import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import clsx from 'clsx'
import { AlertTriangle, Download, RefreshCw, Square, X } from 'lucide-react'
import TopBar from './components/TopBar'
import JobDescriptionPanel from './components/JobDescriptionPanel'
import ResumeUploader from './components/ResumeUploader'
import FiltersBar from './components/FiltersBar'
import CandidateList from './components/CandidateList'
import MatchDrawer from './components/MatchDrawer'
import { useApiHealth } from './hooks/useApiHealth'
import { useJobProfile } from './hooks/useJobProfile'
import { ApiError, fetchSampleResumeFile, getSampleResumes, getTemplates, screenResumes } from './lib/api'
import { downloadText, isAcceptedResume, toCsv, uid } from './lib/scoring'
import { EMPTY_FILTERS, filterAndSort, median, nextSort, rankCandidates } from './lib/ranking'

// Set only for the hosted demo build (see the root Dockerfile).
const DEMO_NOTICE = import.meta.env.VITE_DEMO_NOTICE === '1'

const DEFAULT_LIMITS = { max_file_mb: 8, max_files: 40, min_jd_chars: 60, max_jd_chars: 20000 }

function EmptyState({ hasJd, hasFiles }) {
  const steps = [
    { done: hasJd, title: 'Describe the role', body: 'Pick a template or paste a job description. Detected skills appear under the editor.' },
    { done: hasFiles, title: 'Add resumes', body: 'Drop PDF or DOCX files into the uploader, or use the eight sample resumes.' },
    { done: false, title: 'Screen and review', body: 'Candidates are ranked by match. Open any row for the evidence behind its score.' },
  ]
  return (
    <div className="mx-auto max-w-[460px] px-6 py-20">
      <h2 className="text-lg font-semibold tracking-[-0.01em]">No candidates screened yet</h2>
      <p className="mt-1 text-sm text-ink-3">Three steps to a ranked shortlist.</p>
      <ol className="mt-8 space-y-6">
        {steps.map((s, i) => (
          <li key={s.title} className="grid grid-cols-[28px_1fr] gap-3">
            <span
              className={clsx(
                'num flex h-6 w-6 items-center justify-center rounded-sm border text-xs',
                s.done ? 'border-match/40 bg-match/10 text-match' : 'border-border text-ink-3',
              )}
            >
              {s.done ? '✓' : i + 1}
            </span>
            <div>
              <h3 className={clsx('text-sm font-medium', s.done ? 'text-ink-2' : 'text-ink')}>{s.title}</h3>
              <p className="mt-0.5 text-sm leading-relaxed text-ink-3">{s.body}</p>
            </div>
          </li>
        ))}
      </ol>
    </div>
  )
}

function Banner({ tone = 'warn', children, action, onDismiss }) {
  return (
    <div
      role={tone === 'error' ? 'alert' : 'status'}
      className={clsx(
        'mx-4 mt-4 flex items-start gap-2.5 rounded-sm border px-3 py-2.5 text-sm animate-fade-in lg:mx-6',
        tone === 'error' ? 'border-gap/30 bg-gap/[0.07] text-gap' : 'border-soft/25 bg-soft/[0.06] text-soft',
      )}
    >
      <AlertTriangle size={14} className="mt-[3px] shrink-0" />
      <div className="flex-1 leading-relaxed">{children}</div>
      {action}
      {onDismiss && (
        <button type="button" onClick={onDismiss} className="rounded-xs p-0.5 opacity-70 hover:opacity-100" aria-label="Dismiss">
          <X size={14} />
        </button>
      )}
    </div>
  )
}

export default function App() {
  const health = useApiHealth()
  const limits = health.data?.limits ?? DEFAULT_LIMITS
  const defaultWeight = Math.round((health.data?.semantic_weight ?? 0.6) * 100)

  // Job description
  const [templates, setTemplates] = useState([])
  const [templateId, setTemplateId] = useState(null)
  const [jd, setJd] = useState('')
  const profileState = useJobProfile(jd)

  // Files & results
  const [files, setFiles] = useState([])
  const [rejected, setRejected] = useState([])
  const [candidates, setCandidates] = useState({})
  const [run, setRun] = useState({ status: 'idle', total: 0, finished: 0, engine: null, elapsedMs: null, jd: null })
  const [runError, setRunError] = useState(null)
  const [loadingSamples, setLoadingSamples] = useState(false)
  const abortRef = useRef(null)

  // View state
  const [weight, setWeight] = useState(60)
  const weightTouched = useRef(false)
  const [filters, setFilters] = useState(EMPTY_FILTERS)
  const [sort, setSort] = useState({ key: 'overall', dir: 'desc' })
  const [selectedId, setSelectedId] = useState(null)

  const running = run.status === 'running'

  // Refs mirror state for handlers that must read the latest value synchronously
  const jdRef = useRef(jd)
  jdRef.current = jd
  const filesRef = useRef(files)
  filesRef.current = files

  // Load templates once the API is reachable; pre-select the first for a fast demo.
  useEffect(() => {
    if (health.state !== 'online' || templates.length) return
    getTemplates()
      .then((list) => {
        setTemplates(list)
        if (list.length && !jdRef.current.trim()) {
          setTemplateId(list[0].id)
          setJd(list[0].description)
        }
      })
      .catch(() => {})
  }, [health.state, templates.length])

  // Adopt the server's default weighting until the user moves the slider.
  useEffect(() => {
    if (!weightTouched.current) setWeight(defaultWeight)
  }, [defaultWeight])

  const changeWeight = useCallback((v) => {
    weightTouched.current = true
    setWeight(v)
  }, [])

  const selectTemplate = (t) => {
    setTemplateId(t.id)
    setJd(t.description)
  }

  const editJd = (value) => {
    setJd(value)
    const t = templates.find((x) => x.id === templateId)
    if (t && t.description !== value) setTemplateId(null)
  }

  const addFiles = useCallback(
    (incoming) => {
      const skipped = []
      const accepted = []
      const current = filesRef.current
      const keys = new Set(current.map((f) => `${f.name}:${f.size}`))
      for (const file of incoming) {
        if (!isAcceptedResume(file)) {
          skipped.push({ name: file.name, reason: 'only PDF and DOCX files are accepted.' })
        } else if (file.size > limits.max_file_mb * 1024 * 1024) {
          skipped.push({ name: file.name, reason: `larger than ${limits.max_file_mb} MB.` })
        } else if (file.size === 0) {
          skipped.push({ name: file.name, reason: 'the file is empty.' })
        } else if (keys.has(`${file.name}:${file.size}`)) {
          skipped.push({ name: file.name, reason: 'already in the list.' })
        } else if (current.length + accepted.length >= limits.max_files) {
          skipped.push({ name: file.name, reason: `the batch limit is ${limits.max_files} files.` })
        } else {
          keys.add(`${file.name}:${file.size}`)
          accepted.push({ id: uid(), file, name: file.name, size: file.size, status: 'queued', error: null })
        }
      }
      if (accepted.length) {
        const next = [...current, ...accepted]
        filesRef.current = next // allow back-to-back calls before re-render
        setFiles(next)
      }
      setRejected(skipped)
    },
    [limits.max_file_mb, limits.max_files],
  )

  const removeFile = (id) => {
    setFiles((fs) => fs.filter((f) => f.id !== id))
    setCandidates(({ [id]: _removed, ...rest }) => rest)
    if (selectedId === id) setSelectedId(null)
  }

  const clearFiles = () => {
    setFiles([])
    setCandidates({})
    setRejected([])
    setSelectedId(null)
    setRun((r) => ({ ...r, status: 'idle', total: 0, finished: 0 }))
  }

  const loadSamples = async () => {
    setLoadingSamples(true)
    setRunError(null)
    try {
      const samples = await getSampleResumes()
      const loaded = await Promise.all(samples.map(fetchSampleResumeFile))
      addFiles(loaded)
    } catch (err) {
      setRunError(err instanceof ApiError ? err.message : 'Could not load the sample resumes.')
    } finally {
      setLoadingSamples(false)
    }
  }

  const patchFile = (id, patch) => setFiles((fs) => fs.map((f) => (f.id === id ? { ...f, ...patch } : f)))

  const handleEvent = useCallback((event) => {
    switch (event.event) {
      case 'start':
        setRun((r) => ({ ...r, engine: event.engine, total: event.total }))
        break
      case 'stage':
        patchFile(event.id, {
          status: event.stage,
          ...(event.pages ? { pages: event.pages, words: event.words } : {}),
        })
        break
      case 'error':
        patchFile(event.id, { status: 'error', error: event.message })
        setRun((r) => ({ ...r, finished: r.finished + 1 }))
        break
      case 'result':
        setCandidates((c) => ({ ...c, [event.id]: event.candidate }))
        patchFile(event.id, { status: 'done', error: null })
        setRun((r) => ({ ...r, finished: r.finished + 1 }))
        break
      case 'fatal':
        setRunError(event.message)
        break
      case 'done':
        setRun((r) => ({ ...r, status: 'done', elapsedMs: event.elapsed_ms }))
        break
      default:
        break
    }
  }, [])

  const jdValid = jd.trim().length >= limits.min_jd_chars
  const canRun = !running && jdValid && files.length > 0 && health.state === 'online'

  const startScreening = async () => {
    if (!canRun) return
    const controller = new AbortController()
    abortRef.current = controller
    const snapshot = jd
    setRunError(null)
    setCandidates({})
    setSelectedId(null)
    setFiles((fs) => fs.map((f) => ({ ...f, status: 'uploading', error: null })))
    setRun({ status: 'running', total: files.length, finished: 0, engine: null, elapsedMs: null, jd: snapshot })
    try {
      await screenResumes({
        jobDescription: snapshot,
        items: files.map((f) => ({ id: f.id, file: f.file })),
        onEvent: handleEvent,
        signal: controller.signal,
      })
      // Stream ended without a 'done' event (e.g. server restarted mid-run)
      setRun((r) => (r.status === 'running' ? { ...r, status: 'done' } : r))
    } catch (err) {
      if (err?.name === 'AbortError') {
        setRun((r) => ({ ...r, status: 'cancelled' }))
      } else {
        setRunError(
          err instanceof ApiError
            ? `${err.message}${err.requestId ? ` (request ${err.requestId})` : ''}`
            : `Screening failed: ${err?.message || 'unknown error'}`,
        )
        setRun((r) => ({ ...r, status: 'failed' }))
      }
    } finally {
      abortRef.current = null
      // Anything still in flight goes back to queued so it can be re-run
      setFiles((fs) =>
        fs.map((f) => (['uploading', 'parsing', 'parsed', 'scoring'].includes(f.status) ? { ...f, status: 'queued' } : f)),
      )
    }
  }

  const cancelScreening = () => abortRef.current?.abort()

  useEffect(() => () => abortRef.current?.abort(), [])

  // ── Derived: ranking, filtering, sorting ──────────────────────────────────
  const ranked = useMemo(() => rankCandidates(Object.values(candidates), weight), [candidates, weight])
  const visible = useMemo(() => filterAndSort(ranked, filters, sort), [ranked, filters, sort])
  const onSort = (key) => setSort((s) => nextSort(s, key))

  const skillOptions = useMemo(() => {
    const map = new Map()
    for (const s of profileState.profile.skills) map.set(s.name, s)
    for (const c of Object.values(candidates)) {
      for (const s of [...c.matched_skills, ...c.missing_skills]) if (!map.has(s.name)) map.set(s.name, s)
    }
    return [...map.values()]
  }, [profileState.profile, candidates])

  const pendingFiles = running ? files.filter((f) => !candidates[f.id] && f.status !== 'error') : []
  const failedFiles = files.filter((f) => f.status === 'error')
  const scores = useMemo(() => Object.fromEntries(ranked.map((r) => [r.candidate.id, r.overall])), [ranked])

  const selectedIndex = visible.findIndex((r) => r.candidate.id === selectedId)
  const selectedRow = ranked.find((r) => r.candidate.id === selectedId) ?? null

  const stale = ranked.length > 0 && !running && run.jd !== null && run.jd.trim() !== jd.trim()
  const hasResults = ranked.length > 0 || running || failedFiles.length > 0
  const medianScore = median(ranked.map((r) => r.overall))

  let runLabel = files.length ? `Screen ${files.length} ${files.length === 1 ? 'resume' : 'resumes'}` : 'Screen resumes'
  if (running) runLabel = `Screening ${Math.min(run.finished + 1, run.total)} of ${run.total}…`
  let blocker = null
  if (health.state === 'offline') blocker = 'The API is offline.'
  else if (!jd.trim()) blocker = 'Add a job description first.'
  else if (!jdValid) blocker = `The job description needs at least ${limits.min_jd_chars} characters.`
  else if (!files.length) blocker = 'Add at least one PDF or DOCX resume.'

  return (
    <div className="min-h-screen">
      <TopBar health={health} />
      <div className="lg:grid lg:grid-cols-[minmax(380px,440px)_1fr]">
        {/* Left rail */}
        <aside className="border-border/70 lg:sticky lg:top-14 lg:flex lg:h-[calc(100vh-3.5rem)] lg:flex-col lg:border-r">
          <div className="scroll-thin space-y-8 px-4 py-5 lg:flex-1 lg:overflow-y-auto lg:px-5">
            <JobDescriptionPanel
              templates={templates}
              templateId={templateId}
              onSelectTemplate={selectTemplate}
              value={jd}
              onChange={editJd}
              minChars={limits.min_jd_chars}
              profileState={profileState}
            />
            <div className="h-px bg-border/60" />
            {DEMO_NOTICE && (
              <p role="note" className="rounded-sm border border-soft/25 bg-soft/[0.06] px-3 py-2 text-xs leading-relaxed text-soft">
                Demo: use the sample resumes and don&apos;t upload real personal data. Nothing is stored.
              </p>
            )}
            <ResumeUploader
              items={files}
              scores={scores}
              onAddFiles={addFiles}
              onRemove={removeFile}
              onClear={clearFiles}
              onLoadSamples={loadSamples}
              loadingSamples={loadingSamples}
              locked={running}
              rejected={rejected}
              onDismissRejected={() => setRejected([])}
              limits={limits}
            />
          </div>
          <div className="sticky bottom-0 border-t border-border/70 bg-canvas/90 px-4 py-3 backdrop-blur-md lg:px-5">
            <div className="flex items-center gap-2">
              <button type="button" className="btn-primary h-9 flex-1" onClick={startScreening} disabled={!canRun}>
                {running && <span className="h-3 w-3 animate-spin rounded-full border-2 border-canvas/30 border-t-canvas" />}
                {runLabel}
              </button>
              {running && (
                <button type="button" className="btn-outline h-9" onClick={cancelScreening}>
                  <Square size={11} className="fill-current" />
                  Cancel
                </button>
              )}
            </div>
            {running && (
              <div className="mt-2.5 h-[3px] overflow-hidden rounded-full bg-raised">
                <div
                  className="h-full rounded-full bg-signal transition-[width] duration-500"
                  style={{ width: `${run.total ? (run.finished / run.total) * 100 : 0}%` }}
                />
              </div>
            )}
            {!running && blocker && <p className="mt-2 text-xs text-ink-3">{blocker}</p>}
          </div>
        </aside>

        {/* Results */}
        <main className="min-w-0 pb-16">
          <div className="flex flex-wrap items-end justify-between gap-3 px-4 pb-3 pt-5 lg:px-6">
            <div>
              <h1 className="text-xl font-semibold tracking-[-0.02em]">Ranked candidates</h1>
              <p className="num mt-1 flex flex-wrap gap-x-4 gap-y-1 text-sm text-ink-3">
                {ranked.length > 0 ? (
                  <>
                    <span>
                      <span className="text-ink-2">{ranked.length}</span> screened
                    </span>
                    {failedFiles.length > 0 && (
                      <span>
                        <span className="text-gap">{failedFiles.length}</span> failed
                      </span>
                    )}
                    <span>
                      Top <span className="text-ink-2">{Math.round(ranked[0].overall)}</span>
                    </span>
                    <span>
                      Median <span className="text-ink-2">{Math.round(medianScore)}</span>
                    </span>
                    {visible.length !== ranked.length && (
                      <span>
                        Showing <span className="text-ink-2">{visible.length}</span>
                      </span>
                    )}
                    {run.elapsedMs != null && <span>{(run.elapsedMs / 1000).toFixed(1)}s</span>}
                  </>
                ) : running ? (
                  <span>Reading resumes…</span>
                ) : (
                  <span>Results appear here as each resume is scored.</span>
                )}
              </p>
            </div>
            {ranked.length > 0 && (
              <button
                type="button"
                className="btn-outline"
                onClick={() => downloadText(`shortlist-${new Date().toISOString().slice(0, 10)}.csv`, toCsv(visible))}
              >
                <Download size={13} />
                Export CSV
              </button>
            )}
          </div>

          {runError && (
            <Banner tone="error" onDismiss={() => setRunError(null)}>
              {runError}
            </Banner>
          )}
          {run.status === 'cancelled' && ranked.length > 0 && (
            <Banner onDismiss={() => setRun((r) => ({ ...r, status: 'done' }))}>
              Screening was cancelled. Showing the {ranked.length} resumes scored before it stopped.
            </Banner>
          )}
          {stale && (
            <Banner
              action={
                <button type="button" className="btn-outline h-7 shrink-0 border-soft/30 px-2 text-xs text-soft hover:bg-soft/10" onClick={startScreening} disabled={!canRun}>
                  <RefreshCw size={12} />
                  Rescreen
                </button>
              }
            >
              The job description changed after these scores were calculated.
            </Banner>
          )}

          {hasResults ? (
            <>
              <div className="mt-2">
                <FiltersBar
                  filters={filters}
                  setFilters={setFilters}
                  weight={weight}
                  setWeight={changeWeight}
                  skillOptions={skillOptions}
                  defaultWeight={defaultWeight}
                />
              </div>
              <CandidateList
                rows={visible}
                pending={pendingFiles}
                failed={failedFiles}
                weight={weight}
                threshold={filters.minScore}
                sort={sort}
                onSort={onSort}
                onOpen={setSelectedId}
              />
              {ranked.length > 0 && visible.length === 0 && (
                <div className="px-6 py-16 text-center">
                  <p className="text-sm text-ink-2">No candidates match these filters.</p>
                  <button
                    type="button"
                    className="btn-outline mt-3"
                    onClick={() => setFilters(EMPTY_FILTERS)}
                  >
                    Clear filters
                  </button>
                </div>
              )}
            </>
          ) : (
            <EmptyState hasJd={jdValid} hasFiles={files.length > 0} />
          )}
        </main>
      </div>

      {selectedRow && (
        <MatchDrawer
          row={selectedRow}
          total={ranked.length}
          weight={weight}
          threshold={filters.minScore}
          onClose={() => setSelectedId(null)}
          hasPrev={selectedIndex > 0}
          hasNext={selectedIndex >= 0 && selectedIndex < visible.length - 1}
          onPrev={() => selectedIndex > 0 && setSelectedId(visible[selectedIndex - 1].candidate.id)}
          onNext={() => selectedIndex < visible.length - 1 && setSelectedId(visible[selectedIndex + 1].candidate.id)}
        />
      )}
    </div>
  )
}
