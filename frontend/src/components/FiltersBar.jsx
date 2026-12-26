import { useMemo, useRef, useState } from 'react'
import clsx from 'clsx'
import { Info, Plus, RotateCcw, Search, X } from 'lucide-react'
import Tooltip from './Tooltip'

function RangeControl({ id, label, value, onChange, display, fill, tooltip, children }) {
  return (
    <div className="min-w-[180px] flex-1">
      <div className="mb-1 flex items-center justify-between gap-2">
        <label htmlFor={id} className="flex items-center gap-1 text-xs text-ink-2">
          {label}
          {tooltip && (
            <Tooltip content={tooltip} wide>
              <Info size={12} className="text-ink-3" tabIndex={0} aria-label="About this control" />
            </Tooltip>
          )}
        </label>
        <span className="num text-xs text-ink">{display}</span>
      </div>
      <input
        id={id}
        type="range"
        min={0}
        max={100}
        step={1}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="range"
        style={{ '--pct': `${value}%`, '--range-fill': fill }}
      />
      {children}
    </div>
  )
}

function SkillFilter({ options, filters, onAdd, onToggle, onRemove }) {
  const [query, setQuery] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const inputRef = useRef(null)

  const used = new Set(filters.map((f) => f.name))
  const matches = useMemo(() => {
    const q = query.trim().toLowerCase()
    return options.filter((o) => !used.has(o.name) && (!q || o.name.toLowerCase().includes(q))).slice(0, 8)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [options, query, filters])

  const pick = (name) => {
    onAdd(name)
    setQuery('')
    setActive(0)
    inputRef.current?.focus()
  }

  return (
    <div className="min-w-[240px] flex-[1.4]">
      <div className="mb-1 flex items-center gap-1 text-xs text-ink-2">
        Skills
        <Tooltip content="Add a skill, then click its chip to switch between “has” and “missing”." wide>
          <Info size={12} className="text-ink-3" tabIndex={0} aria-label="About skill filters" />
        </Tooltip>
      </div>
      <div className="field flex min-h-8 flex-wrap items-center gap-1 px-1.5 py-1 focus-within:border-signal/70 focus-within:ring-2 focus-within:ring-signal/15">
        {filters.map((f) => (
          <span
            key={f.name}
            className={clsx(
              'inline-flex h-[22px] items-center rounded-xs border text-xs',
              f.mode === 'has' ? 'border-match/30 bg-match/10 text-match' : 'border-gap/30 bg-gap/10 text-gap',
            )}
          >
            <button
              type="button"
              onClick={() => onToggle(f.name)}
              className="h-full pl-1.5 pr-1"
              title="Click to switch between has and missing"
            >
              <span className="opacity-70">{f.mode === 'has' ? 'has' : 'missing'}</span> {f.name}
            </button>
            <button type="button" onClick={() => onRemove(f.name)} className="h-full pr-1 opacity-70 hover:opacity-100" aria-label={`Remove ${f.name} filter`}>
              <X size={11} />
            </button>
          </span>
        ))}
        <div className="relative min-w-[90px] flex-1">
          <input
            ref={inputRef}
            value={query}
            onChange={(e) => {
              setQuery(e.target.value)
              setOpen(true)
              setActive(0)
            }}
            onFocus={() => setOpen(true)}
            onBlur={() => setTimeout(() => setOpen(false), 120)}
            onKeyDown={(e) => {
              if (e.key === 'ArrowDown') {
                e.preventDefault()
                setActive((a) => Math.min(a + 1, matches.length - 1))
              } else if (e.key === 'ArrowUp') {
                e.preventDefault()
                setActive((a) => Math.max(a - 1, 0))
              } else if (e.key === 'Enter' && matches[active]) {
                e.preventDefault()
                pick(matches[active].name)
              } else if (e.key === 'Backspace' && !query && filters.length) {
                onRemove(filters[filters.length - 1].name)
              } else if (e.key === 'Escape') {
                setOpen(false)
              }
            }}
            placeholder={filters.length ? '' : 'Filter by skill'}
            className="h-[22px] w-full bg-transparent px-1 text-sm text-ink placeholder:text-ink-3 focus:outline-none"
            role="combobox"
            aria-expanded={open && matches.length > 0}
            aria-controls="skill-filter-options"
            aria-autocomplete="list"
          />
          {open && matches.length > 0 && (
            <ul
              id="skill-filter-options"
              role="listbox"
              className="absolute left-0 top-full z-40 mt-2 w-56 overflow-hidden rounded-sm border border-border bg-raised py-1 shadow-[0_12px_32px_-12px_rgb(0_0_0/0.7)] animate-fade-in"
            >
              {matches.map((m, i) => (
                <li
                  key={m.name}
                  role="option"
                  aria-selected={i === active}
                  onMouseDown={(e) => {
                    e.preventDefault()
                    pick(m.name)
                  }}
                  onMouseEnter={() => setActive(i)}
                  className={clsx(
                    'flex cursor-pointer items-center justify-between px-2.5 py-1.5 text-sm',
                    i === active ? 'bg-canvas/60 text-ink' : 'text-ink-2',
                  )}
                >
                  {m.name}
                  <span className="text-2xs text-ink-3">{m.importance === 'required' ? 'must have' : 'nice to have'}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
        {!filters.length && <Plus size={13} className="mr-1 text-ink-3" aria-hidden />}
      </div>
    </div>
  )
}

export default function FiltersBar({ filters, setFilters, weight, setWeight, skillOptions, defaultWeight }) {
  const dirty = filters.minScore > 0 || filters.skills.length > 0 || filters.query || weight !== defaultWeight

  return (
    <div className="flex flex-wrap items-start gap-x-6 gap-y-4 border-b border-border/70 px-4 py-4 lg:px-6">
      <RangeControl
        id="min-score"
        label="Minimum match"
        value={filters.minScore}
        onChange={(v) => setFilters((f) => ({ ...f, minScore: v }))}
        display={filters.minScore ? `${filters.minScore}%` : 'Off'}
        tooltip="Hide candidates below this overall score. The white line on each meter marks the cut-off."
      />
      <RangeControl
        id="weight"
        label="Score weighting"
        value={weight}
        onChange={setWeight}
        fill="var(--signal)"
        display={
          <span>
            <span className="text-signal">{weight}</span>
            <span className="text-ink-3"> / </span>
            <span className="text-steel">{100 - weight}</span>
          </span>
        }
        tooltip="Overall = semantic × weight + keywords × (100 − weight). Semantic compares meaning sentence by sentence; keywords count exact skill and phrase matches."
      >
        <div className="mt-0.5 flex justify-between text-2xs">
          <span className="text-signal/80">Semantic</span>
          <span className="text-steel/80">Keywords</span>
        </div>
      </RangeControl>
      <SkillFilter
        options={skillOptions}
        filters={filters.skills}
        onAdd={(name) => setFilters((f) => ({ ...f, skills: [...f.skills, { name, mode: 'has' }] }))}
        onToggle={(name) =>
          setFilters((f) => ({
            ...f,
            skills: f.skills.map((s) => (s.name === name ? { ...s, mode: s.mode === 'has' ? 'missing' : 'has' } : s)),
          }))
        }
        onRemove={(name) => setFilters((f) => ({ ...f, skills: f.skills.filter((s) => s.name !== name) }))}
      />
      <div className="min-w-[160px] flex-1">
        <label htmlFor="search" className="mb-1 block text-xs text-ink-2">
          Search
        </label>
        <div className="relative">
          <Search size={13} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-ink-3" />
          <input
            id="search"
            value={filters.query}
            onChange={(e) => setFilters((f) => ({ ...f, query: e.target.value }))}
            placeholder="Name, title or file"
            className="field h-8 pl-8 pr-2"
          />
        </div>
      </div>
      <div className="flex items-end self-stretch">
        <button
          type="button"
          className={clsx('btn-ghost h-8 px-2 text-xs', !dirty && 'invisible')}
          onClick={() => {
            setFilters({ minScore: 0, skills: [], query: '' })
            setWeight(defaultWeight)
          }}
        >
          <RotateCcw size={13} />
          Reset
        </button>
      </div>
    </div>
  )
}
