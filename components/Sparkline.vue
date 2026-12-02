<script setup lang="ts">
const props = defineProps<{
  points: [number, number][]
  color?: string
  width?: number
  height?: number
}>()

const W = computed(() => props.width ?? 120)
const H = computed(() => props.height ?? 36)

const path = computed(() => {
  const pts = props.points
  if (!pts || pts.length < 2) return null
  const values = pts.map((p) => p[1])
  const min = Math.min(...values)
  const max = Math.max(...values)
  const range = max - min || 0.04
  const xs = pts.map((_, i) => (i / (pts.length - 1)) * W.value)
  const ys = values.map((v) => 2 + (1 - (v - min) / range) * (H.value - 4))
  const line = xs.map((x, i) => `${i === 0 ? 'M' : 'L'}${x.toFixed(1)},${ys[i].toFixed(1)}`).join(' ')
  const area = `${line} L${W.value},${H.value} L0,${H.value} Z`
  return { line, area }
})

const up = computed(() => {
  const pts = props.points
  if (!pts || pts.length < 2) return true
  return pts[pts.length - 1][1] >= pts[0][1]
})

const stroke = computed(() => props.color ?? (up.value ? '#22c55e' : '#ef4444'))
const gid = `spark-${Math.random().toString(36).slice(2, 9)}`
</script>

<template>
  <svg :width="W" :height="H" :viewBox="`0 0 ${W} ${H}`" class="overflow-visible" aria-hidden="true">
    <defs>
      <linearGradient :id="gid" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" :stop-color="stroke" stop-opacity="0.28" />
        <stop offset="100%" :stop-color="stroke" stop-opacity="0" />
      </linearGradient>
    </defs>
    <path v-if="path" :d="path.area" :fill="`url(#${gid})`" />
    <path v-if="path" :d="path.line" fill="none" :stroke="stroke" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" />
  </svg>
</template>
