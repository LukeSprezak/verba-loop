import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { fetchThreads, type Origin } from '../api'
import { StatusBadge } from '../components/StatusBadge'
import { errorMessage, formatTime } from '../format'
import { t } from '../i18n'
import { card, errorText, mutedText, pageHeading } from '../ui'

const CELL = 'px-4 py-2.5 text-left'

export function ThreadList() {
  const [showEvals, setShowEvals] = useState(false)
  const origins: Origin[] = showEvals ? ['panel', 'cli', 'eval'] : ['panel', 'cli']
  const { data: threads, error } = useQuery({
    queryKey: ['threads', origins],
    queryFn: () => fetchThreads(origins),
    refetchInterval: 2000,
  })

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className={pageHeading}>{t('threads.heading')}</h2>
        <label className="flex items-center gap-2 text-sm text-gray-700 dark:text-gray-300">
          <input
            type="checkbox"
            className="h-4 w-4 accent-blue-600"
            checked={showEvals}
            onChange={(event) => setShowEvals(event.target.checked)}
          />
          {t('threads.show_evals')}
        </label>
      </div>
      {error && <p className={errorText}>{errorMessage(error)}</p>}
      {threads === undefined ? (
        <p className={mutedText}>{t('loading')}</p>
      ) : threads.length === 0 ? (
        <p className={mutedText}>{t('threads.empty')}</p>
      ) : (
        <div className={`${card} overflow-hidden`}>
          <table className="w-full text-sm">
            <thead className="bg-gray-50 dark:bg-gray-900/40 text-xs uppercase tracking-wider text-gray-600 dark:text-gray-400">
              <tr>
                <th className={CELL}>{t('threads.column.title')}</th>
                <th className={CELL}>{t('threads.column.origin')}</th>
                <th className={CELL}>{t('threads.column.status')}</th>
                <th className={CELL}>{t('threads.column.revision')}</th>
                <th className={CELL}>{t('threads.column.score')}</th>
                <th className={CELL}>{t('threads.column.created')}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200 dark:divide-gray-700">
              {threads.map((thread) => (
                <tr key={thread.thread_id} className="hover:bg-gray-50 dark:hover:bg-gray-700/40">
                  <td className={CELL}>
                    <Link
                      to={`/threads/${thread.thread_id}`}
                      className="font-medium text-blue-600 dark:text-blue-400 hover:underline"
                    >
                      {thread.title ?? thread.hint ?? t('threads.untitled')}
                    </Link>
                  </td>
                  <td className={CELL}>{t(`origin.${thread.origin}`)}</td>
                  <td className={CELL}>
                    <StatusBadge status={thread.status} />
                  </td>
                  <td className={CELL}>{thread.revision}</td>
                  <td className={CELL}>{thread.last_score ?? '–'}</td>
                  <td className={`${CELL} tabular-nums text-gray-500 dark:text-gray-400`}>
                    {formatTime(thread.created_at)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
