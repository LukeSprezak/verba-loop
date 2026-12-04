import type { ThreadStatus } from '../api'
import { t } from '../i18n'

const COLORS: Record<ThreadStatus, string> = {
  waiting_for_topic: 'bg-gray-200 text-gray-700 dark:bg-gray-700 dark:text-gray-200',
  running: 'bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300',
  stalled: 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300',
  approved: 'bg-green-100 text-green-700 dark:bg-green-900/40 dark:text-green-300',
  revision_limit: 'bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300',
}

export function StatusBadge({ status }: { status: ThreadStatus }) {
  return (
    <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold whitespace-nowrap ${COLORS[status]}`}>
      {t(`status.${status}`)}
    </span>
  )
}
