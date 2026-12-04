import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { chooseTopic, type Topic } from '../api'
import { errorMessage } from '../format'
import { t } from '../i18n'
import { card, errorText, input, label, primaryButton, sectionHeading } from '../ui'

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
      className="space-y-4"
      onSubmit={(event) => {
        event.preventDefault()
        if (index !== null) choose.mutate(index)
      }}
    >
      <h3 className={sectionHeading}>{t('topic.heading')}</h3>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {proposals.map((topic, i) => (
          <label
            key={topic.title}
            className={`${card} p-4 cursor-pointer transition-shadow hover:shadow-md ${
              i === index ? 'ring-2 ring-blue-500' : ''
            }`}
          >
            <input
              type="radio"
              name="topic"
              className="sr-only"
              checked={i === index}
              onChange={() => setIndex(i)}
              disabled={locked}
            />
            <h4 className="font-semibold mb-2">{topic.title}</h4>
            <p className="text-sm text-gray-700 dark:text-gray-300 mb-3">{topic.angle}</p>
            <ol className="list-decimal ml-5 space-y-1 text-sm text-gray-600 dark:text-gray-400">
              {topic.outline.map((heading) => (
                <li key={heading}>{heading}</li>
              ))}
            </ol>
          </label>
        ))}
      </div>
      <div className="max-w-2xl">
        <label htmlFor="extra-notes" className={label}>
          {t('topic.extra_notes_label')}
        </label>
        <textarea
          id="extra-notes"
          className={input}
          value={notes}
          onChange={(event) => setNotes(event.target.value)}
          rows={3}
          disabled={locked}
        />
      </div>
      <button type="submit" className={primaryButton} disabled={index === null || locked}>
        {t('topic.submit')}
      </button>
      {choose.error && <p className={errorText}>{errorMessage(choose.error)}</p>}
    </form>
  )
}
