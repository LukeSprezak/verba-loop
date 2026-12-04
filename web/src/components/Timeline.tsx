import type { ThreadDetail, TimelineStep } from '../api'
import { formatClock, formatDuration } from '../format'
import { t, tn } from '../i18n'

function summarize(step: TimelineStep, thread: ThreadDetail): string | null {
  if (step.node === 'ideate') return tn('summary.topics', thread.proposals.length)
  if (step.node === 'select_topic') {
    if (step.finished_at === null || thread.topic === null) return null
    const number = thread.proposals.findIndex((topic) => topic.title === thread.topic?.title) + 1
    return thread.extra_notes
      ? t('summary.choice_with_notes', { number, notes: thread.extra_notes })
      : t('summary.choice', { number })
  }
  const version = thread.versions.find((v) => v.version === step.version)
  // A version is saved only after its review, so a running round has nothing to show yet.
  if (version === undefined) return null
  switch (step.node) {
    case 'write_draft':
    case 'edit':
      return t('summary.draft', { version: version.version, words: tn('summary.words', version.words) })
    case 'fact_check':
      if (version.fact_hits === null) return t('version.not_measured')
      return version.fact_hits.length === 0
        ? t('summary.no_fact_errors')
        : tn('summary.fact_errors', version.fact_hits.length)
    case 'review': {
      const blocked = version.constraint_hits.length > 0 || version.banned_hits.length > 0
      const review = t('summary.review', {
        score: version.critique.score,
        issues: tn('summary.issues', version.critique.issues.length),
      })
      return blocked ? review + t('summary.blocked') : review
    }
    default:
      throw new Error(`Unknown graph node: ${step.node}`)
  }
}

export function Timeline({ thread }: { thread: ThreadDetail }) {
  return (
    <ol className="timeline">
      {thread.timeline.map((step) => (
        <li key={step.started_at} className={step.finished_at === null ? 'running' : 'done'}>
          <span className="marker">{step.finished_at === null ? '●' : '✓'}</span>
          <span className="agent">{t(`node.${step.node}`)}</span>
          <span className="summary">{summarize(step, thread) ?? '…'}</span>
          <span className="clock">{formatClock(step.started_at)}</span>
          <span className="duration">
            {step.finished_at === null ? t('thread.running_now') : formatDuration(step.started_at, step.finished_at)}
          </span>
        </li>
      ))}
    </ol>
  )
}
