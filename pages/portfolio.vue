<script setup lang="ts">
const { api } = useApi()
const { isAuthed, authModal, user } = useAuth()
const toast = useToast()
const { money, compact, cents, signed, timeAgo } = useFormat()

interface PositionRow {
  market_slug: string; market_question: string; category: string; icon: string; color: string
  status: string; resolution?: string; outcome: 'yes' | 'no'; shares: number; avg_price: number
  current_price: number; value: number; cost: number; pnl: number; redeemable: boolean
}
interface Portfolio {
  balance: number; portfolio_value: number; total_value: number; unrealized_pnl: number
  realized_pnl: number; volume_traded: number; positions: PositionRow[]; redeemable_count: number
  transactions: { id: number; type: string; amount: number; meta: string; created_at: string }[]
}

const pf = ref<Portfolio | null>(null)
const openOrders = ref<any[]>([])
const loading = ref(true)
const tab = ref<'positions' | 'orders' | 'history'>('positions')

async function load() {
  if (!isAuthed.value) return
  try {
    const [p, o] = await Promise.all([
      api<Portfolio>('/portfolio'),
      api<{ orders: any[] }>('/orders/open'),
    ])
    pf.value = p
    openOrders.value = o.orders
  } catch {}
  loading.value = false
}

onMounted(() => {
  load()
  const t = setInterval(load, 8000)
  onUnmounted(() => clearInterval(t))
})

watch(isAuthed, load)

async function redeem(slug: string) {
  try {
    const res = await api<{ payout: number }>('/portfolio/redeem', { method: 'POST', body: { slug } })
    toast.success(`Redeemed ${money(res.payout)}`)
    load()
  } catch (e: any) {
    toast.error(e?.data?.detail || 'Redeem failed')
  }
}

async function cancel(id: number) {
  try {
    await api(`/orders/${id}`, { method: 'DELETE' })
    toast.info('Order cancelled')
    load()
  } catch (e: any) {
    toast.error(e?.data?.detail || 'Cancel failed')
  }
}

async function faucet() {
  try {
    const res = await api<{ balance: number; added: number }>('/wallet/faucet', { method: 'POST' })
    toast.success(`$${res.added} test USDC deposited from the Arc faucet`)
    load()
    user.value && (user.value.usdc_balance = res.balance)
  } catch (e: any) {
    toast.error(e?.data?.detail || 'Faucet unavailable')
  }
}

const typeLabels: Record<string, string> = {
  faucet: 'Faucet deposit', signup_bonus: 'Welcome bonus', trade: 'Trade',
  redeem: 'Redemption', reward: 'Liquidity reward', liq_add: 'Liquidity added',
  liq_remove: 'Liquidity removed', note: 'Market event',
}

useHead({ title: 'Portfolio — arcmarket' })
</script>

<template>
  <div class="mx-auto max-w-7xl px-4 sm:px-6 py-6">
    <div v-if="!isAuthed" class="panel p-12 text-center max-w-md mx-auto mt-10">
      <h1 class="text-2xl font-extrabold mb-2">Your portfolio</h1>
      <p class="text-mist text-sm mb-6">Sign in to see your positions, balances and trading history.</p>
      <button class="btn-primary w-full" @click="authModal = true">Sign in</button>
    </div>

    <template v-else>
      <h1 class="text-2xl font-extrabold tracking-tight mb-5">Portfolio</h1>

      <!-- summary -->
      <div class="grid grid-cols-2 lg:grid-cols-5 gap-3 mb-6">
        <div class="panel p-4">
          <p class="text-xs text-mist-dim uppercase tracking-wider font-semibold mb-1">Cash</p>
          <p class="text-2xl font-extrabold tabular">{{ money(pf?.balance ?? 0) }}</p>
          <button class="text-xs font-bold text-arc mt-1.5 hover:underline" @click="faucet">+ Deposit from faucet</button>
        </div>
        <div class="panel p-4">
          <p class="text-xs text-mist-dim uppercase tracking-wider font-semibold mb-1">Positions</p>
          <p class="text-2xl font-extrabold tabular">{{ money(pf?.portfolio_value ?? 0) }}</p>
        </div>
        <div class="panel p-4">
          <p class="text-xs text-mist-dim uppercase tracking-wider font-semibold mb-1">Net worth</p>
          <p class="text-2xl font-extrabold tabular">{{ money(pf?.total_value ?? 0) }}</p>
        </div>
        <div class="panel p-4">
          <p class="text-xs text-mist-dim uppercase tracking-wider font-semibold mb-1">Unrealized P&L</p>
          <p class="text-2xl font-extrabold tabular" :class="(pf?.unrealized_pnl ?? 0) >= 0 ? 'text-yes' : 'text-no'">
            {{ signed(pf?.unrealized_pnl ?? 0) }}
          </p>
        </div>
        <div class="panel p-4">
          <p class="text-xs text-mist-dim uppercase tracking-wider font-semibold mb-1">Realized P&L</p>
          <p class="text-2xl font-extrabold tabular" :class="(pf?.realized_pnl ?? 0) >= 0 ? 'text-yes' : 'text-no'">
            {{ signed(pf?.realized_pnl ?? 0) }}
          </p>
        </div>
      </div>

      <!-- redeem banner -->
      <div v-if="(pf?.redeemable_count ?? 0) > 0" class="panel !border-brand-gold/50 bg-brand-gold/5 p-4 mb-6 flex items-center gap-3">
        <span class="flex h-9 w-9 items-center justify-center rounded-full bg-brand-gold/20 text-brand-gold shrink-0">
          <svg class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M12 8v8m-4-4h8M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z" />
          </svg>
        </span>
        <p class="text-sm flex-1">
          <span class="font-bold">You won {{ pf!.redeemable_count }} market{{ pf!.redeemable_count > 1 ? 's' : '' }}!</span>
          <span class="text-mist"> Redeem your winning shares below — each pays $1.00.</span>
        </p>
      </div>

      <!-- tabs -->
      <div class="flex gap-1 p-1 bg-ink-850 border border-ink-600 rounded-xl w-fit mb-4">
        <button v-for="t in [
          { k: 'positions', l: `Positions (${pf?.positions.length ?? 0})` },
          { k: 'orders', l: `Open orders (${openOrders.length})` },
          { k: 'history', l: 'History' },
        ]" :key="t.k" class="rounded-lg px-4 py-2 text-sm font-bold transition"
          :class="tab === t.k ? 'bg-ink-700 text-paper' : 'text-mist hover:text-paper'"
          @click="tab = t.k as any">{{ t.l }}</button>
      </div>

      <div v-if="loading" class="panel p-6 space-y-3">
        <div v-for="i in 4" :key="i" class="skeleton h-12 w-full" />
      </div>

      <!-- positions -->
      <div v-else-if="tab === 'positions'" class="panel overflow-hidden">
        <div v-if="(pf?.positions?.length ?? 0) === 0" class="p-10 text-center">
          <p class="font-semibold text-mist">No open positions</p>
          <p class="text-sm text-mist-dim mt-1">Buy YES or NO on any market to get started.</p>
          <NuxtLink to="/" class="btn-primary mt-4 text-sm !min-h-0 !py-2.5">Browse markets</NuxtLink>
        </div>
        <div v-else class="overflow-x-auto">
          <table class="w-full text-sm">
            <thead>
              <tr class="text-left text-xs text-mist-dim uppercase tracking-wider border-b border-ink-600">
                <th class="px-4 py-3 font-semibold">Market</th>
                <th class="px-4 py-3 font-semibold">Side</th>
                <th class="px-4 py-3 font-semibold text-right">Shares</th>
                <th class="px-4 py-3 font-semibold text-right">Avg</th>
                <th class="px-4 py-3 font-semibold text-right">Now</th>
                <th class="px-4 py-3 font-semibold text-right">Value</th>
                <th class="px-4 py-3 font-semibold text-right">P&L</th>
                <th class="px-4 py-3 font-semibold text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="p in pf?.positions ?? []" :key="p.market_slug + p.outcome" class="border-b border-ink-700 hover:bg-ink-800/60 transition">
                <td class="px-4 py-3 max-w-[280px]">
                  <NuxtLink :to="`/market/${p.market_slug}`" class="flex items-center gap-2 group">
                    <span class="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg text-[9px] font-extrabold text-ink-950" :style="{ background: p.color }">{{ p.icon }}</span>
                    <span class="font-medium truncate group-hover:text-arc transition">{{ p.market_question }}</span>
                  </NuxtLink>
                </td>
                <td class="px-4 py-3">
                  <span class="font-bold" :class="p.outcome === 'yes' ? 'text-yes' : 'text-no'">{{ p.outcome.toUpperCase() }}</span>
                  <span v-if="p.status === 'resolved'" class="ml-1.5 text-[10px] font-bold px-1.5 py-0.5 rounded bg-ink-700 text-brand-gold">
                    {{ p.resolution?.toUpperCase() }}
                  </span>
                </td>
                <td class="px-4 py-3 text-right tabular">{{ p.shares.toLocaleString() }}</td>
                <td class="px-4 py-3 text-right tabular">{{ cents(p.avg_price) }}</td>
                <td class="px-4 py-3 text-right tabular">{{ cents(p.current_price) }}</td>
                <td class="px-4 py-3 text-right tabular font-semibold">{{ money(p.value) }}</td>
                <td class="px-4 py-3 text-right tabular font-bold" :class="p.pnl >= 0 ? 'text-yes' : 'text-no'">{{ signed(p.pnl) }}</td>
                <td class="px-4 py-3 text-right whitespace-nowrap">
                  <button v-if="p.status === 'resolved'" class="btn bg-brand-gold text-ink-950 !min-h-0 !py-1.5 !px-3 text-xs font-bold"
                    @click="redeem(p.market_slug)">Redeem</button>
                  <NuxtLink v-else :to="`/market/${p.market_slug}`" class="btn-ghost !min-h-0 !py-1.5 !px-3 text-xs">Trade</NuxtLink>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- open orders -->
      <div v-else-if="tab === 'orders'" class="panel overflow-hidden">
        <div v-if="openOrders.length === 0" class="p-10 text-center">
          <p class="font-semibold text-mist">No open orders</p>
          <p class="text-sm text-mist-dim mt-1">Limit orders that haven't filled yet will appear here.</p>
        </div>
        <div v-else class="overflow-x-auto">
          <table class="w-full text-sm">
            <thead>
              <tr class="text-left text-xs text-mist-dim uppercase tracking-wider border-b border-ink-600">
                <th class="px-4 py-3 font-semibold">Market</th>
                <th class="px-4 py-3 font-semibold">Order</th>
                <th class="px-4 py-3 font-semibold text-right">Price</th>
                <th class="px-4 py-3 font-semibold text-right">Filled</th>
                <th class="px-4 py-3 font-semibold text-right"></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="o in openOrders" :key="o.id" class="border-b border-ink-700 hover:bg-ink-800/60 transition">
                <td class="px-4 py-3 max-w-[280px] truncate">
                  <NuxtLink :to="`/market/${o.market_slug}`" class="hover:text-arc transition">{{ o.market_question }}</NuxtLink>
                </td>
                <td class="px-4 py-3">
                  <span class="font-bold" :class="o.outcome === 'yes' ? 'text-yes' : 'text-no'">
                    {{ o.side === 'buy' ? 'Buy' : 'Sell' }} {{ o.outcome.toUpperCase() }}
                  </span>
                  <span class="text-mist-dim ml-1.5 text-xs">limit · {{ Math.round(o.size - o.filled) }} left</span>
                </td>
                <td class="px-4 py-3 text-right tabular">{{ cents(o.price) }}</td>
                <td class="px-4 py-3 text-right tabular">{{ Math.round(o.filled) }}/{{ Math.round(o.size) }}</td>
                <td class="px-4 py-3 text-right">
                  <button class="btn-ghost !min-h-0 !py-1.5 !px-3 text-xs" @click="cancel(o.id)">Cancel</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- history -->
      <div v-else class="panel overflow-hidden">
        <div v-if="(pf?.transactions?.length ?? 0) === 0" class="p-10 text-center">
          <p class="font-semibold text-mist">No transactions yet</p>
        </div>
        <ul v-else class="divide-y divide-ink-700">
          <li v-for="t in pf?.transactions ?? []" :key="t.id" class="flex items-center justify-between px-4 py-3 hover:bg-ink-800/60 transition">
            <div class="min-w-0">
              <p class="text-sm font-semibold">{{ typeLabels[t.type] || t.type }}</p>
              <p class="text-xs text-mist-dim truncate">{{ t.meta }} · {{ timeAgo(t.created_at) }}</p>
            </div>
            <span class="font-bold tabular text-sm" :class="t.amount > 0 ? 'text-yes' : t.amount < 0 ? 'text-no' : 'text-mist-dim'">
              {{ signed(t.amount) }}
            </span>
          </li>
        </ul>
      </div>
    </template>
  </div>
</template>
