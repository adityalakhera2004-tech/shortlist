import clsx from 'clsx'
import { ArrowDown, ArrowUp, ChevronRight } from 'lucide-react'
import ScoreMeter from './ScoreMeter'
import SkillChip from './SkillChip'
import StatusIndicator from './StatusIndicator'
import { STATUS_TEXT } from '../lib/status'
import Tooltip from './Tooltip'
import { displayName, tierFor } from '../lib/scoring'

const GRID =
  'grid grid-cols-[34px_minmax(0,1fr)_92px] md:grid-cols-[38px_minmax(160px,1.1fr)_minmax(170px,1fr)_64px_64px_minmax(0,1.3fr)_20px] items-center gap-x-4'

function SortHeader({ label, sortKey, sort, onSort, className, tooltip }) {
  const active = sort.key === sortKey
  const Icon = sort.dir === 'desc' ? ArrowDown : ArrowUp
  const button = (
    <button
      type="button"
      onClick={() => onSort(sortKey)}
      className={clsx('inline-flex items-center gap-1 rounded-xs hover:text-ink', active ? 'text-ink' : 'text-ink-3')}
    >
      {label}
      {active && <span className="sr-only">, sorted {sort.dir === 'desc' ? 'high to low' : 'low to high'}</span>}
      <Icon size={11} className={active ? 'opacity-100' : 'opacity-0'} />
    </button>
  )
  return <div className={className}>{tooltip ? <Tooltip content={tooltip} wide>{button}</Tooltip> : button}</div>
}

function MiniStat({ value, tone }) {
  return (
    <div className="flex flex-col gap-1">
      <span className={clsx('num text-sm', tone)}>{Math.round(value)}</span>
      <span className="h-[3px] w-full overflow-hidden rounded-full bg-raised">
        <span
          className={clsx('block h-full rounded-full', tone === 'text-signal' ? 'bg-signal' : 'bg-steel/80')}
          style={{ width: `${value}%` }}
        />
      </span>
    </div>
  )
}

function SkillsPreview({ candidate }) {
  const matched = candidate.matched_skills.filter((s) => s.kind === 'hard')
  const missingReq = candidate.missing_skills.filter((s) => s.kind === 'hard' && s.importance === 'required')
  const shownMatched = matched.slice(0, 3)
  const shownMissing = missingReq.slice(0, 2)
  const hidden = matched.length - shownMatched.length + (missingReq.length - shownMissing.length)
  return (
    <div className="flex min-w-0 flex-wrap items-center gap-1 overflow-hidden" style={{ maxHeight: 48 }}>
      {shownMatched.map((s) => (
        <SkillChip key={s.name} label={s.name} variant="matched" implied={!!s.implied_by} />
      ))}
      {shownMissing.map((s) => (
        <SkillChip key={s.name} label={s.name} variant="missing" />
      ))}
      {hidden > 0 && <span className="num text-xs text-ink-3">+{hidden}</span>}
    </div>
  )
}

function CandidateRow({ row, weight, threshold, onOpen, index }) {
  const { candidate, overall, rank } = row
  const tier = tierFor(overall)
  return (
    <li style={{ animationDelay: `${Math.min(index, 10) * 30}ms` }} className="animate-row-in">
      <button
        type="button"
        onClick={() => onOpen(candidate.id)}
        className={clsx(
          GRID,
          'group w-full px-4 py-3 text-left transition-colors hover:bg-surface focus-visible:bg-surface focus-visible:outline-offset-[-2px] lg:px-6',
        )}
        aria-label={`${displayName(candidate)}, rank ${rank}, ${Math.round(overall)} percent match. Open details.`}
      >
        <span className={clsx('num text-sm', rank <= 3 ? 'text-ink' : 'text-ink-3')}>{rank}</span>

        <span className="min-w-0">
          <span className="block truncate text-base font-medium text-ink">{displayName(candidate)}</span>
          <span className="flex min-w-0 gap-2 text-xs text-ink-3">
            <span className="truncate">{candidate.headline || candidate.file_name}</span>
            {candidate.years_experience != null && (
              <span className="num shrink-0">{candidate.years_experience} yrs</span>
            )}
          </span>
        </span>

        <span className="flex min-w-0 items-center gap-3">
          <span className="hidden flex-1 md:block">
            <ScoreMeter semantic={candidate.scores.semantic} keyword={candidate.scores.keyword} weight={weight} threshold={threshold} />
          </span>
          <span className="flex w-[64px] shrink-0 flex-col items-end md:w-[58px]">
            <span className="num text-lg font-semibold leading-none tracking-[-0.02em]">{Math.round(overall)}</span>
            <span className={clsx('mt-1 text-2xs', tier.tone)}>{tier.label}</span>
          </span>
        </span>

        <span className="hidden md:block">
          <MiniStat value={candidate.scores.keyword} tone="text-steel" />
        </span>
        <span className="hidden md:block">
          <MiniStat value={candidate.scores.semantic} tone="text-signal" />
        </span>
        <span className="hidden md:block">
          <SkillsPreview candidate={candidate} />
        </span>
        <ChevronRight size={15} className="hidden text-ink-3 transition-transform group-hover:translate-x-0.5 group-hover:text-ink md:block" />
      </button>
    </li>
  )
}

function PendingRow({ item }) {
  return (
    <li className={clsx(GRID, 'px-4 py-3 lg:px-6')}>
      <StatusIndicator status={item.status} />
      <span className="min-w-0">
        <span className="block truncate text-sm text-ink-2">{item.name}</span>
        <span className="text-xs text-ink-3">{STATUS_TEXT[item.status]}</span>
      </span>
      <span className="hidden md:block">
        <span className="meter-track relative block h-2 overflow-hidden rounded-xs">
          <span className="absolute inset-y-0 w-1/4 bg-gradient-to-r from-transparent via-ink-3/60 to-transparent animate-scan" />
        </span>
      </span>
    </li>
  )
}

function ErrorRow({ item }) {
  return (
    <li className={clsx(GRID, 'px-4 py-3 lg:px-6')}>
      <StatusIndicator status="error" />
      <span className="col-span-2 min-w-0 md:col-span-5">
        <span className="block truncate text-sm text-ink-2">{item.name}</span>
        <span className="text-xs text-gap/90">{item.error}</span>
      </span>
    </li>
  )
}

export default function CandidateList({ rows, pending, failed, weight, threshold, sort, onSort, onOpen }) {
  return (
    <div role="region" aria-label="Ranked candidates">
      <div
        className={clsx(
          GRID,
          'sticky top-14 z-10 border-b border-border/70 bg-canvas/85 px-4 py-2 text-xs backdrop-blur-md lg:px-6',
        )}
      >
        <span className="text-ink-3">Rank</span>
        <span className="text-ink-3">Candidate</span>
        <SortHeader label="Overall match" sortKey="overall" sort={sort} onSort={onSort} className="text-right md:text-left" />
        <SortHeader
          label="Keyword"
          sortKey="keyword"
          sort={sort}
          onSort={onSort}
          className="hidden md:block"
          tooltip="Weighted share of required and nice-to-have skills found, plus key-phrase overlap."
        />
        <SortHeader
          label="Semantic"
          sortKey="semantic"
          sort={sort}
          onSort={onSort}
          className="hidden md:block"
          tooltip="How closely the resume's meaning matches the job description, document-wide and requirement by requirement."
        />
        <span className="hidden text-ink-3 md:block">Skills</span>
        <span />
      </div>
      <ul className="divide-y divide-border/50">
        {rows.map((row, i) => (
          <CandidateRow key={row.candidate.id} row={row} index={i} weight={weight} threshold={threshold} onOpen={onOpen} />
        ))}
        {pending.map((item) => (
          <PendingRow key={item.id} item={item} />
        ))}
        {failed.map((item) => (
          <ErrorRow key={item.id} item={item} />
        ))}
      </ul>
    </div>
  )
}
