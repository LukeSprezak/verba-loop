import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useParams } from 'react-router'
import { fetchThread, resumeThread, type ThreadStatus } from '../api'
import { StatusBadge } from '../components/StatusBadge'
import { Timeline } from '../components/Timeline'
import { TopicChoice } from '../components/TopicChoice'
import { VersionPanel } from '../components/VersionPanel'
import { errorMessage } from '../format'
import { t } from '../i18n'
import { errorText, mutedText, pageHeading, primaryButton } from '../ui'

const FINISHED: ThreadStatus[] = ['approved', 'revision_limit']

export function ThreadView() {
  // The route only matches with a thread id.
  const { threadId } = useParams() as { threadId: string }
  const queryClient = useQueryClient()
  const { data: thread, error } = useQuery({
    queryKey: ['thread', threadId],
    queryFn: () => fetchThread(threadId),
    refetchInterval: (query) => (query.state.data && FINISHED.includes(query.state.data.status) ? false : 2000),
  })
  const resume = useMutation({
    mutationFn: () => resumeThread(threadId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['thread', threadId] }),
  })

  if (thread === undefined) {
    return error ? <p className={errorText}>{errorMessage(error)}</p> : <p className={mutedText}>{t('loading')}</p>
  }
  return (
    <div className="space-y-6">
      {error && (
        <p className={`${errorText} rounded-lg border border-red-200 dark:border-red-800 bg-red-50 dark:bg-red-900/20 px-4 py-2`}>
          {t('thread.refresh_failed', { message: errorMessage(error) })}
        </p>
      )}
      <header className="flex flex-wrap items-center gap-3">
        <h2 className={pageHeading}>{thread.topic?.title ?? thread.hint ?? t('threads.untitled')}</h2>
        <StatusBadge status={thread.status} />
        <a
          href={thread.langfuse_url}
          target="_blank"
          rel="noreferrer"
          className="text-sm text-blue-600 dark:text-blue-400 hover:underline"
        >
          {t('thread.langfuse')}
        </a>
        {thread.status === 'stalled' && (
          <button className={primaryButton} onClick={() => resume.mutate()} disabled={resume.isPending}>
            {t('thread.resume')}
          </button>
        )}
      </header>
      {resume.error && <p className={errorText}>{errorMessage(resume.error)}</p>}
      {thread.status === 'waiting_for_topic' && <TopicChoice threadId={threadId} proposals={thread.proposals} />}
      {thread.status === 'running' && thread.topic === null && (
        <p className="flex items-center gap-3 text-gray-600 dark:text-gray-400">
          <span className="w-4 h-4 border-2 border-blue-600 border-t-transparent rounded-full animate-spin" />
          {t('thread.ideator_working')}
        </p>
      )}
      {thread.timeline.length > 0 && <Timeline thread={thread} />}
      {thread.versions.length > 0 && <VersionPanel versions={thread.versions} />}
    </div>
  )
}
