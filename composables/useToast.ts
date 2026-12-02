export interface Toast {
  id: number
  kind: 'success' | 'error' | 'info'
  text: string
}

let toastId = 0

export function useToast() {
  const toasts = useState<Toast[]>('toasts', () => [])

  function push(kind: Toast['kind'], text: string) {
    const id = ++toastId
    toasts.value.push({ id, kind, text })
    if (import.meta.client) {
      setTimeout(() => {
        toasts.value = toasts.value.filter((t) => t.id !== id)
      }, 4200)
    }
  }

  return {
    toasts,
    success: (t: string) => push('success', t),
    error: (t: string) => push('error', t),
    info: (t: string) => push('info', t),
    dismiss: (id: number) => (toasts.value = toasts.value.filter((t) => t.id !== id)),
  }
}
