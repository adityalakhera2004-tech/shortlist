/** User-facing labels for each per-file pipeline stage (see the NDJSON `stage` events). */
export const STATUS_TEXT = {
  queued: 'Ready',
  uploading: 'Uploading',
  parsing: 'Reading file…',
  parsed: 'Waiting to score',
  scoring: 'Calculating similarity…',
  done: 'Complete',
  error: 'Failed',
}
