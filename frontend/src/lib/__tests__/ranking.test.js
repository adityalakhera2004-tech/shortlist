import { describe, expect, it } from 'vitest'
import { EMPTY_FILTERS, filterAndSort, matchesFilters, median, nextSort, rankCandidates } from '../ranking.js'

const c = (id, semantic, keyword, matched = []) => ({
  id,
  file_name: `${id}.pdf`,
  headline: `${id} engineer`,
  contact: { name: id },
  scores: { semantic, keyword },
  matched_skills: matched.map((name) => ({ name })),
})

const people = [
  c('ana', 80, 40, ['Python', 'SQL']), // 0.6·80 + 0.4·40 = 64
  c('ben', 40, 90, ['Python', 'Kafka']), // 60
  c('cai', 50, 50, ['SQL']), // 50
  c('dev', 70, 75, ['Kafka']), // 72
]

describe('rankCandidates', () => {
  it('ranks by the re-weighted overall score', () => {
    expect(rankCandidates(people, 60).map((r) => [r.candidate.id, r.overall, r.rank])).toEqual([
      ['dev', 72, 1],
      ['ana', 64, 2],
      ['ben', 60, 3],
      ['cai', 50, 4],
    ])
  })
  it('re-ranks when the weighting changes, without new data', () => {
    expect(rankCandidates(people, 0).map((r) => r.candidate.id)).toEqual(['ben', 'dev', 'cai', 'ana'])
  })
  it('breaks ties on the keyword score', () => {
    const tied = [c('x', 60, 40), c('y', 40, 70)] // both 52 at w=60? x: 52, y: 52
    expect(rankCandidates(tied, 60).map((r) => r.candidate.id)).toEqual(['y', 'x'])
  })
})

describe('filters', () => {
  const ranked = rankCandidates(people, 60)
  const ids = (rows) => rows.map((r) => r.candidate.id)
  const overall = { key: 'overall', dir: 'desc' }

  it('applies the minimum score to the re-weighted overall', () => {
    expect(ids(filterAndSort(ranked, { ...EMPTY_FILTERS, minScore: 60 }, overall))).toEqual(['dev', 'ana', 'ben'])
  })
  it('combines has and missing skill filters', () => {
    const filters = { ...EMPTY_FILTERS, skills: [{ name: 'Python', mode: 'has' }, { name: 'Kafka', mode: 'missing' }] }
    expect(ids(filterAndSort(ranked, filters, overall))).toEqual(['ana'])
  })
  it('searches name, headline and file name case-insensitively', () => {
    expect(ids(filterAndSort(ranked, { ...EMPTY_FILTERS, query: '  CAI ' }, overall))).toEqual(['cai'])
    expect(matchesFilters(ranked[0], { ...EMPTY_FILTERS, query: 'dev.pdf' })).toBe(true)
  })
  it('sorts by a component score in either direction and keeps rank order for ties', () => {
    expect(ids(filterAndSort(ranked, EMPTY_FILTERS, { key: 'keyword', dir: 'desc' }))).toEqual(['ben', 'dev', 'cai', 'ana'])
    expect(ids(filterAndSort(ranked, EMPTY_FILTERS, { key: 'semantic', dir: 'asc' }))).toEqual(['ben', 'cai', 'dev', 'ana'])
    const tied = rankCandidates([c('p', 50, 10), c('q', 50, 90)], 60)
    expect(ids(filterAndSort(tied, EMPTY_FILTERS, { key: 'semantic', dir: 'desc' }))).toEqual(['q', 'p'])
  })
  it('does not mutate the ranked input', () => {
    const before = ids(ranked)
    filterAndSort(ranked, EMPTY_FILTERS, { key: 'keyword', dir: 'asc' })
    expect(ids(ranked)).toEqual(before)
  })
})

describe('nextSort', () => {
  it('toggles direction on the same column and resets to desc on a new one', () => {
    expect(nextSort({ key: 'overall', dir: 'desc' }, 'overall')).toEqual({ key: 'overall', dir: 'asc' })
    expect(nextSort({ key: 'overall', dir: 'asc' }, 'keyword')).toEqual({ key: 'keyword', dir: 'desc' })
  })
})

describe('median', () => {
  it('averages the two middle values for an even count', () => {
    // Senior React overall scores: the old UI showed 5 (lower middle); the median is 11.1
    expect(median([69.5, 26.9, 18.8, 17.6, 4.6, 2.5, 1.3, 1.3])).toBeCloseTo(11.1)
  })
  it('handles odd counts and empty input', () => {
    expect(median([3, 1, 2])).toBe(2)
    expect(median([])).toBeNull()
  })
})
