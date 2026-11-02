import { createContext, useCallback, useContext, useMemo, useRef, useState } from 'react'

const TOAST_MS = 4000

const ToastContext = createContext(null)

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([])
  const nextId = useRef(1)

  const show = useCallback((message, kind) => {
    const id = nextId.current++
    setToasts((current) => [...current, { id, message, kind }])
    setTimeout(() => setToasts((current) => current.filter((toast) => toast.id !== id)), TOAST_MS)
  }, [])

  const value = useMemo(
    () => ({
      success: (message) => show(message, 'success'),
      error: (message) => show(message, 'error'),
    }),
    [show],
  )

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div role="status" className="fixed bottom-4 left-4 z-50 flex max-w-sm flex-col gap-2">
        {toasts.map((toast) => (
          <p
            key={toast.id}
            className={`rounded-md px-4 py-2.5 text-sm text-white shadow-lg ${
              toast.kind === 'error' ? 'bg-do-dark' : 'bg-ink'
            }`}
          >
            {toast.message}
          </p>
        ))}
      </div>
    </ToastContext.Provider>
  )
}

export function useToast() {
  return useContext(ToastContext)
}
