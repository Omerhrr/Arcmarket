import type { MyUser } from './useApi'

export function useAuth() {
  const token = useState<string | null>('auth-token', () => null)
  const user = useState<MyUser | null>('auth-user', () => null)
  const authModal = useState<boolean>('auth-modal-open', () => false)
  const { api } = useApi()

  const isAuthed = computed(() => !!user.value)

  function persist(t: string | null) {
    token.value = t
    if (import.meta.client) {
      if (t) localStorage.setItem('arc_token', t)
      else localStorage.removeItem('arc_token')
    }
  }

  async function restore() {
    if (!import.meta.client) return
    const t = localStorage.getItem('arc_token')
    if (!t) return
    token.value = t
    try {
      user.value = await api<MyUser>('/auth/me')
    } catch {
      persist(null)
      user.value = null
    }
  }

  function adoptSession(res: { token: string; user: MyUser }) {
    persist(res.token)
    user.value = res.user
    authModal.value = false
  }

  async function login(username: string, password: string) {
    const res = await api<{ token: string; user: MyUser }>('/auth/login', {
      method: 'POST',
      body: { username, password },
    })
    adoptSession(res)
  }

  async function register(username: string, password: string, email = '') {
    const res = await api<{ token: string; user: MyUser }>('/auth/register', {
      method: 'POST',
      body: { username, password, email },
    })
    adoptSession(res)
  }

  async function demoLogin() {
    const res = await api<{ token: string; user: MyUser }>('/auth/demo-login', { method: 'POST' })
    adoptSession(res)
  }

  async function logout() {
    persist(null)
    user.value = null
  }

  async function refreshMe() {
    if (!token.value) return
    try {
      user.value = await api<MyUser>('/auth/me')
    } catch {}
  }

  return { token, user, isAuthed, authModal, restore, login, register, demoLogin, logout, refreshMe }
}
