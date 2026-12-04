import { NavLink, Outlet } from 'react-router'
import { t } from './i18n'
import { tab } from './ui'

export function Layout() {
  return (
    <div className="min-h-screen bg-white dark:bg-gray-900 text-gray-900 dark:text-gray-100 font-sans">
      <header className="bg-slate-800 dark:bg-black p-4 flex justify-between items-center shadow-md">
        <h1 className="text-xl font-bold text-white">{t('app.title')}</h1>
      </header>
      <nav className="flex bg-gray-50 dark:bg-gray-800 border-b border-gray-200 dark:border-gray-700 sticky top-0 z-10">
        <NavLink to="/" end className={({ isActive }) => tab(isActive)}>
          {t('nav.threads')}
        </NavLink>
        <NavLink to="/new" className={({ isActive }) => tab(isActive)}>
          {t('nav.new_article')}
        </NavLink>
      </nav>
      <main className="p-4 max-w-6xl mx-auto">
        <Outlet />
      </main>
    </div>
  )
}
