/**
 * Pure ranking, filtering and sorting for the candidate list. Kept outside
 * React so the rules the UI applies (and that the docs describe) are tested.
 */
import { displayName, overallScore } from './scoring.js'

/** Rank by re-weighted overall score; ties go to the higher keyword score. */
export function rankCandidates(candidates, semanticWeight) {
  const rows = candidates.map((candidate) => ({ candidate, overall: overallScore(candidate, semanticWeight) }))
  rows.sort((a, b) => b.overall - a.overall || b.candidate.scores.keyword - a.candidate.scores.keyword)
  return rows.map((row, i) => ({ ...row, rank: i + 1 }))
}

export const EMPTY_FILTERS = Object.freeze({ minScore: 0, skills: [], query: '' })

/** True when a candidate passes every active filter. */
export function matchesFilters(row, filters) {
  const { candidate: c, overall } = row
  if (overall < filters.minScore) return false
  const q = filters.query.trim().toLowerCase()
  if (q) {
    const haystack = `${displayName(c)} ${c.headline || ''} ${c.file_name}`.toLowerCase()
    if (!haystack.includes(q)) return false
  }
  for (const f of filters.skills) {
    // An implied match (e.g. SQL via PostgreSQL) counts as having the skill.
    const has = c.matched_skills.some((s) => s.name === f.name)
    if (f.mode === 'has' ? !has : has) return false
  }
  return true
}

const SORT_VALUE = {
  overall: (row) => row.overall,
  keyword: (row) => row.candidate.scores.keyword,
  semantic: (row) => row.candidate.scores.semantic,
}

/** Filter, then sort by the chosen column; equal values keep their rank order. */
export function filterAndSort(ranked, filters, sort) {
  const value = SORT_VALUE[sort.key] ?? SORT_VALUE.overall
  const dir = sort.dir === 'asc' ? 1 : -1
  return ranked.filter((row) => matchesFilters(row, filters)).sort((a, b) => dir * (value(a) - value(b)) || a.rank - b.rank)
}

export function nextSort(current, key) {
  return current.key === key ? { key, dir: current.dir === 'desc' ? 'asc' : 'desc' } : { key, dir: 'desc' }
}

export function median(values) {
  if (!values.length) return null
  const sorted = [...values].sort((a, b) => a - b)
  const mid = Math.floor(sorted.length / 2)
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2
}
