<script setup lang="ts">
import type { MarketCard as Card } from '~/composables/useApi'

const route = useRoute()
const { api } = useApi()
const { isAuthed, user } = useAuth()
const toast = useToast()
const { compact, money, timeLeft, fmtDate, cents, signed } = useFormat()

interface Detail extends Card {
  description: string
  rules: string
  resolution_source: string
  reward_rate: number
  lp_shares: number
  comments_count: number
  trades_count: number
  created_by?: string
  my_positions: { outcome: 'yes' | 'no'; shares: number; avg_price: number; current_price: number; value: number; pnl: number }[]
  my_liquidity?: { lp_shares: number; rewards_accrued: number } | null
}

const market = ref<Detail | null>(null)
const book = ref<{ yes: { asks: [number, number][]; bids: [number, number][] }; no: { asks: [number, number][]; bids: [number, number][] } } | null>(null)
const history = ref<[number, number][]>([])
const trades = ref<any[]>([])
const loading = ref(true)
const range = ref(168) // hours: 24 / 168 / 720 / all(7200)
const outcome = ref<'yes' | 'no'>('yes')
const tab = ref<'about' | 'rules' | 'comments'>('about')

const ranges = [
  { h: 24, l: '1D' },
  { h: 168, l: '1W' },
  { h: 720, l: '1M' },
  { h: 7200, l: 'All' },
]

const bookOutcome = computed(() => (book.value ? book.value[outcome.value] : { asks: [], bids: [] }))
const positionForOutcome = computed(() =>
  market.value?.my_positions.find((p) => p.outcome === outcome.value) || null
)
const totalMyShares = computed(() =>
  (market.value?.my_positions || []).reduce((a, p) => a + p.shares, 0)
)

async function loadDetail() {
  try {
    const [m, b, t] = await Promise.all([
      api<Detail>(`/markets/${route.params.slug}`),
      api<any>(`/markets/${route.params.slug}/book`),
      api<{ trades: any[] }>(`/markets/${route.params.slug}/trades?limit=20`),
    ])
    market.value = m
    book.value = b.book ? b : (b as any)
    if (!book.value || !(book.value as any).yes) {
      book.value = (b as any).book
    }
    trades.value = t.trades
  } catch (e: any) {
    if (e?.statusCode === 404) {
      showError({ statusCode: 404, message: 'Market not found' })
    }
  }
  loading.value = false
}

async function loadHistory() {
  try {
    const h = await api<{ points: [number, number][] }>(`/markets/${route.params.slug}/history?hours=${range.value}`)
    history.value = h.points
  } catch {}
}

async function refreshAll() {
  await Promise.all([loadDetail(), loadHistory()])
}

let pollTimer: ReturnType<typeof setInterval> | null = null
onMounted(() => {
  refreshAll()
  pollTimer = setInterval(() => {
    loadDetail()
  }, 5000)
})
onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
})

watch(range, loadHistory)

// liquidity
const liqAmount = ref<number | null>(null)
const liqBusy = ref(false)

async function addLiquidity() {
  const amt = liqAmount.value ?? 0
  if (amt < 10) {
    toast.error('Minimum deposit is 10 USDC')
    return
  }
  liqBusy.value = true
  try {
    await api(`/markets/${route.params.slug}/liquidity`, { method: 'POST', body: { amount: amt } })
    toast.success(`Added ${money(amt)} of liquidity. You now earn rewards.`)
    liqAmount.value = null
    loadDetail()
  } catch (e: any) {
    toast.error(e?.data?.detail || 'Could not add liquidity')
  } finally {
    liqBusy.value = false
  }
}

async function claimRewards() {
  try {
    const res = await api<{ claimed: number }>(`/markets/${route.params.slug}/claim-rewards`, { method: 'POST' })
    if (res.claimed > 0) toast.success(`Claimed ${money(res.claimed)} in rewards`)
    else toast.info('Nothing to claim yet — rewards accrue every hour')
    loadDetail()
  } catch (e: any) {
    toast.error(e?.data?.detail || 'Claim failed')
  }
}

const redeemable = computed(() =>
  market.value?.status === 'resolved' && (market.value.my_positions?.length ?? 0) > 0
)

useHead(() => ({ title: market.value ? `${market.value.question} — arcmarket` : 'arcmarket' }))
</script>

<template>
  <div class="mx-auto max-w-7xl px-4 sm:px-6 py-6">
    <div v-if="loading" class="grid grid-cols-1 lg:grid-cols-[1fr_380px] gap-6">
      <div class="space-y-4">
        <div class="skeleton h-8 w-3/4" />
        <div class="skeleton h-[320px] w-full rounded-2xl" />
      </div>
      <div class="skeleton h-[430px] w-full rounded-2xl" />
    </div>

    <div v-else-if="market" class="grid grid-cols-1 lg:grid-cols-[1fr_380px] gap-6 items-start">
      <!-- LEFT -->
      <div class="min-w-0 space-y-4">
        <div>
          <div class="flex flex-wrap items-center gap-2 mb-3">
            <span class="flex h-9 w-9 items-center justify-center rounded-xl text-xs font-extrabold text-ink-950"
              :style="{ background: market.color }">{{ market.icon }}</span>
            <span class="chip !min-h-0 !py-1 border-ink-600 text-xs text-mist">{{ market.category }}</span>
            <span v-if="market.status === 'active'" class="chip !min-h-0 !py-1 border-ink-600 text-xs text-mist">
              {{ timeLeft(market.end_date) }}
            </span>
            <span v-if="market.status === 'resolved'"
              class="chip !min-h-0 !py-1 border-brand-gold/50 bg-brand-gold/10 text-brand-gold text-xs font-bold">
              Resolved: {{ market.resolution?.toUpperCase() }}
            </span>
            <span class="text-xs text-mist-dim ml-auto">Ends {{ fmtDate(market.end_date) }}</span>
          </div>
          <h1 class="text-xl sm:text-2xl lg:text-[28px] font-extrabold leading-tight tracking-tight">
            {{ market.question }}
          </h1>
          <div class="flex flex-wrap gap-x-6 gap-y-2 mt-3 text-sm">
            <div>
              <p class="text-mist-dim text-xs font-semibold uppercase tracking-wide">Volume</p>
              <p class="font-bold tabular">{{ compact(market.volume) }}</p>
            </div>
            <div>
              <p class="text-mist-dim text-xs font-semibold uppercase tracking-wide">Liquidity</p>
              <p class="font-bold tabular">{{ compact(market.liquidity) }}</p>
            </div>
            <div>
              <p class="text-mist-dim text-xs font-semibold uppercase tracking-wide">Trades</p>
              <p class="font-bold tabular">{{ market.trades_count.toLocaleString() }}</p>
            </div>
            <div v-if="market.created_by">
              <p class="text-mist-dim text-xs font-semibold uppercase tracking-wide">Created by</p>
              <p class="font-bold">{{ market.created_by }}</p>
            </div>
          </div>
        </div>

        <div v-if="market.status === 'resolved'"
          class="panel p-4 !border-brand-gold/40 bg-brand-gold/5 flex items-center gap-3">
          <svg class="h-5 w-5 text-brand-gold shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M9 12.5 11 14.5 15 10.5M12 3l7.5 3v5c0 4.5-3 8.5-7.5 10-4.5-1.5-7.5-5.5-7.5-10V6L12 3Z" />
          </svg>
          <p class="text-sm">
            <span class="font-bold">Market resolved: {{ market.resolution?.toUpperCase() }}.</span>
            <span class="text-mist"> Winning shares redeem for $1.00 each — use the panel on the right to redeem.</span>
          </p>
        </div>

        <!-- chart -->
        <div class="panel p-4">
          <div class="flex items-center justify-between mb-3 flex-wrap gap-2">
            <div class="flex items-baseline gap-2">
              <span class="text-3xl font-extrabold tabular" :class="(outcome === 'yes' ? market.yes_price : market.no_price) >= 0.5 ? 'text-yes' : 'text-no'">
                {{ cents(outcome === 'yes' ? market.yes_price : market.no_price) }}
              </span>
              <span class="text-sm font-bold" :class="outcome === 'yes' ? 'text-yes' : 'text-no'">{{ outcome.toUpperCase() }}</span>
              <span v-if="market.status === 'active'" class="text-xs font-bold tabular"
                :class="market.change_24h >= 0 ? 'text-yes' : 'text-no'">
                {{ signed(market.change_24h * 100, (n: number) => n.toFixed(1) + '¢') }} 24h
              </span>
            </div>
            <div class="flex gap-1 p-1 bg-ink-900 border border-ink-600 rounded-lg" role="tablist" aria-label="Chart range">
              <button v-for="r in ranges" :key="r.h" class="rounded-md px-2.5 py-1 text-xs font-bold transition"
                :class="range === r.h ? 'bg-ink-700 text-paper' : 'text-mist hover:text-paper'"
                role="tab" :aria-selected="range === r.h"
                @click="range = r.h">{{ r.l }}</button>
            </div>
          </div>
          <PriceChart :points="history" :height="300" :loading="history.length === 0" />
        </div>

        <!-- about / rules / comments -->
        <div class="panel">
          <div class="flex gap-1 p-1.5 border-b border-ink-600" role="tablist" aria-label="Market information">
            <button class="rounded-lg px-4 py-2 text-sm font-bold transition"
              :class="tab === 'about' ? 'bg-ink-700 text-paper' : 'text-mist hover:text-paper'"
              role="tab" :aria-selected="tab === 'about'" @click="tab = 'about'">About</button>
            <button class="rounded-lg px-4 py-2 text-sm font-bold transition"
              :class="tab === 'rules' ? 'bg-ink-700 text-paper' : 'text-mist hover:text-paper'"
              role="tab" :aria-selected="tab === 'rules'" @click="tab = 'rules'">Resolution</button>
            <button class="rounded-lg px-4 py-2 text-sm font-bold transition relative"
              :class="tab === 'comments' ? 'bg-ink-700 text-paper' : 'text-mist hover:text-paper'"
              role="tab" :aria-selected="tab === 'comments'" @click="tab = 'comments'">
              Comments
              <span class="ml-1 text-xs text-mist-dim tabular">{{ market.comments_count }}</span>
            </button>
          </div>
          <div class="p-5">
            <div v-if="tab === 'about'" class="space-y-4">
              <p class="text-[15px] leading-relaxed text-paper-dim">{{ market.description }}</p>
              <div class="flex items-center gap-2 text-xs text-mist-dim">
                <svg class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" aria-hidden="true">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M13.2 10.2 16.8 6.6a4 4 0 0 0-5.7-5.6l-2 2M10.8 13.8 7.2 17.4a4 4 0 0 0 5.7 5.6l2-2M8 16l8-8" />
                </svg>
                Resolution source: <span class="font-semibold text-mist">{{ market.resolution_source }}</span>
              </div>
            </div>
            <div v-else-if="tab === 'rules'" class="space-y-4">
              <p class="text-[15px] leading-relaxed text-paper-dim">{{ market.rules }}</p>
              <div class="rounded-xl bg-ink-900 border border-ink-600 p-4 text-sm space-y-2">
                <p class="font-bold text-paper">How payouts work</p>
                <p class="text-mist leading-relaxed">
                  Each share pays <span class="font-bold text-paper">$1.00</span> if its outcome wins at resolution,
                  and $0.00 otherwise. YES and NO prices always sum to roughly $1.00.
                  Buying a share at 40¢ means risking 40¢ to win $1.00.
                </p>
              </div>
            </div>
            <div v-else>
              <CommentsSection :slug="market.slug" :key="market.slug" />
            </div>
          </div>
        </div>

        <!-- recent trades -->
        <div class="panel p-4">
          <h3 class="font-extrabold text-sm uppercase tracking-wider text-mist mb-3">Recent trades</h3>
          <div class="space-y-2 max-h-72 overflow-y-auto pr-1">
            <div v-for="t in trades" :key="t.id"
              class="flex items-center justify-between text-sm rounded-lg px-3 py-2 hover:bg-ink-700/60 transition">
              <div class="flex items-center gap-2 min-w-0">
                <span class="font-bold" :class="t.outcome === 'yes' ? 'text-yes' : 'text-no'">
                  {{ t.side === 'buy' ? 'Bought' : 'Sold' }} {{ t.outcome.toUpperCase() }}
                </span>
                <span class="text-mist-dim truncate">{{ t.taker }}</span>
              </div>
              <div class="flex items-center gap-4 shrink-0 tabular">
                <span class="text-mist">{{ Math.round(t.shares).toLocaleString() }} sh @ {{ cents(t.price) }}</span>
                <span class="text-mist-dim text-xs">{{ compact(t.notional) }}</span>
              </div>
            </div>
            <p v-if="trades.length === 0" class="text-sm text-mist-dim text-center py-4">No trades yet.</p>
          </div>
        </div>
      </div>

      <!-- RIGHT -->
      <div class="space-y-4 lg:sticky lg:top-20">
        <TradePanel
          v-model:outcome="outcome"
          :market="market"
          :book="bookOutcome"
          :balance="user?.usdc_balance"
          :max-shares="positionForOutcome?.shares ?? 0"
          :redeemable="redeemable"
          @placed="refreshAll"
          @redeemed="refreshAll"
        />

        <!-- order book -->
        <div class="panel p-4">
          <div class="flex items-center justify-between mb-3">
            <h3 class="font-extrabold text-sm uppercase tracking-wider text-mist">Order book</h3>
            <div class="flex gap-1 p-0.5 bg-ink-900 border border-ink-600 rounded-md">
              <button class="rounded px-2 py-1 text-xs font-bold transition"
                :class="outcome === 'yes' ? 'bg-ink-700 text-yes' : 'text-mist'"
                @click="outcome = 'yes'">YES</button>
              <button class="rounded px-2 py-1 text-xs font-bold transition"
                :class="outcome === 'no' ? 'bg-ink-700 text-no' : 'text-mist'"
                @click="outcome = 'no'">NO</button>
            </div>
          </div>
          <OrderBook :book="bookOutcome" :outcome="outcome" />
        </div>

        <!-- my positions -->
        <div v-if="market.my_positions.length" class="panel p-4">
          <h3 class="font-extrabold text-sm uppercase tracking-wider text-mist mb-3">Your position</h3>
          <div class="space-y-2">
            <div v-for="p in market.my_positions" :key="p.outcome"
              class="flex items-center justify-between rounded-xl bg-ink-900 border border-ink-600 px-3 py-2.5">
              <div>
                <p class="text-sm font-bold" :class="p.outcome === 'yes' ? 'text-yes' : 'text-no'">
                  {{ p.shares.toLocaleString('en-US', { maximumFractionDigits: 0 }) }} {{ p.outcome.toUpperCase() }}
                </p>
                <p class="text-xs text-mist-dim tabular">avg {{ cents(p.avg_price) }} · now {{ cents(p.current_price) }}</p>
              </div>
              <div class="text-right">
                <p class="text-sm font-bold tabular">{{ money(p.value) }}</p>
                <p class="text-xs font-bold tabular" :class="p.pnl >= 0 ? 'text-yes' : 'text-no'">
                  {{ signed(p.pnl) }}
                </p>
              </div>
            </div>
          </div>
        </div>

        <!-- liquidity -->
        <div class="panel p-4">
          <div class="flex items-center justify-between mb-1">
            <h3 class="font-extrabold text-sm uppercase tracking-wider text-mist">Liquidity pool</h3>
            <span class="text-xs font-bold text-arc tabular">{{ compact(market.reward_rate) }}/day rewards</span>
          </div>
          <p class="text-xs text-mist-dim mb-3">
            Deposit USDC to deepen the book and earn daily rewards pro-rata. Withdraw anytime.
          </p>
          <div class="flex items-center gap-2 mb-3 text-sm tabular">
            <span class="text-mist">Pool:</span>
            <span class="font-bold">{{ compact(market.liquidity) }}</span>
            <span v-if="market.lp_shares > 0" class="text-mist-dim text-xs">· {{ compact(market.lp_shares) }} LP shares</span>
          </div>

          <div v-if="market.my_liquidity" class="rounded-xl bg-arc/5 border border-arc/25 p-3 mb-3 text-sm space-y-1.5">
            <div class="flex justify-between">
              <span class="text-mist">Your stake</span>
              <span class="font-bold tabular">{{ money(market.my_liquidity.lp_shares) }}</span>
            </div>
            <div class="flex justify-between">
              <span class="text-mist">Rewards accrued</span>
              <span class="font-bold tabular text-arc">{{ money(market.my_liquidity.rewards_accrued) }}</span>
            </div>
            <button class="btn-ghost w-full !min-h-0 !py-2 text-sm mt-1" @click="claimRewards">Claim rewards</button>
          </div>

          <div class="flex gap-2">
            <input v-model.number="liqAmount" type="number" min="10" step="10" class="input tabular !min-h-0 !py-2 flex-1"
              placeholder="10 USDC min" aria-label="Liquidity deposit amount" />
            <button class="btn-primary !min-h-0 !py-2 text-sm !px-4" :disabled="liqBusy || market.status !== 'active'"
              @click="addLiquidity">Add</button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
