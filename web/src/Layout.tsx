import { Link, Outlet } from 'react-router'
import { t } from './i18n'

export function Layout() {
  return (
    <>
      <nav>
        <Link to="/">{t('nav.threads')}</Link>
        <Link to="/new">{t('nav.new_article')}</Link>
      </nav>
      <main>
        <Outlet />
      </main>
    </>
  )
}
