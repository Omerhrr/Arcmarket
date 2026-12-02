<script setup lang="ts">
const { user, isAuthed, authModal, logout, demoLogin } = useAuth()
const { money, compact } = useFormat()
const toast = useToast()
const route = useRoute()
const search = ref('')
const menuOpen = ref(false)

const nav = [
  { to: '/', label: 'Markets' },
  { to: '/activity', label: 'Activity' },
  { to: '/leaderboard', label: 'Leaderboard' },
  { to: '/rewards', label: 'Rewards' },
  { to: '/portfolio', label: 'Portfolio' },
]

async function tryDemo() {
  try {
    await demoLogin()
    toast.success('Demo account funded with $1,000 USDC. Welcome!')
  } catch {
    toast.error('Could not start demo session')
  }
}

function doSearch() {
  if (!search.value.trim()) return
  navigateTo({ path: '/', query: { search: search.value.trim() } })
  menuOpen.value = false
}
</script>

<template>
  <header class="sticky top-0 z-40 border-b border-ink-600 bg-ink-950/85 backdrop-blur-md">
    <div class="mx-auto flex h-16 max-w-7xl items-center gap-3 px-4 sm:px-6">
      <NuxtLink to="/" class="flex items-center gap-2.5 shrink-0" aria-label="arcmarket home">
        <span class="relative flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-arc to-arc-violet shadow-glow">
          <span class="h-3.5 w-3.5 rounded-full border-[2.5px] border-ink-950"></span>
        </span>
        <span class="text-lg font-extrabold tracking-tight">
          arc<span class="text-arc">market</span>
        </span>
      </NuxtLink>

      <nav class="hidden lg:flex items-center gap-1 ml-4" aria-label="Main navigation">
        <NuxtLink
          v-for="item in nav"
          :key="item.to"
          :to="item.to"
          class="rounded-lg px-3 py-2 text-sm font-medium transition"
          :class="route.path === item.to ? 'bg-ink-700 text-paper' : 'text-mist hover:text-paper hover:bg-ink-800'"
        >
          {{ item.label }}
        </NuxtLink>
      </nav>

      <form class="hidden md:block ml-auto relative w-56 xl:w-72" role="search" @submit.prevent="doSearch">
        <svg class="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-mist-dim" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" aria-hidden="true">
          <circle cx="11" cy="11" r="7" stroke-linecap="round" />
          <path stroke-linecap="round" d="m20 20-3.5-3.5" />
        </svg>
        <input v-model="search" type="search" placeholder="Search markets..." aria-label="Search markets"
          class="input !min-h-0 !py-2 !pl-9 !rounded-lg text-sm" />
      </form>

      <div class="ml-auto md:ml-2 flex items-center gap-2">
        <template v-if="isAuthed && user">
          <div class="hidden sm:flex items-center gap-2 rounded-xl border border-ink-600 bg-ink-850 px-3 py-2">
            <span class="h-2 w-2 rounded-full bg-yes animate-pulse-dot" aria-hidden="true"></span>
            <span class="text-sm font-bold tabular" :title="user.wallet_address">{{ money(user.usdc_balance) }}</span>
            <span class="text-[10px] font-bold text-mist-dim uppercase">USDC</span>
          </div>
          <div class="relative">
            <button class="btn-ghost !min-h-0 !py-2 !px-3" aria-haspopup="menu" :aria-expanded="menuOpen" @click="menuOpen = !menuOpen">
              <span class="flex h-6 w-6 items-center justify-center rounded-full bg-gradient-to-br from-arc to-arc-violet text-xs font-extrabold text-ink-950">
                {{ user.username.slice(0, 1).toUpperCase() }}
              </span>
              <span class="hidden xl:inline text-sm max-w-[110px] truncate">{{ user.username }}</span>
            </button>
            <div v-if="menuOpen" class="absolute right-0 mt-2 w-56 panel overflow-hidden p-1.5" role="menu" @click="menuOpen = false">
              <NuxtLink to="/portfolio" class="block rounded-lg px-3 py-2.5 text-sm hover:bg-ink-700" role="menuitem">Portfolio</NuxtLink>
              <NuxtLink to="/create" class="block rounded-lg px-3 py-2.5 text-sm hover:bg-ink-700" role="menuitem">Create a market</NuxtLink>
              <NuxtLink to="/rewards" class="block rounded-lg px-3 py-2.5 text-sm hover:bg-ink-700" role="menuitem">My rewards</NuxtLink>
              <button class="block w-full text-left rounded-lg px-3 py-2.5 text-sm text-no hover:bg-ink-700" role="menuitem" @click="logout()">Sign out</button>
            </div>
          </div>
        </template>
        <template v-else>
          <button class="btn-ghost !min-h-0 !py-2 hidden sm:inline-flex" @click="authModal = true">Sign in</button>
          <button class="btn-primary !min-h-0 !py-2 text-sm" @click="tryDemo">Try demo</button>
        </template>
      </div>
    </div>

    <!-- mobile nav -->
    <nav class="lg:hidden flex gap-1 overflow-x-auto px-3 pb-2 pt-0.5" aria-label="Mobile navigation">
      <NuxtLink v-for="item in nav" :key="item.to" :to="item.to"
        class="chip shrink-0"
        :class="route.path === item.to ? 'border-arc/50 bg-arc/10 text-arc' : 'border-ink-600 text-mist hover:text-paper'">
        {{ item.label }}
      </NuxtLink>
    </nav>
  </header>
</template>
