export type Origin = 'panel' | 'cli' | 'eval'
export type ThreadStatus = 'waiting_for_topic' | 'running' | 'stalled' | 'approved' | 'revision_limit'

export interface Topic {
  title: string
  angle: string
  outline: string[]
}

export interface Issue {
  quote: string
  problem: string
  suggestion: string
}

export interface Critique {
  score: number
  issues: Issue[]
}

export interface DraftVersion {
  version: number
  content: string
  words: number
  critique: Critique
  banned_hits: string[]
  constraint_hits: string[]
  // null: version saved before the check existed
  fact_hits: string[] | null
  unverified_issues: Issue[] | null
  created_at: string
}

export interface TimelineStep {
  node: string
  started_at: string
  finished_at: string | null
  // draft version the step wrote or checked; null before the first draft
  version: number | null
  // set when the run died during the step and the panel restarted it then
  resumed_at: string | null
}

export interface ThreadSummary {
  thread_id: string
  origin: Origin
  created_at: string
  hint: string | null
  title: string | null
  status: ThreadStatus
  revision: number
  last_score: number | null
}

export interface ThreadDetail {
  thread_id: string
  origin: Origin
  hint: string | null
  status: ThreadStatus
  proposals: Topic[]
  topic: Topic | null
  extra_notes: string | null
  timeline: TimelineStep[]
  versions: DraftVersion[]
  langfuse_url: string
}

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init)
  const body: unknown = await response.json()
  if (!response.ok) {
    const detail = (body as { detail: unknown }).detail
    throw new ApiError(response.status, typeof detail === 'string' ? detail : JSON.stringify(detail))
  }
  return body as T
}

function post<T>(path: string, body?: unknown): Promise<T> {
  return request<T>(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
}

export function fetchThreads(origins: Origin[]): Promise<ThreadSummary[]> {
  const query = new URLSearchParams(origins.map((origin) => ['origin', origin]))
  return request(`/api/threads?${query}`)
}

export function fetchThread(threadId: string): Promise<ThreadDetail> {
  return request(`/api/threads/${encodeURIComponent(threadId)}`)
}

export function startThread(hint: string | null): Promise<{ thread_id: string }> {
  return post('/api/threads', { hint })
}

export async function chooseTopic(threadId: string, index: number, extraNotes: string | null): Promise<void> {
  await post(`/api/threads/${encodeURIComponent(threadId)}/choice`, { index, extra_notes: extraNotes })
}

export async function resumeThread(threadId: string): Promise<void> {
  await post(`/api/threads/${encodeURIComponent(threadId)}/resume`)
}
