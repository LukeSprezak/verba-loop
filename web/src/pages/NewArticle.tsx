import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate } from 'react-router'
import { startThread } from '../api'
import { errorMessage } from '../format'
import { t } from '../i18n'
import { card, errorText, input, label, pageHeading, primaryButton } from '../ui'

export function NewArticle() {
  const [hint, setHint] = useState('')
  const navigate = useNavigate()
  const start = useMutation({
    mutationFn: () => startThread(hint.trim() || null),
    onSuccess: ({ thread_id }) => navigate(`/threads/${thread_id}`),
  })

  return (
    <form
      className={`${card} p-6 max-w-2xl space-y-4`}
      onSubmit={(event) => {
        event.preventDefault()
        start.mutate()
      }}
    >
      <h2 className={pageHeading}>{t('new_article.heading')}</h2>
      <div>
        <label htmlFor="hint" className={label}>
          {t('new_article.hint_label')}
        </label>
        <textarea id="hint" className={input} value={hint} onChange={(event) => setHint(event.target.value)} rows={3} />
      </div>
      <button type="submit" className={primaryButton} disabled={start.isPending}>
        {t('new_article.submit')}
      </button>
      {start.error && <p className={errorText}>{errorMessage(start.error)}</p>}
    </form>
  )
}
