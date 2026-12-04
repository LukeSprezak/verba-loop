import { useParams } from 'react-router'
import { t } from '../i18n'

export function ThreadView() {
  const { threadId } = useParams()
  return <h1>{t('thread.heading', { threadId: threadId ?? '' })}</h1>
}
