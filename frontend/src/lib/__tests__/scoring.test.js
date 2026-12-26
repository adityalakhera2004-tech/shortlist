import { describe, expect, it } from 'vitest'
import { displayName, isAcceptedResume, overallScore, tierFor, toCsv } from '../scoring.js'

const candidate = (semantic, keyword, extra = {}) => ({
  id: extra.id ?? 'c1',
  file_name: extra.file_name ?? 'jane_doe.pdf',
  contact: extra.contact ?? { name: 'Jane Doe', email: 'jane@example.com', phone: null },
  scores: { semantic, keyword, required_matched: 3, required_total: 4 },
  missing_skills: extra.missing_skills ?? [],
  years_experience: extra.years_experience ?? 5,
  headline: extra.headline ?? 'Engineer',
  matched_skills: extra.matched_skills ?? [],
})

describe('overallScore', () => {
  it('reproduces the server formula at the default 60/40 weighting', () => {
    // Maya Chen, Senior React role: 0.6 × 63.7 + 0.4 × 78.1 = 69.46 → 69.5
    expect(overallScore(candidate(63.7, 78.1), 60)).toBe(69.5)
  })
  it('moves between keyword-only and semantic-only at the extremes', () => {
    expect(overallScore(candidate(40, 90), 0)).toBe(90)
    expect(overallScore(candidate(40, 90), 100)).toBe(40)
  })
})

describe('tierFor', () => {
  it('uses the rounded score so the label always matches the number shown', () => {
    expect(tierFor(74.95).label).toBe('Strong') // displayed as 75
    expect(tierFor(74.4).label).toBe('Promising') // displayed as 74
  })
  it.each([
    [100, 'Strong'],
    [60, 'Promising'],
    [59.4, 'Stretch'],
    [45, 'Stretch'],
    [44.4, 'Weak'],
    [0, 'Weak'],
  ])('%s → %s', (score, label) => expect(tierFor(score).label).toBe(label))
})

describe('displayName', () => {
  it('falls back to the file name without its extension', () => {
    expect(displayName(candidate(0, 0, { contact: {}, file_name: 'cv_final.PDF' }))).toBe('cv_final')
    expect(displayName(candidate(0, 0, { contact: {}, file_name: 'cv.docx' }))).toBe('cv')
  })
})

describe('isAcceptedResume', () => {
  it.each([
    [{ name: 'a.pdf', type: '' }, true],
    [{ name: 'a.DOCX', type: '' }, true],
    [{ name: 'noext', type: 'application/pdf' }, true],
    [{ name: 'a.doc', type: 'application/msword' }, false],
    [{ name: 'a.txt', type: 'text/plain' }, false],
  ])('%o → %s', (file, ok) => expect(isAcceptedResume(file)).toBe(ok))
})

describe('toCsv', () => {
  it('escapes commas, quotes and newlines (RFC 4180)', () => {
    const tricky = candidate(50, 50, {
      contact: { name: 'Doe, "JJ"\nJane', email: 'j@x.io', phone: '+1 555' },
      missing_skills: [
        { name: 'Kafka', importance: 'required' },
        { name: 'Rust', importance: 'preferred' },
      ],
    })
    const csv = toCsv([{ rank: 1, overall: 50, candidate: tricky }])
    const [header, row] = csv.split(/\n(?=1,)/)
    expect(header.split(',')).toHaveLength(11)
    expect(row).toContain('"Doe, ""JJ""\nJane"')
    expect(row).toContain(',Kafka,') // only required skills are listed as missing
    expect(row).not.toContain('Rust')
  })
})
