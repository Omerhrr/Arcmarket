<script setup lang="ts">
const props = defineProps<{
  points: [number, number][]
  height?: number
  loading?: boolean
}>()

const H = computed(() => props.height ?? 320)
const wrap = ref<HTMLElement | null>(null)
const wrapW = ref(760)
const hover = ref<number | null>(null)

let ro: ResizeObserver | null = null
onMounted(() => {
  if (wrap.value) {
    ro = new ResizeObserver((entries) => {
      wrapW.value = Math.max(entries[0].contentRect.width, 280)
    })
    ro.observe(wrap.value)
  }
})
onBeforeUnmount(() => ro?.disconnect())

const PAD_L = 46
const PAD_R = 12
const PAD_T = 14
const PAD_B = 26

const W = computed(() => wrapW.value)
const innerW = computed(() => W.value - PAD_L - PAD_R)
const innerH = computed(() => H.value - PAD_T - PAD_B)

const bounds = computed(() => {
  const pts = props.points
  if (!pts || pts.length < 2) return null
  const values = pts.map((p) => p[1])
  let min = Math.min(...values)
  let max = Math.max(...values)
  const pad = (max - min) * 0.12 || 0.03
  min = Math.max(0, min - pad)
  max = Math.min(1, max + pad)
  if (max - min < 0.04) { min = Math.max(0, min - 0.02); max = Math.min(1, max + 0.02) }
  const t0 = pts[0][0]
  const t1 = pts[pts.length - 1][0]
  return { min, max, t0, t1 }
})

const xOf = (ts: number) => {
  const b = bounds.value!
  const r = (ts - b.t0) / Math.max(b.t1 - b.t0, 1)
  return PAD_L + r * innerW.value
}
const yOf = (v: number) => {
  const b = bounds.value!
  const r = (v - b.min) / (b.max - b.min)
  return PAD_T + (1 - r) * innerH.value
}

const linePath = computed(() => {
  const b = bounds.value
  if (!b) return ''
  return props.points.map((p, i) => `${i === 0 ? 'M' : 'L'}${xOf(p[0]).toFixed(1)},${yOf(p[1]).toFixed(1)}`).join(' ')
})
const areaPath = computed(() => {
  if (!linePath.value) return ''
  const last = props.points[props.points.length - 1]
  return `${linePath.value} L${xOf(last[0]).toFixed(1)},${H.value - PAD_B} L${PAD_L},${H.value - PAD_B} Z`
})

const up = computed(() => {
  const pts = props.points
  if (!pts || pts.length < 2) return true
  return pts[pts.length - 1][1] >= pts[0][1]
})
const stroke = computed(() => (up.value ? '#22c55e' : '#ef4444'))

const yTicks = computed(() => {
  const b = bounds.value
  if (!b) return []
  const out = []
  for (let i = 0; i <= 4; i++) {
    const v = b.min + ((b.max - b.min) * i) / 4
    out.push({ v, y: yOf(v) })
  }
  return out
})

const xTicks = computed(() => {
  const b = bounds.value
  if (!b) return []
  const out = []
  for (let i = 0; i <= 4; i++) {
    const ts = b.t0 + ((b.t1 - b.t0) * i) / 4
    const d = new Date(ts)
    const label = d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
    out.push({ x: xOf(ts), label })
  }
  return out
})

const hoverPoint = computed(() => {
  if (hover.value === null || !bounds.value) return null
  const pts = props.points
  let best: [number, number] | null = null
  let bestD = Infinity
  for (const p of pts) {
    const d = Math.abs(p[0] - hover.value)
    if (d < bestD) { bestD = d; best = p }
  }
  return best
})

const fmtTs = (ts: number) =>
  new Date(ts).toLocaleString('en-US', { month: 'short', day: 'numeric', hour: 'numeric' })

function onMove(e: MouseEvent) {
  if (!bounds.value || !wrap.value) return
  const rect = wrap.value.getBoundingClientRect()
  const px = e.clientX - rect.left
  const b = bounds.value
  const r = Math.min(Math.max((px - PAD_L) / innerW.value, 0), 1)
  hover.value = b.t0 + r * (b.t1 - b.t0)
}
</script>

<template>
  <div ref="wrap" class="relative select-none" @mousemove="onMove" @mouseleave="hover = null">
    <div v-if="loading || !bounds" class="skeleton w-full" :style="{ height: H + 'px' }" />
    <svg v-else :width="W" :height="H" :viewBox="`0 0 ${W} ${H}`" class="block" aria-label="Price history chart" role="img">
      <defs>
        <linearGradient id="chartFill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" :stop-color="stroke" stop-opacity="0.22" />
          <stop offset="100%" :stop-color="stroke" stop-opacity="0" />
        </linearGradient>
      </defs>

      <g v-for="t in yTicks" :key="'y' + t.v">
        <line :x1="PAD_L" :x2="W - PAD_R" :y1="t.y" :y2="t.y" stroke="#1c2431" stroke-width="1" />
        <text :x="PAD_L - 8" :y="t.y + 4" text-anchor="end" class="fill-[#64748b]" font-size="11" font-family="Inter, sans-serif">
          {{ Math.round(t.v * 100) }}¢
        </text>
      </g>

      <g v-for="t in xTicks" :key="'x' + t.x">
        <text :x="t.x" :y="H - 8" text-anchor="middle" class="fill-[#64748b]" font-size="11" font-family="Inter, sans-serif">{{ t.label }}</text>
      </g>

      <path :d="areaPath" fill="url(#chartFill)" />
      <path :d="linePath" fill="none" :stroke="stroke" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" />

      <template v-if="hoverPoint">
        <line :x1="xOf(hoverPoint[0])" :x2="xOf(hoverPoint[0])" :y1="PAD_T" :y2="H - PAD_B" stroke="#2e3a4d" stroke-dasharray="4 4" />
        <circle :cx="xOf(hoverPoint[0])" :cy="yOf(hoverPoint[1])" r="4.5" :fill="stroke" stroke="#0d1117" stroke-width="2" />
      </template>
    </svg>

    <div
      v-if="hoverPoint"
      class="absolute top-2 panel !rounded-lg px-3 py-2 text-xs pointer-events-none"
      :style="{ left: Math.min(Math.max(xOf(hoverPoint[0]) - 70, 4), W - 150) + 'px' }"
    >
      <p class="text-mist-dim mb-0.5">{{ fmtTs(hoverPoint[0]) }}</p>
      <p class="font-bold tabular" :class="hoverPoint[1] >= 0.5 ? 'text-yes' : 'text-no'">
        YES {{ Math.round(hoverPoint[1] * 100) }}¢
      </p>
    </div>
  </div>
</template>
