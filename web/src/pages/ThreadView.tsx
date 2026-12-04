import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useParams } from 'react-router'
import { fetchThread, resumeThread, type ThreadStatus } from '../api'
import { StatusBadge } from '../components/StatusBadge'
import { Timeline } from '../components/Timeline'
import { TopicChoice } from '../components/TopicChoice'
import { VersionPanel } from '../components/VersionPanel'
import { errorMessage } from '../format'
import { t } from '../i18n'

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

  if (error) return <p className="error">{errorMessage(error)}</p>
  if (thread === undefined) return <p>{t('loading')}</p>
  return (
    <>
      <header className="thread-header">
        <h1>{thread.topic?.title ?? thread.hint ?? t('threads.untitled')}</h1>
        <StatusBadge status={thread.status} />
        <a href={thread.langfuse_url} target="_blank" rel="noreferrer">
          {t('thread.langfuse')}
        </a>
        {thread.status === 'stalled' && (
          <button onClick={() => resume.mutate()} disabled={resume.isPending}>
            {t('thread.resume')}
          </button>
        )}
      </header>
      {resume.error && <p className="error">{errorMessage(resume.error)}</p>}
      {thread.status === 'waiting_for_topic' && <TopicChoice threadId={threadId} proposals={thread.proposals} />}
      {thread.status === 'running' && thread.topic === null && <p>{t('thread.ideator_working')}</p>}
      {thread.timeline.length > 0 && <Timeline thread={thread} />}
      {thread.versions.length > 0 && <VersionPanel versions={thread.versions} />}
    </>
  )
}
