import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate } from 'react-router'
import { startThread } from '../api'
import { errorMessage } from '../format'
import { t } from '../i18n'

export function NewArticle() {
  const [hint, setHint] = useState('')
  const navigate = useNavigate()
  const start = useMutation({
    mutationFn: () => startThread(hint.trim() || null),
    onSuccess: ({ thread_id }) => navigate(`/threads/${thread_id}`),
  })

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault()
        start.mutate()
      }}
    >
      <h1>{t('new_article.heading')}</h1>
      <label className="field">
        {t('new_article.hint_label')}
        <textarea value={hint} onChange={(event) => setHint(event.target.value)} rows={3} />
      </label>
      <button type="submit" disabled={start.isPending}>
        {t('new_article.submit')}
      </button>
      {start.error && <p className="error">{errorMessage(start.error)}</p>}
    </form>
  )
}
