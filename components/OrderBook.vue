<script setup lang="ts">
const props = defineProps<{
  book: { asks: [number, number][]; bids: [number, number][] }
  outcome: 'yes' | 'no'
  maxRows?: number
}>()

const { centsPrecise, compact } = useFormat()
const rows = computed(() => props.maxRows ?? 8)

const maxTotal = computed(() => {
  const asks = props.book.asks.slice(0, rows.value)
  const bids = props.book.bids.slice(0, rows.value)
  let acc = 0
  const askAcc = asks.map(([p, s]) => (acc += s * p, acc))
  acc = 0
  const bidAcc = bids.map(([p, s]) => (acc += s * p, acc))
  const m = Math.max(askAcc.at(-1) ?? 0, bidAcc.at(-1) ?? 0, 1)
  return { askAcc, bidAcc, m }
})

const askRows = computed(() =>
  props.book.asks.slice(0, rows.value).map(([p, s], i) => ({
    price: p, shares: s, total: maxTotal.value.askAcc[i], w: (maxTotal.value.askAcc[i] / maxTotal.value.m) * 100,
  })).reverse()
)
const bidRows = computed(() =>
  props.book.bids.slice(0, rows.value).map(([p, s], i) => ({
    price: p, shares: s, total: maxTotal.value.bidAcc[i], w: (maxTotal.value.bidAcc[i] / maxTotal.value.m) * 100,
  }))
)

const spread = computed(() => {
  const a = props.book.asks[0]?.[0]
  const b = props.book.bids[0]?.[0]
  if (a == null || b == null) return '—'
  return `${Math.round((a - b) * 100)}¢`
})
</script>

<template>
  <div>
    <div class="flex items-center justify-between text-xs text-mist-dim mb-1.5 px-1">
      <span>Price</span><span>Shares</span><span>Total</span>
    </div>

    <div class="space-y-0.5">
      <div v-for="(r, i) in askRows" :key="'a' + i"
        class="relative flex items-center justify-between rounded-md px-2 py-1 text-sm tabular overflow-hidden">
        <div class="absolute inset-y-0 right-0 bg-no/15" :style="{ width: r.w + '%' }" aria-hidden="true"></div>
        <span class="relative text-no font-semibold">{{ centsPrecise(r.price) }}</span>
        <span class="relative text-paper-dim">{{ r.shares.toLocaleString('en-US', { maximumFractionDigits: 0 }) }}</span>
        <span class="relative text-mist-dim">{{ compact(r.total) }}</span>
      </div>
    </div>

    <div class="flex items-center justify-between px-2 py-2 my-1.5 rounded-lg bg-ink-900 border border-ink-600 text-xs">
      <span class="text-mist-dim">Spread</span>
      <span class="font-bold text-paper tabular">{{ spread }}</span>
    </div>

    <div class="space-y-0.5">
      <div v-for="(r, i) in bidRows" :key="'b' + i"
        class="relative flex items-center justify-between rounded-md px-2 py-1 text-sm tabular overflow-hidden">
        <div class="absolute inset-y-0 right-0 bg-yes/15" :style="{ width: r.w + '%' }" aria-hidden="true"></div>
        <span class="relative text-yes font-semibold">{{ centsPrecise(r.price) }}</span>
        <span class="relative text-paper-dim">{{ r.shares.toLocaleString('en-US', { maximumFractionDigits: 0 }) }}</span>
        <span class="relative text-mist-dim">{{ compact(r.total) }}</span>
      </div>
    </div>
  </div>
</template>
