import { useQuery } from '@tanstack/react-query'
import { useParams } from 'react-router'
import { fetchThread, type ThreadStatus } from '../api'
import { StatusBadge } from '../components/StatusBadge'
import { TopicChoice } from '../components/TopicChoice'
import { errorMessage } from '../format'
import { t } from '../i18n'

const FINISHED: ThreadStatus[] = ['approved', 'revision_limit']

export function ThreadView() {
  // The route only matches with a thread id.
  const { threadId } = useParams() as { threadId: string }
  const { data: thread, error } = useQuery({
    queryKey: ['thread', threadId],
    queryFn: () => fetchThread(threadId),
    refetchInterval: (query) => (query.state.data && FINISHED.includes(query.state.data.status) ? false : 2000),
  })

  if (error) return <p className="error">{errorMessage(error)}</p>
  if (thread === undefined) return <p>{t('loading')}</p>
  return (
    <>
      <h1>
        {thread.topic?.title ?? thread.hint ?? t('threads.untitled')} <StatusBadge status={thread.status} />
      </h1>
      {thread.status === 'waiting_for_topic' && <TopicChoice threadId={threadId} proposals={thread.proposals} />}
      {thread.status === 'running' && thread.topic === null && <p>{t('thread.ideator_working')}</p>}
    </>
  )
}
