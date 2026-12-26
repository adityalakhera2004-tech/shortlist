import { useEffect, useRef } from 'react'
import SkillChip from './SkillChip'

function Group({ title, hint, items, render, emptyText }) {
  return (
    <div>
      <div className="mb-1.5 flex items-baseline gap-2">
        <h4 className="text-xs font-medium text-ink-2">{title}</h4>
        <span className="num text-2xs text-ink-3">{items.length}</span>
        {hint && <span className="text-2xs text-ink-3">{hint}</span>}
      </div>
      {items.length ? (
        <div className="flex flex-wrap gap-1">{items.map(render)}</div>
      ) : (
        <p className="text-xs text-ink-3">{emptyText}</p>
      )}
    </div>
  )
}

/** Live-detected skills from the job description, grouped by importance.
 * Newly detected tags animate in so the user sees what their edit changed. */
export default function SkillTags({ profile, pending, error }) {
  const seen = useRef(new Set())
  const fresh = new Set()
  for (const s of profile.skills) if (!seen.current.has(s.name)) fresh.add(s.name)
  useEffect(() => {
    seen.current = new Set(profile.skills.map((s) => s.name))
  }, [profile])

  const required = profile.skills.filter((s) => s.kind === 'hard' && s.importance === 'required')
  const preferred = profile.skills.filter((s) => s.kind === 'hard' && s.importance === 'preferred')
  const soft = profile.skills.filter((s) => s.kind === 'soft')

  const chip = (variant) =>
    function renderChip(s, i) {
      return (
        <SkillChip
          key={s.name}
          label={s.name}
          variant={variant}
          tooltip={`${s.category}${s.mentions > 1 ? `, mentioned ${s.mentions}×` : ''}`}
          className={fresh.has(s.name) ? 'animate-tag-in' : undefined}
          style={fresh.has(s.name) ? { animationDelay: `${Math.min(i, 12) * 18}ms` } : undefined}
        />
      )
    }

  return (
    <div className="relative space-y-3.5">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-medium text-ink">Detected requirements</h3>
        <span className="text-2xs text-ink-3" aria-live="polite">
          {error ? <span className="text-gap">{error}</span> : pending ? 'Updating…' : `${profile.skills.length} skills`}
        </span>
      </div>
      {pending && (
        <div className="absolute inset-x-0 top-6 h-px overflow-hidden">
          <div className="h-full w-1/3 bg-gradient-to-r from-transparent via-signal/70 to-transparent animate-scan" />
        </div>
      )}
      <Group title="Must have" items={required} render={chip('required')} emptyText="Skills from requirement lines appear here." />
      <Group
        title="Nice to have"
        hint="half weight"
        items={preferred}
        render={chip('preferred')}
        emptyText="Add a “Nice to have” section to mark optional skills."
      />
      <Group title="Soft skills" hint="lower weight" items={soft} render={chip('neutral')} emptyText="None detected." />
      <Group
        title="Key phrases"
        items={profile.keyphrases}
        render={(p) => (
          <span key={p} className="inline-flex h-[22px] items-center rounded-xs bg-raised/60 px-1.5 text-xs text-ink-2">
            {p}
          </span>
        )}
        emptyText="Recurring two-word phrases from the requirements."
      />
    </div>
  )
}
