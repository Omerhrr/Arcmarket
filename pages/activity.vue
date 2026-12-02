<script setup lang="ts">
import type { Trade } from '~/composables/useApi'

const { api } = useApi()
const { cents, compact, timeAgo } = useFormat()

const trades = ref<Trade[]>([])
const loading = ref(true)

async function load() {
  try {
    const res = await api<{ trades: Trade[] }>('/activity?limit=60')
    trades.value = res.trades
  } catch {}
  loading.value = false
}

onMounted(() => {
  load()
  const t = setInterval(load, 5000)
  onUnmounted(() => clearInterval(t))
})

useHead({ title: 'Activity — arcmarket' })
</script>

<template>
  <div class="mx-auto max-w-4xl px-4 sm:px-6 py-6">
    <div class="flex items-center gap-3 mb-6">
      <h1 class="text-2xl font-extrabold tracking-tight">Activity</h1>
      <span class="flex items-center gap-1.5 text-xs font-bold text-yes bg-yes/10 border border-yes/30 rounded-full px-2.5 py-1">
        <span class="h-1.5 w-1.5 rounded-full bg-yes animate-pulse-dot" aria-hidden="true"></span> LIVE
      </span>
    </div>

    <div v-if="loading" class="panel p-4 space-y-3">
      <div v-for="i in 8" :key="i" class="skeleton h-12 w-full" />
    </div>

    <div v-else class="panel overflow-hidden">
      <ul class="divide-y divide-ink-700">
        <li v-for="t in trades" :key="t.id" class="flex items-center gap-3 px-4 py-3 hover:bg-ink-800/60 transition">
          <span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-sm font-extrabold"
            :class="t.side === 'buy' ? 'bg-yes/15 text-yes' : 'bg-no/15 text-no'">
            {{ t.side === 'buy' ? 'B' : 'S' }}
          </span>
          <div class="min-w-0 flex-1">
            <p class="text-sm">
              <span class="font-bold">{{ t.taker }}</span>
              <span class="text-mist"> {{ t.side === 'buy' ? 'bought' : 'sold' }} </span>
              <span class="font-bold" :class="t.outcome === 'yes' ? 'text-yes' : 'text-no'">{{ t.outcome.toUpperCase() }}</span>
              <span class="text-mist tabular"> {{ Math.round(t.shares).toLocaleString() }} shares @ {{ cents(t.price) }}</span>
            </p>
            <NuxtLink :to="`/market/${t.market_slug}`" class="text-xs text-mist-dim hover:text-arc transition truncate block">
              {{ t.market_question }}
            </NuxtLink>
          </div>
          <div class="text-right shrink-0">
            <p class="text-sm font-bold tabular">{{ compact(t.notional) }}</p>
            <p class="text-xs text-mist-dim tabular">{{ timeAgo(t.created_at) }}</p>
          </div>
        </li>
        <li v-if="trades.length === 0" class="p-10 text-center text-mist">No trades yet — be the first.</li>
      </ul>
    </div>
  </div>
</template>
