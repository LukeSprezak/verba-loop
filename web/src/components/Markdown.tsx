import ReactMarkdown from 'react-markdown'

export function Markdown({ content }: { content: string }) {
  return (
    <ReactMarkdown
      components={{
        h1: ({ children }) => <h1 className="text-2xl font-bold mt-2 mb-4">{children}</h1>,
        h2: ({ children }) => <h2 className="text-xl font-semibold mt-6 mb-3 text-blue-600 dark:text-blue-400">{children}</h2>,
        h3: ({ children }) => <h3 className="text-lg font-semibold mt-4 mb-2">{children}</h3>,
        p: ({ children }) => <p className="mb-3 leading-relaxed text-gray-800 dark:text-gray-200">{children}</p>,
        ul: ({ children }) => <ul className="list-disc pl-6 mb-3 space-y-1">{children}</ul>,
        ol: ({ children }) => <ol className="list-decimal pl-6 mb-3 space-y-1">{children}</ol>,
        strong: ({ children }) => <strong className="font-semibold">{children}</strong>,
        blockquote: ({ children }) => (
          <blockquote className="border-l-4 border-gray-300 dark:border-gray-600 pl-4 italic mb-3">{children}</blockquote>
        ),
        pre: ({ children }) => (
          <pre className="mb-3 p-3 rounded-lg bg-gray-100 dark:bg-gray-800 overflow-x-auto text-sm font-mono">{children}</pre>
        ),
        code: ({ children, className }) =>
          // Fenced blocks carry a language class and are already styled by <pre>.
          className ? (
            <code className={className}>{children}</code>
          ) : (
            <code className="px-1 py-0.5 rounded bg-gray-100 dark:bg-gray-800 text-[0.85em] font-mono">{children}</code>
          ),
        a: ({ href, children }) => (
          <a href={href} target="_blank" rel="noopener noreferrer" className="text-blue-600 dark:text-blue-400 underline">
            {children}
          </a>
        ),
      }}
    >
      {content}
    </ReactMarkdown>
  )
}
