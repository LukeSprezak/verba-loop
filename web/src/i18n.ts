import pl from './locales/pl.json'

const messages: Record<string, string> = pl

export function t(key: string, vars: Record<string, string | number> = {}): string {
  const template = messages[key]
  if (template === undefined) {
    throw new Error(`Missing translation key: ${key}`)
  }
  return template.replace(/\{(\w+)\}/g, (placeholder, name: string) =>
    name in vars ? String(vars[name]) : placeholder,
  )
}
