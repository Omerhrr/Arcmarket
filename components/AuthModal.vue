<script setup lang="ts">
const { isAuthed, authModal, login, register, demoLogin } = useAuth()
const toast = useToast()

const mode = ref<'signin' | 'signup'>('signin')
const username = ref('')
const password = ref('')
const email = ref('')
const busy = ref(false)
const error = ref('')

watch(authModal, (open) => {
  if (open) {
    error.value = ''
    busy.value = false
  }
})

async function submit() {
  error.value = ''
  if (!username.value.trim() || !password.value) {
    error.value = 'Username and password are required'
    return
  }
  busy.value = true
  try {
    if (mode.value === 'signin') {
      await login(username.value.trim(), password.value)
      toast.success(`Welcome back, ${username.value.trim()}`)
    } else {
      await register(username.value.trim(), password.value, email.value.trim())
      toast.success('Account created. $1,000 test USDC airdropped to your wallet.')
    }
  } catch (e: any) {
    error.value = e?.data?.detail || e?.data?.message || 'Something went wrong'
  } finally {
    busy.value = false
  }
}

async function tryDemo() {
  busy.value = true
  try {
    await demoLogin()
    toast.success('Demo account funded with $1,000 USDC. Welcome!')
  } catch {
    toast.error('Could not start demo session')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <Teleport to="body">
    <div
      v-if="authModal && !isAuthed"
      class="fixed inset-0 z-[60] flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm"
      role="dialog" aria-modal="true" aria-label="Sign in to arcmarket"
      @click.self="authModal = false"
    >
      <div class="panel w-full max-w-md p-6 animate-fade-up">
        <div class="flex items-center justify-between mb-1">
          <h2 class="text-xl font-extrabold tracking-tight">
            {{ mode === 'signin' ? 'Sign in' : 'Create your account' }}
          </h2>
          <button class="text-mist hover:text-paper text-2xl leading-none" aria-label="Close dialog" @click="authModal = false">×</button>
        </div>
        <p class="text-sm text-mist mb-5">Trade prediction markets with a simulated Arc testnet wallet.</p>

        <div class="grid grid-cols-2 gap-1 p-1 bg-ink-900 border border-ink-600 rounded-xl mb-5">
          <button class="chip justify-center !w-full"
            :class="mode === 'signin' ? 'border-arc/50 bg-arc/10 text-arc' : 'border-transparent text-mist hover:text-paper'"
            @click="mode = 'signin'">Sign in</button>
          <button class="chip justify-center !w-full"
            :class="mode === 'signup' ? 'border-arc/50 bg-arc/10 text-arc' : 'border-transparent text-mist hover:text-paper'"
            @click="mode = 'signup'">Create account</button>
        </div>

        <form class="space-y-4" @submit.prevent="submit">
          <div>
            <label class="label" for="auth-username">Username</label>
            <input id="auth-username" v-model="username" class="input" autocomplete="username"
              placeholder="your_handle" maxlength="20" />
          </div>
          <div>
            <label class="label" for="auth-password">Password</label>
            <input id="auth-password" v-model="password" type="password" class="input" autocomplete="current-password"
              placeholder="At least 6 characters" />
          </div>
          <div v-if="mode === 'signup'">
            <label class="label" for="auth-email">Email <span class="normal-case text-mist-dim">(optional)</span></label>
            <input id="auth-email" v-model="email" type="email" class="input" autocomplete="email"
              placeholder="you@example.com" />
          </div>
          <p v-if="error" class="text-sm text-no bg-no/10 border border-no/30 rounded-lg px-3 py-2" role="alert">{{ error }}</p>
          <button type="submit" class="btn-primary w-full" :disabled="busy">
            <span v-if="busy" class="h-4 w-4 border-2 border-ink-950/40 border-t-ink-950 rounded-full animate-spin" aria-hidden="true"></span>
            {{ mode === 'signin' ? 'Sign in' : 'Create account & claim $1,000' }}
          </button>
        </form>

        <div class="flex items-center gap-3 my-5" aria-hidden="true">
          <span class="h-px flex-1 bg-ink-600"></span>
          <span class="text-xs text-mist-dim uppercase tracking-wider">or</span>
          <span class="h-px flex-1 bg-ink-600"></span>
        </div>

        <button class="btn-ghost w-full" :disabled="busy" @click="tryDemo">
          Continue with a funded demo account
        </button>
        <p class="text-xs text-mist-dim mt-3 text-center">
          New accounts get $1,000 Arc testnet USDC instantly.
        </p>
      </div>
    </div>
  </Teleport>
</template>
