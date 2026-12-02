<script setup lang="ts">
import type { MarketCard as Card } from '~/composables/useApi'

const { api } = useApi()
const { isAuthed, authModal } = useAuth()
const toast = useToast()
const { money, compact } = useFormat()

interface RewardsMarket {
  slug: string; question: string; category: string; icon: string; color: string
  liquidity: number; lp_shares: number; reward_rate: number; volume: number
}
interface MyLp {
  market_slug: string; market_question: string; lp_shares: number
  pool_share: number; rewards_accrued: number; daily_rate: number
}

const markets = ref<RewardsMarket[]>([])
const my = ref<MyLp[]>([])
const loading = ref(true)

async function load() {
  try {
    const res = await api<{ markets: RewardsMarket[]; my_positions: MyLp[] }>('/rewards')
    markets.value = res.markets
    my.value = res.my_positions
  } catch {}
  loading.value = false
}

onMounted(load)

async function claim(slug: string, question: string) {
  try {
    const res = await api<{ claimed: number }>(`/markets/${slug}/claim-rewards`, { method: 'POST' })
    if (res.claimed > 0) toast.success(`Claimed ${money(res.claimed)} from "${question.slice(0, 40)}..."`)
    else toast.info('Nothing to claim yet — rewards accrue every hour')
    load()
  } catch (e: any) {
    toast.error(e?.data?.detail || 'Claim failed')
  }
}

function goAdd(slug: string) {
  if (!isAuthed.value) {
    authModal.value = true
    return
  }
  navigateTo(`/market/${slug}`)
}

const totalDaily = computed(() => markets.value.reduce((a, m) => a + m.reward_rate, 0))
const totalPool = computed(() => markets.value.reduce((a, m) => a + m.liquidity, 0))
const myTotal = computed(() => my.value.reduce((a, p) => a + p.rewards_accrued, 0))
const myDaily = computed(() => my.value.reduce((a, p) => a + p.daily_rate, 0))

useHead({ title: 'Liquidity rewards — arcmarket' })
</script>

<template>
  <div class="mx-auto max-w-6xl px-4 sm:px-6 py-6">
    <h1 class="text-2xl font-extrabold tracking-tight mb-1">Liquidity rewards</h1>
    <p class="text-sm text-mist mb-6 max-w-2xl">
      Deposit USDC into any market's pool to earn daily arcmarket rewards, paid pro-rata to liquidity providers.
      Your deposit deepens the order book and can be withdrawn at any time.
    </p>

    <div class="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-8">
      <div class="panel p-4">
        <p class="text-xs text-mist-dim uppercase tracking-wider font-semibold mb-1">Daily emissions</p>
        <p class="text-2xl font-extrabold tabular text-arc">{{ compact(totalDaily) }}</p>
      </div>
      <div class="panel p-4">
        <p class="text-xs text-mist-dim uppercase tracking-wider font-semibold mb-1">Total pool</p>
        <p class="text-2xl font-extrabold tabular">{{ compact(totalPool) }}</p>
      </div>
      <div class="panel p-4">
        <p class="text-xs text-mist-dim uppercase tracking-wider font-semibold mb-1">Your accrued</p>
        <p class="text-2xl font-extrabold tabular text-brand-gold">{{ money(myTotal) }}</p>
      </div>
      <div class="panel p-4">
        <p class="text-xs text-mist-dim uppercase tracking-wider font-semibold mb-1">Your daily rate</p>
        <p class="text-2xl font-extrabold tabular">{{ money(myDaily) }}</p>
      </div>
    </div>

    <!-- my LP positions -->
    <section v-if="my.length" class="mb-8" aria-label="My liquidity positions">
      <h2 class="font-extrabold text-sm uppercase tracking-wider text-mist mb-3">My positions</h2>
      <div class="grid sm:grid-cols-2 gap-3">
        <div v-for="p in my" :key="p.market_slug" class="panel p-4">
          <NuxtLink :to="`/market/${p.market_slug}`" class="text-sm font-bold hover:text-arc transition line-clamp-1">
            {{ p.market_question }}
          </NuxtLink>
          <div class="flex items-center justify-between mt-3 text-sm tabular">
            <div>
              <p class="text-mist-dim text-xs">Stake</p>
              <p class="font-bold">{{ money(p.lp_shares) }}</p>
            </div>
            <div>
              <p class="text-mist-dim text-xs">Pool share</p>
              <p class="font-bold">{{ (p.pool_share * 100).toFixed(1) }}%</p>
            </div>
            <div>
              <p class="text-mist-dim text-xs">Daily</p>
              <p class="font-bold text-arc">{{ money(p.daily_rate) }}</p>
            </div>
            <div class="text-right">
              <p class="text-mist-dim text-xs">Accrued</p>
              <p class="font-bold text-brand-gold">{{ money(p.rewards_accrued) }}</p>
            </div>
          </div>
          <button class="btn-ghost w-full !min-h-0 !py-2 text-sm mt-3" @click="claim(p.market_slug, p.market_question)">
            Claim {{ money(p.rewards_accrued) }}
          </button>
        </div>
      </div>
    </section>

    <!-- markets -->
    <section aria-label="Markets with rewards">
      <h2 class="font-extrabold text-sm uppercase tracking-wider text-mist mb-3">All reward pools</h2>
      <div v-if="loading" class="panel p-4 space-y-3">
        <div v-for="i in 6" :key="i" class="skeleton h-14 w-full" />
      </div>
      <div v-else class="panel overflow-hidden">
        <div class="overflow-x-auto">
          <table class="w-full text-sm">
            <thead>
              <tr class="text-left text-xs text-mist-dim uppercase tracking-wider border-b border-ink-600">
                <th class="px-4 py-3 font-semibold">Market</th>
                <th class="px-4 py-3 font-semibold text-right">Pool</th>
                <th class="px-4 py-3 font-semibold text-right">Rewards / day</th>
                <th class="px-4 py-3 font-semibold text-right">APY est.</th>
                <th class="px-4 py-3 font-semibold text-right"></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="m in markets" :key="m.slug" class="border-b border-ink-700 hover:bg-ink-800/60 transition">
                <td class="px-4 py-3 max-w-[340px]">
                  <NuxtLink :to="`/market/${m.slug}`" class="flex items-center gap-2.5 group">
                    <span class="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg text-[9px] font-extrabold text-ink-950" :style="{ background: m.color }">{{ m.icon }}</span>
                    <span class="font-medium truncate group-hover:text-arc transition">{{ m.question }}</span>
                  </NuxtLink>
                </td>
                <td class="px-4 py-3 text-right tabular">{{ compact(m.liquidity) }}</td>
                <td class="px-4 py-3 text-right tabular text-arc font-bold">{{ compact(m.reward_rate) }}</td>
                <td class="px-4 py-3 text-right tabular text-mist">
                  {{ m.liquidity > 0 ? ((m.reward_rate * 365 / m.liquidity) * 100).toFixed(0) + '%' : '—' }}
                </td>
                <td class="px-4 py-3 text-right">
                  <button class="btn-primary !min-h-0 !py-1.5 !px-3 text-xs" @click="goAdd(m.slug)">Add liquidity</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>
  </div>
</template>
