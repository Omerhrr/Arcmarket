<script setup lang="ts">
const { toasts, dismiss } = useToast()
</script>

<template>
  <div class="fixed bottom-4 right-4 z-[70] flex flex-col gap-2 w-[320px] max-w-[calc(100vw-2rem)]" aria-live="polite">
    <TransitionGroup name="toast">
      <div
        v-for="t in toasts"
        :key="t.id"
        class="panel !rounded-xl px-4 py-3 flex items-start gap-3 animate-fade-up"
        :class="{
          '!border-yes/50': t.kind === 'success',
          '!border-no/60': t.kind === 'error',
        }"
        role="status"
      >
        <span class="mt-0.5 h-2 w-2 shrink-0 rounded-full" :class="t.kind === 'success' ? 'bg-yes' : t.kind === 'error' ? 'bg-no' : 'bg-arc'" aria-hidden="true"></span>
        <p class="text-sm leading-snug flex-1">{{ t.text }}</p>
        <button class="text-mist-dim hover:text-paper" aria-label="Dismiss notification" @click="dismiss(t.id)">×</button>
      </div>
    </TransitionGroup>
  </div>
</template>

<style scoped>
.toast-enter-active, .toast-leave-active { transition: all .25s ease; }
.toast-enter-from, .toast-leave-to { opacity: 0; transform: translateY(8px); }
</style>
