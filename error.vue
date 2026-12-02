<script setup lang="ts">
const props = defineProps({ error: Object })
const is404 = computed(() => props.error?.statusCode === 404)
</script>

<template>
  <div class="min-h-screen flex flex-col">
    <AppHeader />
    <main class="flex-1 flex items-center justify-center px-4 py-20">
      <div class="text-center max-w-md">
        <p class="text-7xl font-extrabold bg-gradient-to-r from-arc to-arc-violet bg-clip-text text-transparent mb-4">
          {{ is404 ? '404' : (error?.statusCode || '500') }}
        </p>
        <h1 class="text-xl font-extrabold mb-2">
          {{ is404 ? 'This market does not exist' : 'Something went wrong' }}
        </h1>
        <p class="text-sm text-mist mb-6">
          {{ is404 ? 'The market you are looking for may have been removed or never existed.' : 'Please try again in a moment.' }}
        </p>
        <button class="btn-primary" @click="clearError({ redirect: '/' })">Back to markets</button>
      </div>
    </main>
    <AppFooter />
    <ToastHost />
  </div>
</template>
