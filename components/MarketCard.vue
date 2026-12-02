<script setup lang="ts">
import type { MarketCard as Card } from '~/composables/useApi'

const props = defineProps<{ market: Card }>()
const { cents, compact, timeLeft, signed } = useFormat()

const pct = computed(() => Math.round(props.market.yes_price * 100))
const isYesFav = computed(() => pct.value >= 50)
</script>

<template>
  <NuxtLink
    :to="`/market/${market.slug}`"
    class="panel panel-hover block p-4 group"
    :aria-label="`Open market: ${market.question}`"
  >
    <div class="flex items-start gap-3">
      <span
        class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl text-xs font-extrabold text-ink-950"
        :style="{ background: `linear-gradient(135deg, ${market.color}, ${market.color}88)` }"
      >
        {{ market.icon }}
      </span>
      <div class="min-w-0 flex-1">
        <div class="flex items-center gap-2 mb-1">
          <span class="text-[11px] font-semibold text-mist-dim uppercase tracking-wider">{{ market.category }}</span>
          <span v-if="market.status === 'resolved'"
            class="text-[10px] font-bold px-1.5 py-0.5 rounded bg-ink-700 text-brand-gold uppercase tracking-wide">
            Resolved {{ market.resolution?.toUpperCase() }}
          </span>
        </div>
        <h3 class="text-[15px] font-semibold leading-snug text-paper group-hover:text-white line-clamp-2">
          {{ market.question }}
        </h3>
      </div>
    </div>

    <div class="mt-3 flex items-end justify-between gap-2">
      <div>
        <div class="flex items-baseline gap-1.5">
          <span class="text-2xl font-extrabold tabular" :class="isYesFav ? 'text-yes' : 'text-no'">
            {{ cents(market.yes_price) }}
          </span>
          <span class="text-xs font-semibold text-mist-dim">YES</span>
          <span
            v-if="market.status === 'active' && market.change_24h !== 0"
            class="text-xs font-bold tabular"
            :class="market.change_24h > 0 ? 'text-yes' : 'text-no'"
          >
            {{ signed(market.change_24h * 100, (n: number) => n.toFixed(0) + '¢') }}
          </span>
        </div>
        <div class="mt-0.5 flex items-center gap-1 text-xs text-no/90">
          <span class="tabular">{{ cents(market.no_price) }}</span>
          <span>NO</span>
        </div>
      </div>
      <Sparkline :points="market.sparkline" :width="104" :height="40" />
    </div>

    <div class="mt-3 pt-3 border-t border-ink-600 flex items-center justify-between text-xs text-mist-dim">
      <span class="tabular">{{ compact(market.volume) }} Vol</span>
      <span class="tabular">{{ compact(market.liquidity) }} Liquidity</span>
      <span class="flex items-center gap-1">
        <svg v-if="market.status === 'active'" class="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" aria-hidden="true">
          <circle cx="12" cy="12" r="9" /><path stroke-linecap="round" d="M12 7v5l3 2" />
        </svg>
        {{ market.status === 'active' ? timeLeft(market.end_date) : 'Closed' }}
      </span>
    </div>
  </NuxtLink>
</template>
