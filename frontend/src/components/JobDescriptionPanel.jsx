import clsx from 'clsx'
import SkillTags from './SkillTags'

export default function JobDescriptionPanel({
  templates,
  templateId,
  onSelectTemplate,
  value,
  onChange,
  minChars,
  profileState,
}) {
  const length = value.trim().length
  const tooShort = length > 0 && length < minChars

  return (
    <section aria-labelledby="jd-heading" className="space-y-4">
      <div>
        <div className="flex items-baseline justify-between">
          <h2 id="jd-heading" className="text-md font-semibold tracking-[-0.01em]">
            Job description
          </h2>
          <span className={clsx('num text-2xs', tooShort ? 'text-soft' : 'text-ink-3')}>
            {length.toLocaleString()} chars
          </span>
        </div>
        <p className="mt-0.5 text-sm text-ink-3">Start from a template or paste your own.</p>
      </div>

      {templates.length > 0 && (
        <div role="radiogroup" aria-label="Job description templates" className="flex flex-wrap gap-1.5">
          {templates.map((t) => {
            const active = t.id === templateId
            return (
              <button
                key={t.id}
                type="button"
                role="radio"
                aria-checked={active}
                onClick={() => onSelectTemplate(t)}
                className={clsx(
                  'h-7 rounded-sm border px-2.5 text-xs transition-colors',
                  active
                    ? 'border-signal/50 bg-signal/10 text-ink'
                    : 'border-border text-ink-2 hover:border-ink-3/70 hover:text-ink',
                )}
              >
                {t.title}
              </button>
            )
          })}
          {templateId === null && length > 0 && (
            <span className="inline-flex h-7 items-center rounded-sm border border-dashed border-border px-2.5 text-xs text-ink-3">
              Custom
            </span>
          )}
        </div>
      )}

      <div>
        <label htmlFor="jd" className="sr-only">
          Job description
        </label>
        <textarea
          id="jd"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          spellCheck={false}
          placeholder={'Paste the full job description, including a requirements list.\n\nTip: a “Nice to have” heading marks the skills below it as optional.'}
          className="field scroll-thin min-h-[240px] resize-y px-3 py-2.5 leading-[1.6]"
          aria-describedby="jd-help"
          aria-invalid={tooShort}
        />
        <p id="jd-help" className={clsx('mt-1.5 text-xs', tooShort ? 'text-soft' : 'text-ink-3')}>
          {tooShort
            ? `Add ${minChars - length} more characters so skills can be detected reliably.`
            : 'Skills on requirement lines count fully; nice-to-haves count half.'}
        </p>
      </div>

      <SkillTags {...profileState} />
    </section>
  )
}
