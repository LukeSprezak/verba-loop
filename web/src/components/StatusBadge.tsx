import type { ThreadStatus } from '../api'
import { t } from '../i18n'

export function StatusBadge({ status }: { status: ThreadStatus }) {
  return <span className={`status status-${status}`}>{t(`status.${status}`)}</span>
}
