<script setup lang="ts">
import type { MarketCard as Card } from '~/composables/useApi'

const props = defineProps<{
  market: Card
  book: { asks: [number, number][]; bids: [number, number][] }
  balance?: number
  maxShares?: number
  redeemable?: boolean
}>()

const emit = defineEmits<{ (e: 'placed'): void; (e: 'redeemed'): void }>()
const outcome = defineModel<'yes' | 'no'>('outcome', { default: 'yes' })

const { api } = useApi()
const { isAuthed, authModal, refreshMe } = useAuth()
const toast = useToast()
const { cents, money } = useFormat()

const side = ref<'buy' | 'sell'>('buy')
const otype = ref<'market' | 'limit'>('market')
const size = ref<number | null>(null)
const limitPrice = ref<number | null>(null)
const busy = ref(false)

const isYes = computed(() => outcome.value === 'yes')
const accent = computed(() => (isYes.value ? 'text-yes' : 'text-no'))
const btnClass = computed(() => (side.value === 'buy' ? (isYes.value ? 'btn-yes' : 'btn-no') : 'btn-ghost'))

interface Level { price: number; shares: number }

const levels = computed<Level[]>(() => {
  const arr = side.value === 'buy' ? props.book.asks : props.book.bids
  return arr.map(([p, s]) => ({ price: p, shares: s }))
})

const estimate = computed(() => {
  const q = size.value ?? 0
  if (q <= 0 || !levels.value.length) return null
  if (otype.value === 'limit' && limitPrice.value != null) {
    const p = limitPrice.value / 100
    if (side.value === 'buy') {
      const bestAsk = levels.value[0]?.price ?? p
      const marketable = p >= bestAsk - 1e-9
      return { avg: p, total: p * q, marketable, worst: p, fillable: marketable ? q : 0 }
    }
    const bestBid = levels.value[0]?.price ?? p
    const marketable = p <= bestBid + 1e-9
    return { avg: p, total: p * q, marketable, worst: p, fillable: marketable ? q : 0 }
  }
  let remaining = q
  let cost = 0
  let filled = 0
  let worst = levels.value[0]?.price ?? 0
  for (const l of levels.value) {
    if (remaining <= 0) break
    const take = Math.min(l.shares, remaining)
    cost += take * l.price
    filled += take
    remaining -= take
    worst = l.price
  }
  if (filled <= 0) return null
  return { avg: cost / filled, total: cost, worst, fillable: filled, marketable: true }
})

const estAvg = computed(() => (estimate.value ? cents(estimate.value.avg) : '—'))
const estTotal = computed(() => (estimate.value ? money(estimate.value.total) : '—'))
const potential = computed(() => {
  const q = size.value ?? 0
  if (q <= 0) return null
  if (side.value === 'buy') {
    const cost = estimate.value?.total ?? 0
    return { ret: q, profit: q - cost, pct: cost > 0 ? ((q - cost) / cost) * 100 : 0 }
  }
  return null
})

const quickSizes = computed(() => {
  if (side.value === 'sell') {
    const max = props.maxShares ?? 0
    return [
      { label: '25%', v: Math.floor(max * 0.25) },
      { label: '50%', v: Math.floor(max * 0.5) },
      { label: '75%', v: Math.floor(max * 0.75) },
      { label: 'Max', v: Math.floor(max) },
    ].filter((q) => q.v >= 1)
  }
  const bal = props.balance ?? 0
  const p = estimate.value?.avg || levels.value[0]?.price || 0.5
  return [
    { label: '25%', v: Math.floor((bal * 0.25) / p) },
    { label: '50%', v: Math.floor((bal * 0.5) / p) },
    { label: 'Max', v: Math.floor(bal / p) },
  ].filter((q) => q.v >= 1)
})

function setOutcome(o: 'yes' | 'no') {
  outcome.value = o
}

async function place() {
  if (!isAuthed.value) {
    authModal.value = true
    return
  }
  const q = size.value ?? 0
  if (q < 1) {
    toast.error('Enter at least 1 share')
    return
  }
  busy.value = true
  try {
    const body: any = {
      slug: props.market.slug,
      outcome: outcome.value,
      side: side.value,
      order_type: otype.value,
      size: q,
    }
    if (otype.value === 'limit') {
      if (limitPrice.value == null || limitPrice.value < 1 || limitPrice.value > 99) {
        toast.error('Limit price must be between 1¢ and 99¢')
        busy.value = false
        return
      }
      body.price = limitPrice.value / 100
    }
    const res = await api<{ fill: any; balance: number }>('/orders', { method: 'POST', body })
    const f = res.fill
    if (f.filled > 0) {
      const avgC = cents(f.avg_price)
      toast.success(
        f.remaining > 0
          ? `Filled ${Math.round(f.filled)} of ${q} shares — ${f.filled ? 'avg ' + avgC : ''}, remainder is resting`
          : `${side.value === 'buy' ? 'Bought' : 'Sold'} ${Math.round(f.filled)} ${outcome.value.toUpperCase()} shares @ ${avgC}`
      )
    } else {
      toast.info('Order is resting on the book')
    }
    size.value = null
    emit('placed')
    refreshMe()
  } catch (e: any) {
    toast.error(e?.data?.detail || 'Order failed')
  } finally {
    busy.value = false
  }
}

const redeemBusy = ref(false)
async function redeem() {
  redeemBusy.value = true
  try {
    const res = await api<{ payout: number }>('/portfolio/redeem', {
      method: 'POST',
      body: { slug: props.market.slug },
    })
    toast.success(`Redeemed ${money(res.payout)} to your wallet`)
    emit('redeemed')
    refreshMe()
  } catch (e: any) {
    toast.error(e?.data?.detail || 'Redeem failed')
  } finally {
    redeemBusy.value = false
  }
}

watch(outcome, () => {
  size.value = null
})
watch(side, () => {
  size.value = null
})
</script>

<template>
  <div class="panel p-4">
    <!-- outcome toggle -->
    <div class="grid grid-cols-2 gap-1.5 p-1.5 bg-ink-900 border border-ink-600 rounded-xl mb-4">
      <button
        class="chip justify-center !w-full font-bold"
        :class="isYes ? '!border-yes !bg-yes/15 text-yes' : 'border-transparent text-mist hover:text-paper'"
        :aria-pressed="isYes"
        @click="setOutcome('yes')"
      >
        YES <span class="tabular">{{ cents(market.yes_price) }}</span>
      </button>
      <button
        class="chip justify-center !w-full font-bold"
        :class="!isYes ? '!border-no !bg-no/15 text-no' : 'border-transparent text-mist hover:text-paper'"
        :aria-pressed="!isYes"
        @click="setOutcome('no')"
      >
        NO <span class="tabular">{{ cents(market.no_price) }}</span>
      </button>
    </div>

    <!-- buy/sell + type -->
    <div class="grid grid-cols-2 gap-2 mb-4">
      <div class="grid grid-cols-2 gap-1 p-1 bg-ink-900 border border-ink-600 rounded-lg">
        <button class="rounded-md py-1.5 text-sm font-semibold transition"
          :class="side === 'buy' ? 'bg-ink-700 text-paper' : 'text-mist hover:text-paper'"
          @click="side = 'buy'">Buy</button>
        <button class="rounded-md py-1.5 text-sm font-semibold transition"
          :class="side === 'sell' ? 'bg-ink-700 text-paper' : 'text-mist hover:text-paper'"
          @click="side = 'sell'">Sell</button>
      </div>
      <div class="grid grid-cols-2 gap-1 p-1 bg-ink-900 border border-ink-600 rounded-lg">
        <button class="rounded-md py-1.5 text-sm font-semibold transition"
          :class="otype === 'market' ? 'bg-ink-700 text-paper' : 'text-mist hover:text-paper'"
          @click="otype = 'market'">Market</button>
        <button class="rounded-md py-1.5 text-sm font-semibold transition"
          :class="otype === 'limit' ? 'bg-ink-700 text-paper' : 'text-mist hover:text-paper'"
          @click="otype = 'limit'">Limit</button>
      </div>
    </div>

    <div class="space-y-3">
      <div v-if="otype === 'limit'">
        <label class="label" for="limit-price">Limit price ({{ outcome.toUpperCase() }})</label>
        <div class="relative">
          <input id="limit-price" v-model.number="limitPrice" type="number" min="1" max="99" step="1"
            class="input tabular pr-12" placeholder="30" />
          <span class="absolute right-3.5 top-1/2 -translate-y-1/2 text-mist-dim font-bold">¢</span>
        </div>
        <p v-if="estimate && !estimate.marketable" class="text-xs text-brand-gold mt-1.5">
          This limit will rest on the book until matched.
        </p>
      </div>

      <div>
        <div class="flex items-center justify-between mb-1.5">
          <label class="label !mb-0" for="order-size">Shares</label>
          <div class="flex gap-1">
            <button v-for="q in quickSizes" :key="q.label" class="chip !py-0.5 !px-2 !min-h-0 text-xs border-ink-600 text-mist hover:text-paper"
              @click="size = q.v">{{ q.label }}</button>
          </div>
        </div>
        <input id="order-size" v-model.number="size" type="number" min="1" step="1" class="input tabular text-lg font-bold"
          :placeholder="side === 'buy' ? 'Number of shares' : `You own ${maxShares ?? 0}`" />
        <p v-if="side === 'buy'" class="text-xs text-mist-dim mt-1.5">
          Max ≈ {{ quickSizes.at(-1)?.v ?? 0 }} shares at current prices
        </p>
        <p v-else-if="maxShares != null" class="text-xs text-mist-dim mt-1.5">
          Position: {{ maxShares.toLocaleString() }} {{ outcome.toUpperCase() }} shares
        </p>
      </div>

      <div class="rounded-xl bg-ink-900 border border-ink-600 p-3 space-y-2 text-sm">
        <div class="flex justify-between">
          <span class="text-mist">Avg {{ side === 'buy' ? 'price' : 'proceeds' }}</span>
          <span class="font-semibold tabular" :class="accent">{{ estAvg }}</span>
        </div>
        <div class="flex justify-between">
          <span class="text-mist">{{ side === 'buy' ? 'Total cost' : 'You receive' }}</span>
          <span class="font-semibold tabular">{{ estTotal }}</span>
        </div>
        <template v-if="side === 'buy' && potential">
          <div class="flex justify-between">
            <span class="text-mist">If {{ isYes ? 'YES' : 'NO' }} wins</span>
            <span class="font-semibold tabular text-yes">{{ money(potential.ret) }}</span>
          </div>
          <div class="flex justify-between">
            <span class="text-mist">Potential profit</span>
            <span class="font-semibold tabular text-yes">
              {{ money(potential.profit) }} <span class="text-mist-dim">({{ potential.pct.toFixed(0) }}%)</span>
            </span>
          </div>
        </template>
        <p v-if="estimate && otype === 'market' && estimate.fillable < (size ?? 0)" class="text-xs text-brand-gold pt-1 border-t border-ink-700">
          Only {{ Math.floor(estimate.fillable) }} shares of liquidity at current depth.
        </p>
      </div>

      <button class="w-full" :class="btnClass" :disabled="busy || market.status !== 'active'" @click="place">
        <span v-if="busy" class="h-4 w-4 border-2 rounded-full animate-spin"
          :class="isYes ? 'border-ink-950/40 border-t-ink-950' : 'border-white/30 border-t-white'" aria-hidden="true"></span>
        <span v-if="market.status !== 'active'">Market closed</span>
        <span v-else>
          {{ side === 'buy' ? 'Buy' : 'Sell' }} {{ outcome.toUpperCase() }}
          <template v-if="size"> · {{ Math.floor(size) }} shares</template>
        </span>
      </button>

      <p v-if="!isAuthed" class="text-xs text-center text-mist-dim">
        Sign in or start a demo account to trade
      </p>
    </div>

    <!-- redeem -->
    <div v-if="market.status === 'resolved' && redeemable" class="mt-4 pt-4 border-t border-ink-600">
      <button class="btn bg-brand-gold text-ink-950 hover:brightness-110 w-full font-bold" :disabled="redeemBusy" @click="redeem">
        Redeem winnings
      </button>
    </div>
  </div>
</template>
