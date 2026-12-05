import type { ThreadDetail, TimelineStep } from '../api'
import { formatClock, formatDuration } from '../format'
import { t, tn } from '../i18n'
import { card } from '../ui'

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
    <ol className={`${card} divide-y divide-gray-200 dark:divide-gray-700 text-sm tabular-nums`}>
      {thread.timeline.map((step) => {
        const running = step.finished_at === null
        return (
          <li
            key={step.started_at}
            className={`grid grid-cols-[1.5rem_9rem_1fr_6rem_7rem] gap-2 px-4 py-2 ${
              running ? 'bg-blue-50 dark:bg-blue-900/20 font-semibold' : ''
            }`}
          >
            <span className={running ? 'text-blue-600 dark:text-blue-400 animate-pulse' : 'text-green-600 dark:text-green-400'}>
              {running ? '●' : '✓'}
            </span>
            <span>{t(`node.${step.node}`)}</span>
            <span className="text-gray-700 dark:text-gray-300">
              {summarize(step, thread) ?? '…'}
              {step.resumed_at !== null && (
                <span className="ml-2 px-2 py-0.5 rounded-full text-xs font-semibold bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300">
                  {t('thread.resumed', { time: formatClock(step.resumed_at) })}
                </span>
              )}
            </span>
            <span className="text-gray-500 dark:text-gray-400">{formatClock(step.started_at)}</span>
            <span className="text-gray-500 dark:text-gray-400">
              {step.finished_at === null
                ? t('thread.running_now')
                : formatDuration(step.resumed_at ?? step.started_at, step.finished_at)}
            </span>
          </li>
        )
      })}
    </ol>
  )
}
