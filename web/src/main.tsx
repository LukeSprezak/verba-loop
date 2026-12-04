import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter, RouterProvider } from 'react-router'
import { t } from './i18n'
import './index.css'
import { Layout } from './Layout'
import { NewArticle } from './pages/NewArticle'
import { ThreadList } from './pages/ThreadList'
import { ThreadView } from './pages/ThreadView'

const router = createBrowserRouter([
  {
    element: <Layout />,
    children: [
      { path: '/', element: <ThreadList /> },
      { path: '/new', element: <NewArticle /> },
      { path: '/threads/:threadId', element: <ThreadView /> },
    ],
  },
])

document.title = t('app.title')

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
)
