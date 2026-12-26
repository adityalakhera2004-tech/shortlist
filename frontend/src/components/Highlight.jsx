import { Fragment, useMemo } from 'react'

function escapeRegExp(s) {
  return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

/** Highlights word-initial occurrences of each term (catches simple plurals
 * since terms are lemmatized on the server). */
export default function Highlight({ text, terms }) {
  const parts = useMemo(() => {
    const clean = (terms || []).filter((t) => t && t.length > 2)
    if (!clean.length) return [text]
    const pattern = new RegExp(`\\b(${clean.map(escapeRegExp).join('|')})[\\w-]*`, 'gi')
    const out = []
    let last = 0
    for (const m of text.matchAll(pattern)) {
      if (m.index > last) out.push(text.slice(last, m.index))
      out.push(<mark key={m.index} className="rounded-[2px] bg-signal/20 px-0.5 text-ink">{m[0]}</mark>)
      last = m.index + m[0].length
    }
    if (last < text.length) out.push(text.slice(last))
    return out
  }, [text, terms])
  return <>{parts.map((p, i) => <Fragment key={i}>{p}</Fragment>)}</>
}
