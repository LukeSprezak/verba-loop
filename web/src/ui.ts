// Class sets shared across components, copied from the docs-analysis client so both panels look alike.
export const primaryButton =
  'px-5 py-2.5 bg-blue-600 hover:bg-blue-700 disabled:bg-blue-400 disabled:cursor-not-allowed text-white font-medium rounded-lg transition-colors shadow-sm'
export const secondaryButton =
  'px-3 py-1.5 rounded-lg bg-gray-200 dark:bg-gray-700 hover:bg-gray-300 dark:hover:bg-gray-600 text-sm font-medium transition-colors disabled:opacity-60'
export const input =
  'w-full px-3 py-2 rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-900 text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500'
export const label = 'block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1'
export const card = 'bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl shadow-sm'
export const pageHeading = 'text-xl font-semibold text-gray-800 dark:text-gray-200'
export const sectionHeading = 'text-lg font-semibold mb-2 text-blue-600 dark:text-blue-400'
export const smallHeading = 'text-sm font-bold uppercase tracking-wider text-gray-600 dark:text-gray-400 mb-3'
export const errorText = 'text-sm text-red-600 dark:text-red-400'
export const mutedText = 'text-xs text-gray-500 italic'

export function tab(active: boolean): string {
  return `px-5 py-2.5 cursor-pointer transition-colors duration-200 border-b-2 ${
    active
      ? 'border-blue-500 text-blue-600 dark:text-blue-400 font-bold'
      : 'border-transparent text-gray-600 dark:text-gray-400 hover:text-gray-800 dark:hover:text-gray-200'
  }`
}

export function segment(active: boolean): string {
  return `px-3 py-1 rounded-md text-xs font-bold transition-colors ${
    active ? 'bg-white dark:bg-gray-500 shadow-sm' : 'text-gray-500 dark:text-gray-400'
  }`
}
