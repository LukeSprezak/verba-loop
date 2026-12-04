import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { fetchThreads, type Origin } from '../api'
import { StatusBadge } from '../components/StatusBadge'
import { errorMessage, formatTime } from '../format'
import { t } from '../i18n'

export function ThreadList() {
  const [showEvals, setShowEvals] = useState(false)
  const origins: Origin[] = showEvals ? ['panel', 'cli', 'eval'] : ['panel', 'cli']
  const { data: threads, error } = useQuery({
    queryKey: ['threads', origins],
    queryFn: () => fetchThreads(origins),
    refetchInterval: 2000,
  })

  return (
    <>
      <h1>{t('threads.heading')}</h1>
      <label>
        <input type="checkbox" checked={showEvals} onChange={(event) => setShowEvals(event.target.checked)} />{' '}
        {t('threads.show_evals')}
      </label>
      {error && <p className="error">{errorMessage(error)}</p>}
      {threads === undefined ? (
        <p>{t('loading')}</p>
      ) : threads.length === 0 ? (
        <p>{t('threads.empty')}</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>{t('threads.column.title')}</th>
              <th>{t('threads.column.origin')}</th>
              <th>{t('threads.column.status')}</th>
              <th>{t('threads.column.revision')}</th>
              <th>{t('threads.column.score')}</th>
              <th>{t('threads.column.created')}</th>
            </tr>
          </thead>
          <tbody>
            {threads.map((thread) => (
              <tr key={thread.thread_id}>
                <td>
                  <Link to={`/threads/${thread.thread_id}`}>
                    {thread.title ?? thread.hint ?? t('threads.untitled')}
                  </Link>
                </td>
                <td>{t(`origin.${thread.origin}`)}</td>
                <td>
                  <StatusBadge status={thread.status} />
                </td>
                <td>{thread.revision}</td>
                <td>{thread.last_score ?? '–'}</td>
                <td>{formatTime(thread.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  )
}
