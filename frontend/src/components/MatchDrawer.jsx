import { useEffect, useRef, useState } from 'react'
import clsx from 'clsx'
import { AlertTriangle, Check, ChevronDown, ChevronLeft, ChevronRight, Copy, Globe, Link2, Mail, MapPin, Phone, X } from 'lucide-react'
import Highlight from './Highlight'
import ScoreMeter from './ScoreMeter'
import SkillChip from './SkillChip'
import Tooltip from './Tooltip'
import { displayName, tierFor } from '../lib/scoring'

function Section({ title, aside, children }) {
  return (
    <section className="border-t border-border/60 px-5 py-5 sm:px-6">
      <div className="mb-3 flex items-baseline justify-between gap-3">
        <h3 className="text-sm font-semibold text-ink">{title}</h3>
        {aside && <span className="text-xs text-ink-3">{aside}</span>}
      </div>
      {children}
    </section>
  )
}

function ContactItem({ icon: Icon, children, href, copy }) {
  const [copied, setCopied] = useState(false)
  const content = href ? (
    <a href={href} target={href.startsWith('http') ? '_blank' : undefined} rel="noreferrer" className="truncate hover:text-ink hover:underline underline-offset-2">
      {children}
    </a>
  ) : (
    <span className="truncate">{children}</span>
  )
  return (
    <li className="group flex min-w-0 items-center gap-2 text-sm text-ink-2">
      <Icon size={13} className="shrink-0 text-ink-3" />
      {content}
      {copy && (
        <button
          type="button"
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(copy)
              setCopied(true)
              setTimeout(() => setCopied(false), 1400)
            } catch {
              /* clipboard unavailable (insecure context) */
            }
          }}
          className="rounded-xs p-0.5 text-ink-3 opacity-0 transition hover:text-ink group-hover:opacity-100 focus-visible:opacity-100"
          aria-label={copied ? 'Copied' : `Copy ${copy}`}
        >
          {copied ? <Check size={12} className="text-match" /> : <Copy size={12} />}
        </button>
      )}
    </li>
  )
}

function shortUrl(url) {
  return url.replace(/^https?:\/\/(www\.)?/, '').replace(/\/$/, '')
}

function Breakdown({ candidate, weight }) {
  const s = candidate.scores
  const rows = [
    ['Required skills', `${s.required_matched} of ${s.required_total}`],
    ['Nice-to-have skills', `${s.preferred_matched} of ${s.preferred_total}`],
    ['Key phrases', `${s.keyphrases_matched} of ${s.keyphrases_total}`],
    ['Weighted skill coverage', `${Math.round(s.skill_coverage)}%`],
  ]
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <div className="rounded-md border border-border bg-canvas/40 p-3.5">
        <div className="flex items-baseline justify-between">
          <span className="text-xs text-ink-2">Keyword overlap</span>
          <span className="num text-lg font-semibold text-steel">{Math.round(s.keyword)}</span>
        </div>
        <p className="mt-0.5 text-2xs text-ink-3">{100 - weight}% of the overall score</p>
        <dl className="mt-3 space-y-1.5">
          {rows.map(([k, v]) => (
            <div key={k} className="flex justify-between text-xs">
              <dt className="text-ink-3">{k}</dt>
              <dd className="num text-ink-2">{v}</dd>
            </div>
          ))}
        </dl>
      </div>
      <div className="rounded-md border border-border bg-canvas/40 p-3.5">
        <div className="flex items-baseline justify-between">
          <span className="text-xs text-ink-2">Semantic alignment</span>
          <span className="num text-lg font-semibold text-signal">{Math.round(s.semantic)}</span>
        </div>
        <p className="mt-0.5 text-2xs text-ink-3">{weight}% of the overall score</p>
        <dl className="mt-3 space-y-1.5">
          <div className="flex justify-between text-xs">
            <dt className="text-ink-3">Raw cosine similarity</dt>
            <dd className="num text-ink-2">{s.semantic_raw.toFixed(3)}</dd>
          </div>
          <div className="flex justify-between text-xs">
            <dt className="text-ink-3">Engine</dt>
            <dd className="text-ink-2">{candidate.engine}</dd>
          </div>
          <div className="flex justify-between text-xs">
            <dt className="text-ink-3">Requirements with a strong line</dt>
            <dd className="num text-ink-2">
              {candidate.evidence.filter((e) => e.strength >= 0.5).length} of {candidate.evidence.length}
            </dd>
          </div>
        </dl>
      </div>
    </div>
  )
}

function SkillGroup({ title, matched, missing, missingVariant }) {
  if (!matched.length && !missing.length) return null
  return (
    <div>
      <div className="mb-1.5 flex items-baseline gap-2">
        <h4 className="text-xs font-medium text-ink-2">{title}</h4>
        <span className="num text-2xs text-ink-3">
          {matched.length} of {matched.length + missing.length}
        </span>
      </div>
      <div className="flex flex-wrap gap-1">
        {matched.map((s) => (
          <SkillChip
            key={s.name}
            label={s.name}
            variant="matched"
            implied={!!s.implied_by}
            tooltip={
              s.implied_by
                ? `Inferred from ${s.implied_by}${s.evidence ? `: “${s.evidence}”` : ''}`
                : s.evidence
                  ? `“${s.evidence}”`
                  : `Mentioned ${s.mentions}×`
            }
          />
        ))}
        {missing.map((s) => (
          <SkillChip key={s.name} label={s.name} variant={missingVariant} tooltip={`Not found in the resume (${s.category})`} />
        ))}
      </div>
    </div>
  )
}

function EvidenceList({ evidence }) {
  const [showAll, setShowAll] = useState(false)
  const sorted = [...evidence].sort((a, b) => b.strength - a.strength)
  const shown = showAll ? sorted : sorted.slice(0, 5)
  if (!evidence.length) return <p className="text-sm text-ink-3">No requirement sentences were found in the job description.</p>
  return (
    <>
      <ol className="space-y-4">
        {shown.map((e, i) => (
          <li key={i} className="grid grid-cols-[44px_1fr] gap-3">
            <div className="pt-0.5">
              <span className="num block text-sm text-ink">{Math.round(e.strength * 100)}</span>
              <span className="mt-1 block h-[3px] overflow-hidden rounded-full bg-raised">
                <span
                  className={clsx('block h-full rounded-full', e.strength >= 0.5 ? 'bg-signal' : e.strength >= 0.2 ? 'bg-ink-3' : 'bg-gap/70')}
                  style={{ width: `${Math.max(4, e.strength * 100)}%` }}
                />
              </span>
            </div>
            <div className="min-w-0 space-y-1.5">
              <p className="text-xs leading-relaxed text-ink-3">{e.requirement}</p>
              <p
                className={clsx(
                  'border-l-2 pl-3 text-sm leading-relaxed',
                  e.strength >= 0.2 ? 'border-signal/50 text-ink' : 'border-border text-ink-3',
                )}
              >
                {e.strength >= 0.2 ? <Highlight text={e.resume_line} terms={e.shared_terms} /> : 'No closely related line in the resume.'}
              </p>
            </div>
          </li>
        ))}
      </ol>
      {sorted.length > 5 && (
        <button type="button" onClick={() => setShowAll((v) => !v)} className="btn-ghost -ml-2 mt-3 h-7 px-2 text-xs">
          <ChevronDown size={13} className={clsx('transition-transform', showAll && 'rotate-180')} />
          {showAll ? 'Show fewer' : `Show all ${sorted.length} requirements`}
        </button>
      )}
    </>
  )
}

export default function MatchDrawer({ row, total, weight, threshold, onClose, onPrev, onNext, hasPrev, hasNext }) {
  const closeRef = useRef(null)
  const panelRef = useRef(null)
  const scrollRef = useRef(null)

  // Focus management: focus close on open, restore on close
  useEffect(() => {
    const previous = document.activeElement
    closeRef.current?.focus()
    const { overflow } = document.body.style
    document.body.style.overflow = 'hidden'
    return () => {
      document.body.style.overflow = overflow
      if (previous instanceof HTMLElement) previous.focus()
    }
  }, [])

  // Reset scroll when moving between candidates
  useEffect(() => {
    scrollRef.current?.scrollTo({ top: 0 })
  }, [row?.candidate.id])

  useEffect(() => {
    const onKey = (e) => {
      const typing = ['INPUT', 'TEXTAREA'].includes(document.activeElement?.tagName)
      if (e.key === 'Escape') onClose()
      else if (!typing && (e.key === 'ArrowRight' || e.key === 'j') && hasNext) onNext()
      else if (!typing && (e.key === 'ArrowLeft' || e.key === 'k') && hasPrev) onPrev()
      else if (e.key === 'Tab' && panelRef.current) {
        // Keep focus inside the dialog
        const focusables = panelRef.current.querySelectorAll('a[href], button:not([disabled]), [tabindex="0"], summary')
        if (!focusables.length) return
        const first = focusables[0]
        const last = focusables[focusables.length - 1]
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault()
          last.focus()
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault()
          first.focus()
        }
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose, onNext, onPrev, hasNext, hasPrev])

  if (!row) return null
  const { candidate: c, overall, rank } = row
  const tier = tierFor(overall)
  const contact = c.contact
  const hard = (list) => list.filter((s) => s.kind === 'hard')
  const req = (list) => list.filter((s) => s.importance === 'required')
  const pref = (list) => list.filter((s) => s.importance === 'preferred')
  const softMatched = c.matched_skills.filter((s) => s.kind === 'soft')
  const softMissing = c.missing_skills.filter((s) => s.kind === 'soft')

  return (
    <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-labelledby="drawer-title">
      <div className="absolute inset-0 bg-[rgb(8_9_12/0.55)] backdrop-blur-[2px] animate-fade-in" onClick={onClose} />
      <div
        ref={panelRef}
        className="relative flex h-full w-full max-w-[660px] flex-col border-l border-border bg-surface shadow-[-24px_0_60px_-20px_rgb(0_0_0/0.6)] animate-drawer-in"
      >
        {/* Header */}
        <div className="border-b border-border/70 bg-surface/90 px-5 pb-4 pt-4 backdrop-blur-md sm:px-6">
          <div className="flex items-center justify-between gap-3">
            <span className="num text-xs text-ink-3">
              Rank {rank} of {total}
            </span>
            <div className="flex items-center gap-1">
              <Tooltip content="Previous (←)" side="bottom">
                <button type="button" className="btn-ghost h-7 w-7 px-0" onClick={onPrev} disabled={!hasPrev} aria-label="Previous candidate">
                  <ChevronLeft size={15} />
                </button>
              </Tooltip>
              <Tooltip content="Next (→)" side="bottom">
                <button type="button" className="btn-ghost h-7 w-7 px-0" onClick={onNext} disabled={!hasNext} aria-label="Next candidate">
                  <ChevronRight size={15} />
                </button>
              </Tooltip>
              <button ref={closeRef} type="button" className="btn-ghost h-7 w-7 px-0" onClick={onClose} aria-label="Close details">
                <X size={15} />
              </button>
            </div>
          </div>

          <div className="mt-3 flex items-end justify-between gap-4">
            <div className="min-w-0">
              <h2 id="drawer-title" className="truncate text-xl font-semibold tracking-[-0.02em]">
                {displayName(c)}
              </h2>
              <p className="mt-0.5 truncate text-sm text-ink-2">{c.headline || c.file_name}</p>
            </div>
            <div className="shrink-0 text-right">
              <span className="num block text-3xl font-semibold leading-none tracking-[-0.04em]">{Math.round(overall)}</span>
              <span className={clsx('text-xs', tier.tone)}>{tier.label} match</span>
            </div>
          </div>
          <ScoreMeter key={c.id} semantic={c.scores.semantic} keyword={c.scores.keyword} weight={weight} threshold={threshold} size="lg" className="mt-4" />
          <p className="num mt-2 text-2xs text-ink-3">
            <span className="text-signal">{weight}% × {Math.round(c.scores.semantic)} semantic</span>
            {' + '}
            <span className="text-steel">{100 - weight}% × {Math.round(c.scores.keyword)} keyword</span>
            {' = '}
            <span className="text-ink-2">{overall.toFixed(1)}</span>
          </p>
        </div>

        <div ref={scrollRef} className="scroll-thin flex-1 overflow-y-auto">
          {/* Contact */}
          <div className="px-5 py-4 sm:px-6">
            <ul className="grid gap-x-6 gap-y-1.5 sm:grid-cols-2">
              {contact.email && (
                <ContactItem icon={Mail} href={`mailto:${contact.email}`} copy={contact.email}>
                  {contact.email}
                </ContactItem>
              )}
              {contact.phone && (
                <ContactItem icon={Phone} href={`tel:${contact.phone.replace(/[^\d+]/g, '')}`} copy={contact.phone}>
                  {contact.phone}
                </ContactItem>
              )}
              {contact.location && <ContactItem icon={MapPin}>{contact.location}</ContactItem>}
              {contact.linkedin && (
                <ContactItem icon={Link2} href={contact.linkedin}>
                  {shortUrl(contact.linkedin)}
                </ContactItem>
              )}
              {contact.github && (
                <ContactItem icon={Link2} href={contact.github}>
                  {shortUrl(contact.github)}
                </ContactItem>
              )}
              {contact.website && (
                <ContactItem icon={Globe} href={contact.website}>
                  {shortUrl(contact.website)}
                </ContactItem>
              )}
              {!contact.email && !contact.phone && <li className="text-sm text-ink-3">No contact details found in the resume.</li>}
            </ul>
          </div>

          {c.warnings.length > 0 && (
            <div className="mx-5 mb-4 flex gap-2 rounded-sm border border-soft/25 bg-soft/[0.06] px-3 py-2 text-xs text-soft sm:mx-6">
              <AlertTriangle size={13} className="mt-0.5 shrink-0" />
              <ul className="space-y-0.5">
                {c.warnings.map((w) => (
                  <li key={w}>{w}</li>
                ))}
              </ul>
            </div>
          )}

          <Section title="Why this score">
            <ul className="space-y-2">
              {c.rationale.map((line) => (
                <li key={line} className="flex gap-2.5 text-sm leading-relaxed text-ink-2">
                  <span className="mt-[9px] h-1 w-1 shrink-0 rounded-[1px] bg-ink-3" />
                  {line}
                </li>
              ))}
            </ul>
          </Section>

          <Section title="Score breakdown">
            <Breakdown candidate={c} weight={weight} />
          </Section>

          <Section title="Skills" aside="Hover a skill to see where it appears">
            <div className="space-y-4">
              <SkillGroup title="Must have" matched={req(hard(c.matched_skills))} missing={req(hard(c.missing_skills))} missingVariant="missing" />
              <SkillGroup title="Nice to have" matched={pref(hard(c.matched_skills))} missing={pref(hard(c.missing_skills))} missingVariant="missing-soft" />
              <SkillGroup title="Soft skills" matched={softMatched} missing={softMissing} missingVariant="missing-soft" />
              {c.extra_skills.length > 0 && (
                <div>
                  <h4 className="mb-1.5 text-xs font-medium text-ink-2">Also brings</h4>
                  <div className="flex flex-wrap gap-1">
                    {c.extra_skills.map((s) => (
                      <SkillChip key={s} label={s} variant="neutral" />
                    ))}
                  </div>
                </div>
              )}
              {(c.matched_keyphrases.length > 0 || c.missing_keyphrases.length > 0) && (
                <div>
                  <h4 className="mb-1.5 text-xs font-medium text-ink-2">Key phrases</h4>
                  <div className="flex flex-wrap gap-1">
                    {c.matched_keyphrases.map((p) => (
                      <SkillChip key={p} label={p} variant="matched" />
                    ))}
                    {c.missing_keyphrases.map((p) => (
                      <span key={p} className="inline-flex h-[22px] items-center rounded-xs px-1.5 text-xs text-ink-3 line-through decoration-ink-3/50">
                        {p}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </Section>

          <Section title="Requirement evidence" aside="Best-matching resume line per requirement">
            <EvidenceList evidence={c.evidence} />
          </Section>

          <Section
            title="Experience"
            aside={c.years_experience != null ? `${c.years_experience} years, ${c.years_basis?.toLowerCase()}` : 'Years not detected'}
          >
            {c.summary && <p className="mb-4 text-sm leading-relaxed text-ink-2">{c.summary}</p>}
            {c.roles.length > 0 && (
              <ol className="mb-4 space-y-2 border-l border-border pl-4">
                {c.roles.map((r, i) => (
                  <li key={i} className="relative">
                    <span className="absolute -left-[19px] top-[7px] h-[5px] w-[5px] rounded-full bg-ink-3" />
                    <span className="block text-sm text-ink">{r.title}</span>
                    {r.period && <span className="num text-xs text-ink-3">{r.period}</span>}
                  </li>
                ))}
              </ol>
            )}
            {c.experience_highlights.length > 0 && (
              <>
                <h4 className="mb-2 text-xs font-medium text-ink-2">Highlights</h4>
                <ul className="space-y-1.5">
                  {c.experience_highlights.map((h) => (
                    <li key={h} className="flex gap-2.5 text-sm leading-relaxed text-ink-2">
                      <span className="mt-[9px] h-1 w-1 shrink-0 rounded-[1px] bg-ink-3" />
                      {h}
                    </li>
                  ))}
                </ul>
              </>
            )}
          </Section>

          {c.education.length > 0 && (
            <Section title="Education">
              <ul className="space-y-1">
                {c.education.map((e) => (
                  <li key={e} className="text-sm text-ink-2">
                    {e}
                  </li>
                ))}
              </ul>
            </Section>
          )}

          <Section title="Source" aside={[
              c.page_count ? `${c.page_count} ${c.page_count === 1 ? 'page' : 'pages'}` : (c.source_format || '').toUpperCase(),
              `${c.word_count.toLocaleString()} words`,
            ]
              .filter(Boolean)
              .join(', ')}>
            <details className="group">
              <summary className="cursor-pointer list-none text-sm text-ink-2 hover:text-ink">
                <span className="inline-flex items-center gap-1.5">
                  <ChevronDown size={13} className="transition-transform group-open:rotate-180" />
                  Show extracted text from {c.file_name}
                </span>
              </summary>
              <pre className="scroll-thin mt-3 max-h-[360px] overflow-auto whitespace-pre-wrap rounded-sm border border-border bg-canvas/60 p-3 font-mono text-xs leading-relaxed text-ink-2">
                {c.text_preview}
              </pre>
            </details>
          </Section>
          <div className="h-6" />
        </div>
      </div>
    </div>
  )
}
