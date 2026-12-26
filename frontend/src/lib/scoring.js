/** Client-side scoring helpers. The server returns both components so the
 * semantic/keyword weighting can be changed live without re-uploading. */

export function overallScore(candidate, semanticWeight) {
  const w = semanticWeight / 100
  const { semantic, keyword } = candidate.scores
  return Math.round((w * semantic + (1 - w) * keyword) * 10) / 10
}

export const TIERS = [
  { min: 75, label: 'Strong', tone: 'text-match', bar: 'bg-match' },
  { min: 60, label: 'Promising', tone: 'text-signal', bar: 'bg-signal' },
  { min: 45, label: 'Stretch', tone: 'text-soft', bar: 'bg-soft' },
  { min: 0, label: 'Weak', tone: 'text-ink-3', bar: 'bg-ink-3' },
]

export function tierFor(score) {
  // Tier from the rounded value so the label always agrees with the number shown
  const shown = Math.round(score)
  return TIERS.find((t) => shown >= t.min) ?? TIERS[TIERS.length - 1]
}

export function formatBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

export function displayName(candidate) {
  return candidate.contact?.name || candidate.file_name.replace(/\.(pdf|docx)$/i, '')
}

const DOCX_MIME = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'

/** Client-side pre-check; the server re-validates every file by content. */
export function isAcceptedResume(file) {
  return file.type === 'application/pdf' || file.type === DOCX_MIME || /\.(pdf|docx)$/i.test(file.name)
}

function csvCell(value) {
  const s = value == null ? '' : String(value)
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s
}

export function toCsv(rows) {
  const header = [
    'Rank', 'Name', 'Email', 'Phone', 'Overall', 'Keyword', 'Semantic', 'Required skills',
    'Missing required', 'Years experience', 'File',
  ]
  const lines = rows.map((r) => [
    r.rank,
    displayName(r.candidate),
    r.candidate.contact.email,
    r.candidate.contact.phone,
    r.overall.toFixed(1),
    r.candidate.scores.keyword.toFixed(1),
    r.candidate.scores.semantic.toFixed(1),
    `${r.candidate.scores.required_matched}/${r.candidate.scores.required_total}`,
    r.candidate.missing_skills.filter((s) => s.importance === 'required').map((s) => s.name).join('; '),
    r.candidate.years_experience ?? '',
    r.candidate.file_name,
  ])
  return [header, ...lines].map((line) => line.map(csvCell).join(',')).join('\n')
}

export function downloadText(filename, text, type = 'text/csv') {
  const url = URL.createObjectURL(new Blob([text], { type }))
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

let counter = 0
export function uid() {
  counter += 1
  return `f${Date.now().toString(36)}${counter.toString(36)}`
}
