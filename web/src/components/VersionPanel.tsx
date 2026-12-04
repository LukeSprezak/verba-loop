import { diffWords } from 'diff'
import { useState } from 'react'
import type { DraftVersion, Issue } from '../api'
import { t } from '../i18n'
import { card, mutedText, segment, smallHeading, tab } from '../ui'
import { Markdown } from './Markdown'

type Tab = 'content' | 'diff' | 'critique' | 'checks'

function HitList({ title, hits }: { title: string; hits: string[] | null }) {
  return (
    <section>
      <h4 className={smallHeading}>{title}</h4>
      {hits === null ? (
        <p className={mutedText}>{t('version.not_measured')}</p>
      ) : hits.length === 0 ? (
        <p className={mutedText}>{t('version.none')}</p>
      ) : (
        <ul className="list-disc ml-6 space-y-2 text-sm">
          {hits.map((hit) => (
            <li key={hit}>{hit}</li>
          ))}
        </ul>
      )}
    </section>
  )
}

function IssueList({ issues }: { issues: Issue[] }) {
  return (
    <ul className="space-y-3">
      {issues.map((issue) => (
        <li key={issue.quote + issue.problem} className="rounded-lg border border-gray-200 dark:border-gray-700 p-3 text-sm">
          <blockquote className="border-l-4 border-blue-300 dark:border-blue-700 pl-3 italic text-gray-700 dark:text-gray-300 mb-2">
            {issue.quote}
          </blockquote>
          <p className="mb-1">
            <span className="font-semibold">{t('version.problem')}:</span> {issue.problem}
          </p>
          <p>
            <span className="font-semibold">{t('version.suggestion')}:</span> {issue.suggestion}
          </p>
        </li>
      ))}
    </ul>
  )
}

function Diff({ before, after }: { before: string; after: string }) {
  return (
    <div className="whitespace-pre-wrap leading-relaxed text-sm">
      {diffWords(before, after).map((part, i) =>
        part.added ? (
          <ins key={i} className="bg-green-200 dark:bg-green-900/60 no-underline">
            {part.value}
          </ins>
        ) : part.removed ? (
          <del key={i} className="bg-red-200 dark:bg-red-900/60">
            {part.value}
          </del>
        ) : (
          <span key={i}>{part.value}</span>
        ),
      )}
    </div>
  )
}

export function VersionPanel({ versions }: { versions: DraftVersion[] }) {
  // null follows the newest version, so a running thread shows each new draft as it arrives.
  const [selected, setSelected] = useState<number | null>(null)
  const [activeTab, setTab] = useState<Tab>('content')
  const newest = versions[versions.length - 1]
  const current = versions.find((v) => v.version === selected) ?? newest
  const previous = versions.find((v) => v.version === current.version - 1)
  const shownTab = activeTab === 'diff' && previous === undefined ? 'content' : activeTab
  const tabs: [Tab, string][] = [
    ['content', t('version.content')],
    ['diff', t('version.diff', { previous: current.version - 1, version: current.version })],
    ['critique', t('version.critique')],
    ['checks', t('version.checks')],
  ]

  return (
    <section className={card}>
      <div className="flex flex-wrap items-center gap-4 border-b border-gray-200 dark:border-gray-700 px-4 pt-3">
        <div className="flex bg-gray-200 dark:bg-gray-700 rounded-lg p-1 mb-3">
          {versions.map((v) => (
            <button
              key={v.version}
              className={segment(v.version === current.version)}
              onClick={() => setSelected(v.version === newest.version ? null : v.version)}
            >
              {t('version.tab', { version: v.version })}
            </button>
          ))}
        </div>
        <div className="flex">
          {tabs.map(([id, title]) => (
            <button
              key={id}
              className={`${tab(shownTab === id)} disabled:opacity-40 disabled:cursor-not-allowed`}
              onClick={() => setTab(id)}
              disabled={id === 'diff' && previous === undefined}
            >
              {title}
            </button>
          ))}
        </div>
      </div>
      <div className="p-6 max-w-3xl">
        {shownTab === 'content' && <Markdown content={current.content} />}
        {shownTab === 'diff' && previous !== undefined && <Diff before={previous.content} after={current.content} />}
        {shownTab === 'critique' && (
          <div className="space-y-4">
            <p className="text-lg font-semibold">{t('version.score', { score: current.critique.score })}</p>
            <IssueList issues={current.critique.issues} />
            <h4 className={smallHeading}>{t('version.unverified')}</h4>
            {current.unverified_issues === null ? (
              <p className={mutedText}>{t('version.not_measured')}</p>
            ) : current.unverified_issues.length === 0 ? (
              <p className={mutedText}>{t('version.none')}</p>
            ) : (
              <IssueList issues={current.unverified_issues} />
            )}
          </div>
        )}
        {shownTab === 'checks' && (
          <div className="space-y-6">
            <HitList title={t('version.constraint_hits')} hits={current.constraint_hits} />
            <HitList title={t('version.banned_hits')} hits={current.banned_hits} />
            <HitList title={t('version.fact_hits')} hits={current.fact_hits} />
          </div>
        )}
      </div>
    </section>
  )
}
