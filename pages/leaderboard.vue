<script setup lang="ts">
const { api } = useApi()
const { money, compact, signed } = useFormat()

interface Row {
  rank: number; username: string; wallet: string; profit: number; realized: number
  volume: number; positions: number; portfolio_value: number
}

const rows = ref<Row[]>([])
const loading = ref(true)

onMounted(async () => {
  try {
    const res = await api<{ leaderboard: Row[] }>('/leaderboard')
    rows.value = res.leaderboard
  } catch {}
  loading.value = false
})

useHead({ title: 'Leaderboard — arcmarket' })
</script>

<template>
  <div class="mx-auto max-w-5xl px-4 sm:px-6 py-6">
    <h1 class="text-2xl font-extrabold tracking-tight mb-1">Leaderboard</h1>
    <p class="text-sm text-mist mb-6">Ranked by profit: realized gains plus unrealized position value.</p>

    <div v-if="loading" class="panel p-4 space-y-3">
      <div v-for="i in 10" :key="i" class="skeleton h-12 w-full" />
    </div>

    <div v-else class="panel overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full text-sm">
          <thead>
            <tr class="text-left text-xs text-mist-dim uppercase tracking-wider border-b border-ink-600">
              <th class="px-4 py-3 font-semibold w-14">Rank</th>
              <th class="px-4 py-3 font-semibold">Trader</th>
              <th class="px-4 py-3 font-semibold text-right">Profit</th>
              <th class="px-4 py-3 font-semibold text-right">Volume</th>
              <th class="px-4 py-3 font-semibold text-right">Positions</th>
              <th class="px-4 py-3 font-semibold text-right">Net worth</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in rows" :key="r.username"
              class="border-b border-ink-700 hover:bg-ink-800/60 transition"
              :class="{ 'bg-brand-gold/5': r.rank === 1 }">
              <td class="px-4 py-3">
                <span v-if="r.rank === 1" class="inline-flex h-7 w-7 items-center justify-center rounded-full bg-brand-gold text-ink-950 font-extrabold text-xs">1</span>
                <span v-else-if="r.rank === 2" class="inline-flex h-7 w-7 items-center justify-center rounded-full bg-[#c0c8d4] text-ink-950 font-extrabold text-xs">2</span>
                <span v-else-if="r.rank === 3" class="inline-flex h-7 w-7 items-center justify-center rounded-full bg-[#b08d57] text-ink-950 font-extrabold text-xs">3</span>
                <span v-else class="text-mist-dim font-bold pl-2 tabular">{{ r.rank }}</span>
              </td>
              <td class="px-4 py-3">
                <p class="font-bold">{{ r.username }}</p>
                <p class="text-xs text-mist-dim font-mono">{{ r.wallet.slice(0, 10) }}...{{ r.wallet.slice(-6) }}</p>
              </td>
              <td class="px-4 py-3 text-right tabular font-extrabold" :class="r.profit >= 0 ? 'text-yes' : 'text-no'">
                {{ signed(r.profit) }}
              </td>
              <td class="px-4 py-3 text-right tabular text-mist">{{ compact(r.volume) }}</td>
              <td class="px-4 py-3 text-right tabular text-mist">{{ r.positions }}</td>
              <td class="px-4 py-3 text-right tabular">{{ compact(r.portfolio_value) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>
