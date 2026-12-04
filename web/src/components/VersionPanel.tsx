import { diffWords } from 'diff'
import { useState } from 'react'
import Markdown from 'react-markdown'
import type { DraftVersion, Issue } from '../api'
import { t } from '../i18n'

type Tab = 'content' | 'diff' | 'critique' | 'checks'

function HitList({ title, hits }: { title: string; hits: string[] | null }) {
  return (
    <section>
      <h3>{title}</h3>
      {hits === null ? (
        <p className="muted">{t('version.not_measured')}</p>
      ) : hits.length === 0 ? (
        <p className="muted">{t('version.none')}</p>
      ) : (
        <ul>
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
    <ul className="issues">
      {issues.map((issue) => (
        <li key={issue.quote + issue.problem}>
          <blockquote>{issue.quote}</blockquote>
          <p>
            <strong>{t('version.problem')}:</strong> {issue.problem}
          </p>
          <p>
            <strong>{t('version.suggestion')}:</strong> {issue.suggestion}
          </p>
        </li>
      ))}
    </ul>
  )
}

function Diff({ before, after }: { before: string; after: string }) {
  return (
    <div className="diff">
      {diffWords(before, after).map((part, i) =>
        part.added ? <ins key={i}>{part.value}</ins> : part.removed ? <del key={i}>{part.value}</del> : <span key={i}>{part.value}</span>,
      )}
    </div>
  )
}

export function VersionPanel({ versions }: { versions: DraftVersion[] }) {
  // null follows the newest version, so a running thread shows each new draft as it arrives.
  const [selected, setSelected] = useState<number | null>(null)
  const [tab, setTab] = useState<Tab>('content')
  const current = versions.find((v) => v.version === selected) ?? versions[versions.length - 1]
  const previous = versions.find((v) => v.version === current.version - 1)
  const activeTab = tab === 'diff' && previous === undefined ? 'content' : tab

  return (
    <section className="versions">
      <div className="tabs">
        {versions.map((v) => (
          <button
            key={v.version}
            className={v.version === current.version ? 'active' : ''}
            onClick={() => setSelected(v.version === versions[versions.length - 1].version ? null : v.version)}
          >
            {t('version.tab', { version: v.version })}
          </button>
        ))}
      </div>
      <div className="tabs">
        <button className={activeTab === 'content' ? 'active' : ''} onClick={() => setTab('content')}>
          {t('version.content')}
        </button>
        <button
          className={activeTab === 'diff' ? 'active' : ''}
          onClick={() => setTab('diff')}
          disabled={previous === undefined}
        >
          {t('version.diff', { previous: current.version - 1, version: current.version })}
        </button>
        <button className={activeTab === 'critique' ? 'active' : ''} onClick={() => setTab('critique')}>
          {t('version.critique')}
        </button>
        <button className={activeTab === 'checks' ? 'active' : ''} onClick={() => setTab('checks')}>
          {t('version.checks')}
        </button>
      </div>
      {activeTab === 'content' && (
        <article className="draft">
          <Markdown>{current.content}</Markdown>
        </article>
      )}
      {activeTab === 'diff' && previous !== undefined && <Diff before={previous.content} after={current.content} />}
      {activeTab === 'critique' && (
        <>
          <h3>{t('version.score', { score: current.critique.score })}</h3>
          <IssueList issues={current.critique.issues} />
          <h3>{t('version.unverified')}</h3>
          {current.unverified_issues === null ? (
            <p className="muted">{t('version.not_measured')}</p>
          ) : current.unverified_issues.length === 0 ? (
            <p className="muted">{t('version.none')}</p>
          ) : (
            <IssueList issues={current.unverified_issues} />
          )}
        </>
      )}
      {activeTab === 'checks' && (
        <>
          <HitList title={t('version.constraint_hits')} hits={current.constraint_hits} />
          <HitList title={t('version.banned_hits')} hits={current.banned_hits} />
          <HitList title={t('version.fact_hits')} hits={current.fact_hits} />
        </>
      )}
    </section>
  )
}
