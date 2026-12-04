import { ApiError } from './api'
import { t } from './i18n'

export function formatTime(iso: string): string {
  return new Date(iso).toLocaleString('pl-PL', { dateStyle: 'short', timeStyle: 'medium' })
}

export function errorMessage(error: Error): string {
  return error instanceof ApiError ? t('error.http', { status: error.status, message: error.message }) : error.message
}
