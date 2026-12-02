<script setup lang="ts">
const { api } = useApi()
const { isAuthed, authModal } = useAuth()
const toast = useToast()

const question = ref('')
const description = ref('')
const rules = ref('')
const category = ref('Crypto')
const endDays = ref(30)
const resolutionSource = ref('')
const addLiquidity = ref<number | null>(null)
const busy = ref(false)
const createdSlug = ref<string | null>(null)

const categories = ['Politics', 'Crypto', 'Sports', 'AI & Tech', 'Culture', 'Economics']

const slugPreview = computed(() =>
  question.value.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 80) || 'your-market-slug'
)

const valid = computed(() => {
  return (
    question.value.trim().length >= 12 &&
    categories.includes(category.value) &&
    endDays.value >= 1 &&
    endDays.value <= 365 &&
    (addLiquidity.value ?? 0) >= 0
  )
})

async function submit() {
  if (!isAuthed.value) {
    authModal.value = true
    return
  }
  if (!valid.value) return
  busy.value = true
  try {
    const res = await api<{ market: { slug: string } }>('/markets', {
      method: 'POST',
      body: {
        question: question.value.trim(),
        description: description.value.trim(),
        rules: rules.value.trim(),
        category: category.value,
        end_days: endDays.value,
        resolution_source: resolutionSource.value.trim(),
        add_liquidity: addLiquidity.value ?? 0,
      },
    })
    toast.success('Market created and live for trading!')
    createdSlug.value = res.market.slug
  } catch (e: any) {
    toast.error(e?.data?.detail || 'Could not create market')
  } finally {
    busy.value = false
  }
}

useHead({ title: 'Create a market — arcmarket' })
</script>

<template>
  <div class="mx-auto max-w-3xl px-4 sm:px-6 py-6">
    <div v-if="createdSlug" class="panel p-10 text-center">
      <span class="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-yes/15 text-yes mb-4">
        <svg class="h-7 w-7" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.5" aria-hidden="true">
          <path stroke-linecap="round" stroke-linejoin="round" d="m5 13 4 4L19 7" />
        </svg>
      </span>
      <h1 class="text-2xl font-extrabold mb-2">Market is live</h1>
      <p class="text-sm text-mist mb-6">Traders can now buy YES and NO on your question.</p>
      <NuxtLink :to="`/market/${createdSlug}`" class="btn-primary">Open your market</NuxtLink>
    </div>

    <template v-else>
      <h1 class="text-2xl font-extrabold tracking-tight mb-1">Create a market</h1>
      <p class="text-sm text-mist mb-6">
        Ask a binary question the crowd can trade on. Markets open at 50¢ and resolve per your stated rules.
      </p>

      <form class="space-y-5" @submit.prevent="submit">
        <div class="panel p-5 space-y-5">
          <div>
            <label class="label" for="m-question">Question</label>
            <input id="m-question" v-model="question" class="input" maxlength="240"
              placeholder="Will Bitcoin close above $120,000 on March 1, 2027?" />
            <p class="text-xs text-mist-dim mt-1.5">
              Must be answerable YES or NO. {{ question.trim().length < 12 ? 'At least 12 characters.' : 'Looks good.' }}
            </p>
          </div>
          <div>
            <label class="label" for="m-desc">Description <span class="normal-case text-mist-dim">(optional)</span></label>
            <textarea id="m-desc" v-model="description" class="input min-h-[90px]" maxlength="2000"
              placeholder="Give traders the context they need to price this market." />
          </div>
          <div class="grid sm:grid-cols-2 gap-4">
            <div>
              <label class="label" for="m-cat">Category</label>
              <select id="m-cat" v-model="category" class="input">
                <option v-for="c in categories" :key="c" :value="c">{{ c }}</option>
              </select>
            </div>
            <div>
              <label class="label" for="m-days">Ends in (days)</label>
              <input id="m-days" v-model.number="endDays" type="number" min="1" max="365" class="input tabular" />
            </div>
          </div>
          <div>
            <label class="label" for="m-src">Resolution source <span class="normal-case text-mist-dim">(optional)</span></label>
            <input id="m-src" v-model="resolutionSource" class="input" maxlength="200"
              placeholder="e.g. CoinGecko, official league results, BLS reports" />
          </div>
          <div>
            <label class="label" for="m-rules">Resolution rules <span class="normal-case text-mist-dim">(optional)</span></label>
            <textarea id="m-rules" v-model="rules" class="input min-h-[70px]" maxlength="2000"
              placeholder="State exactly what counts as YES and NO to avoid disputes." />
          </div>
        </div>

        <div class="panel p-5">
          <label class="label" for="m-liq">Seed liquidity (USDC)</label>
          <div class="flex items-center gap-2">
            <input id="m-liq" v-model.number="addLiquidity" type="number" min="0" step="100" class="input tabular"
              placeholder="0" />
          </div>
          <p class="text-xs text-mist-dim mt-1.5">
            Optional. Every market starts with $2,000 of house liquidity; your deposit earns rewards like any LP position.
          </p>
        </div>

        <div class="panel p-4 text-sm text-mist flex items-center gap-2">
          <span class="text-mist-dim">Slug preview:</span>
          <code class="text-arc font-mono text-xs">/market/{{ slugPreview }}</code>
        </div>

        <button type="submit" class="btn-primary w-full text-base" :disabled="busy || !valid">
          <span v-if="busy" class="h-4 w-4 border-2 border-ink-950/40 border-t-ink-950 rounded-full animate-spin" aria-hidden="true"></span>
          {{ isAuthed ? 'Create market' : 'Sign in to create a market' }}
        </button>
      </form>
    </template>
  </div>
</template>
