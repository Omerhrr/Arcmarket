<script setup lang="ts">
import type { MarketCard as Card, Trade } from '~/composables/useApi'

const { api } = useApi()
const { compact, signed, cents } = useFormat()
const route = useRoute()

const stats = ref({
  total_volume: 0, volume_24h: 0, active_markets: 0, traders: 0, total_liquidity: 0,
})
const featured = ref<Card | null>(null)
const featuredHistory = ref<[number, number][]>([])
const markets = ref<Card[]>([])
const movers = ref<Card[]>([])
const recentTrades = ref<Trade[]>([])
const loading = ref(true)

const category = ref<string | null>(null)
const sort = ref('trending')
const search = ref((route.query.search as string) || '')
const showResolved = ref(false)

const categories = ['Politics', 'Crypto', 'Sports', 'AI & Tech', 'Culture', 'Economics']

watch(() => route.query.search, (v) => {
  search.value = (v as string) || ''
})

async function loadCore() {
  try {
    const [s, f, t] = await Promise.all([
      api<typeof stats.value>('/stats'),
      api<{ markets: Card[] }>('/markets?featured=true&limit=1'),
      api<{ trades: Trade[] }>('/activity?limit=8'),
    ])
    stats.value = s
    recentTrades.value = t.trades
    if (f.markets.length) {
      featured.value = f.markets[0]
      const h = await api<{ points: [number, number][] }>(`/markets/${f.markets[0].slug}/history?hours=168`)
      featuredHistory.value = h.points
    }
    loading.value = false
  } catch {}
}

async function loadMovers() {
  try {
    const res = await api<{ markets: Card[] }>('/markets?sort=trending&limit=60')
    movers.value = [...res.markets].filter((m) => m.status === 'active' && m.change_24h !== 0)
      .sort((a, b) => Math.abs(b.change_24h) - Math.abs(a.change_24h)).slice(0, 6)
  } catch {}
}

async function loadGrid() {
  try {
    const params = new URLSearchParams()
    if (category.value) params.set('category', category.value)
    if (search.value.trim()) params.set('search', search.value.trim())
    params.set('status', showResolved.value ? 'all' : 'active')
    params.set('sort', sort.value)
    params.set('limit', '36')
    const res = await api<{ markets: Card[] }>(`/markets?${params.toString()}`)
    markets.value = res.markets
  } catch {}
}

watch([category, sort, search, showResolved], loadGrid, { deep: true })

onMounted(() => {
  loadCore()
  loadMovers()
  loadGrid()
  setInterval(() => {
    loadMovers()
  }, 15000)
})

useHead({ title: 'arcmarket — Trade on what happens next' })
</script>

<template>
  <div class="mx-auto max-w-7xl px-4 sm:px-6 py-6">
    <!-- hero stats -->
    <section class="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-8" aria-label="Platform statistics">
      <div class="panel p-4">
        <p class="text-xs text-mist-dim uppercase tracking-wider font-semibold mb-1">24h Volume</p>
        <p class="text-2xl font-extrabold tabular">{{ compact(stats.volume_24h) }}</p>
      </div>
      <div class="panel p-4">
        <p class="text-xs text-mist-dim uppercase tracking-wider font-semibold mb-1">Total Volume</p>
        <p class="text-2xl font-extrabold tabular">{{ compact(stats.total_volume) }}</p>
      </div>
      <div class="panel p-4">
        <p class="text-xs text-mist-dim uppercase tracking-wider font-semibold mb-1">Active Markets</p>
        <p class="text-2xl font-extrabold tabular">{{ stats.active_markets }}</p>
      </div>
      <div class="panel p-4">
        <p class="text-xs text-mist-dim uppercase tracking-wider font-semibold mb-1">Liquidity</p>
        <p class="text-2xl font-extrabold tabular">{{ compact(stats.total_liquidity) }}</p>
      </div>
    </section>

    <!-- featured -->
    <section v-if="featured" class="mb-8" aria-label="Featured market">
      <NuxtLink :to="`/market/${featured.slug}`"
        class="panel panel-hover relative overflow-hidden block p-6 sm:p-8">
        <div class="absolute inset-0 opacity-[0.07] pointer-events-none"
          :style="{ background: `radial-gradient(700px 300px at 85% 0%, ${featured.color}, transparent 65%)` }" aria-hidden="true"></div>
        <div class="relative grid grid-cols-1 lg:grid-cols-2 gap-6 items-center">
          <div>
            <div class="flex items-center gap-2 mb-3">
              <span class="text-[10px] font-extrabold uppercase tracking-widest text-arc border border-arc/40 bg-arc/10 rounded-full px-2.5 py-1">
                Featured
              </span>
              <span class="text-xs font-semibold text-mist-dim uppercase tracking-wider">{{ featured.category }}</span>
            </div>
            <h2 class="text-xl sm:text-2xl font-extrabold leading-tight mb-4">{{ featured.question }}</h2>
            <div class="flex items-center gap-6">
              <div>
                <p class="text-3xl font-extrabold tabular" :class="featured.yes_price >= 0.5 ? 'text-yes' : 'text-no'">
                  {{ cents(featured.yes_price) }}
                </p>
                <p class="text-xs text-mist-dim font-semibold">YES · {{ signed(featured.change_24h * 100, (n: number) => n.toFixed(0) + '¢') }} 24h</p>
              </div>
              <div>
                <p class="text-lg font-extrabold tabular">{{ compact(featured.volume) }}</p>
                <p class="text-xs text-mist-dim font-semibold">Volume</p>
              </div>
              <div>
                <p class="text-lg font-extrabold tabular">{{ compact(featured.liquidity) }}</p>
                <p class="text-xs text-mist-dim font-semibold">Liquidity</p>
              </div>
            </div>
          </div>
          <div class="hidden lg:block">
            <PriceChart :points="featuredHistory" :height="200" />
          </div>
        </div>
      </NuxtLink>
    </section>

    <div class="grid grid-cols-1 lg:grid-cols-[1fr_300px] gap-6">
      <!-- markets grid -->
      <section aria-label="Markets">
        <div class="flex flex-wrap items-center gap-2 mb-4">
          <button class="chip" :class="!category ? 'border-arc/50 bg-arc/10 text-arc' : 'border-ink-600 text-mist hover:text-paper'"
            @click="category = null">All</button>
          <button v-for="c in categories" :key="c" class="chip"
            :class="category === c ? 'border-arc/50 bg-arc/10 text-arc' : 'border-ink-600 text-mist hover:text-paper'"
            @click="category = category === c ? null : c">
            {{ c }}
          </button>
        </div>

        <div class="flex flex-wrap items-center gap-2 mb-4">
          <div class="flex gap-1 p-1 bg-ink-850 border border-ink-600 rounded-lg">
            <button v-for="s in [
              { k: 'trending', l: 'Trending' },
              { k: 'newest', l: 'Newest' },
              { k: 'ending', l: 'Ending soon' },
              { k: 'liquidity', l: 'Liquidity' },
            ]" :key="s.k" class="rounded-md px-3 py-1.5 text-xs font-semibold transition"
              :class="sort === s.k ? 'bg-ink-700 text-paper' : 'text-mist hover:text-paper'"
              @click="sort = s.k">{{ s.l }}</button>
          </div>
          <label class="chip cursor-pointer border-ink-600 text-mist">
            <input v-model="showResolved" type="checkbox" class="accent-teal-500 h-3.5 w-3.5" />
            Show resolved
          </label>
          <span class="text-xs text-mist-dim ml-auto tabular">{{ markets.length }} markets</span>
        </div>

        <div v-if="loading" class="grid sm:grid-cols-2 xl:grid-cols-3 gap-3">
          <div v-for="i in 6" :key="i" class="panel p-4 space-y-3">
            <div class="flex gap-3">
              <div class="skeleton h-10 w-10 rounded-xl" />
              <div class="flex-1 space-y-2"><div class="skeleton h-3 w-full" /><div class="skeleton h-3 w-2/3" /></div>
            </div>
            <div class="skeleton h-8 w-24" />
          </div>
        </div>

        <div v-else-if="markets.length === 0" class="panel p-12 text-center">
          <p class="text-mist font-semibold">No markets match your filters</p>
          <p class="text-sm text-mist-dim mt-1">Try a different category or clear the search.</p>
        </div>

        <div v-else class="grid sm:grid-cols-2 xl:grid-cols-3 gap-3">
          <MarketCard v-for="m in markets" :key="m.slug" :market="m" />
        </div>
      </section>

      <!-- sidebar -->
      <aside class="space-y-4" aria-label="Top movers and recent activity">
        <div class="panel p-4">
          <h3 class="font-extrabold text-sm uppercase tracking-wider text-mist mb-3">Top movers 24h</h3>
          <ul class="space-y-1">
            <li v-for="m in movers" :key="m.slug">
              <NuxtLink :to="`/market/${m.slug}`" class="flex items-center gap-2.5 rounded-lg px-2 py-2 hover:bg-ink-700 transition">
                <span class="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg text-[10px] font-extrabold text-ink-950"
                  :style="{ background: m.color }">{{ m.icon }}</span>
                <span class="flex-1 min-w-0 text-[13px] font-medium truncate">{{ m.question }}</span>
                <span class="text-xs font-bold tabular" :class="m.change_24h > 0 ? 'text-yes' : 'text-no'">
                  {{ signed(m.change_24h * 100, (n: number) => n.toFixed(0) + '¢') }}
                </span>
              </NuxtLink>
            </li>
            <li v-if="movers.length === 0" class="text-xs text-mist-dim px-2 py-3">Quiet day in the markets...</li>
          </ul>
        </div>

        <div class="panel p-4">
          <h3 class="font-extrabold text-sm uppercase tracking-wider text-mist mb-3">Recent trades</h3>
          <ul class="space-y-2.5">
            <li v-for="t in recentTrades" :key="t.id" class="text-xs">
              <p class="flex items-center gap-1.5 mb-0.5">
                <span class="font-bold">{{ t.taker }}</span>
                <span class="font-semibold" :class="t.outcome === 'yes' ? 'text-yes' : 'text-no'">
                  {{ t.side === 'buy' ? 'bought' : 'sold' }} {{ t.outcome.toUpperCase() }}
                </span>
              </p>
              <NuxtLink :to="`/market/${t.market_slug}`" class="text-mist-dim hover:text-paper line-clamp-1">
                {{ t.market_question }}
              </NuxtLink>
            </li>
            <li v-if="recentTrades.length === 0" class="text-xs text-mist-dim px-2 py-3">No trades yet.</li>
          </ul>
          <NuxtLink to="/activity" class="mt-3 inline-block text-xs font-bold text-arc hover:underline">View all activity →</NuxtLink>
        </div>

        <div class="panel p-4 bg-gradient-to-br from-arc/10 to-arc-violet/10">
          <h3 class="font-extrabold text-sm mb-1.5">Create your own market</h3>
          <p class="text-xs text-mist mb-3">Ask a question, set the rules, and let the crowd trade on the outcome.</p>
          <NuxtLink to="/create" class="btn-primary w-full text-sm">Create market</NuxtLink>
        </div>
      </aside>
    </div>
  </div>
</template>
