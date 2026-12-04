import { ApiError } from './api'
import { t } from './i18n'

export function formatTime(iso: string): string {
  return new Date(iso).toLocaleString('pl-PL', { dateStyle: 'short', timeStyle: 'medium' })
}

export function errorMessage(error: Error): string {
  return error instanceof ApiError ? t('error.http', { status: error.status, message: error.message }) : error.message
}

export function formatClock(iso: string): string {
  return new Date(iso).toLocaleTimeString('pl-PL')
}

export function formatDuration(fromIso: string, toIso: string): string {
  const seconds = Math.round((Date.parse(toIso) - Date.parse(fromIso)) / 1000)
  return seconds < 60 ? `${seconds} s` : `${Math.floor(seconds / 60)} min ${seconds % 60} s`
}
