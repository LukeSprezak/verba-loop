import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { chooseTopic, type Topic } from '../api'
import { errorMessage } from '../format'
import { t } from '../i18n'

export function TopicChoice({ threadId, proposals }: { threadId: string; proposals: Topic[] }) {
  const [index, setIndex] = useState<number | null>(null)
  const [notes, setNotes] = useState('')
  const queryClient = useQueryClient()
  const choose = useMutation({
    mutationFn: (chosen: number) => chooseTopic(threadId, chosen, notes.trim() || null),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['thread', threadId] }),
  })
  // Stays disabled after success: the status flips only when the next checkpoint is written.
  const locked = choose.isPending || choose.isSuccess

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault()
        if (index !== null) choose.mutate(index)
      }}
    >
      <h2>{t('topic.heading')}</h2>
      <div className="topic-cards">
        {proposals.map((topic, i) => (
          <label key={topic.title} className={`topic-card${i === index ? ' selected' : ''}`}>
            <input type="radio" name="topic" checked={i === index} onChange={() => setIndex(i)} disabled={locked} />
            <h3>{topic.title}</h3>
            <p>{topic.angle}</p>
            <ol>
              {topic.outline.map((heading) => (
                <li key={heading}>{heading}</li>
              ))}
            </ol>
          </label>
        ))}
      </div>
      <label className="field">
        {t('topic.extra_notes_label')}
        <textarea value={notes} onChange={(event) => setNotes(event.target.value)} rows={3} disabled={locked} />
      </label>
      <button type="submit" disabled={index === null || locked}>
        {t('topic.submit')}
      </button>
      {choose.error && <p className="error">{errorMessage(choose.error)}</p>}
    </form>
  )
}
