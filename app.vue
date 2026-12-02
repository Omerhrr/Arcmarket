<script setup lang="ts">
const { restore, refreshMe, isAuthed } = useAuth()

onMounted(() => {
  restore()
  window.addEventListener('focus', () => {
    if (isAuthed.value) refreshMe()
  })
})
</script>

<template>
  <div class="min-h-screen flex flex-col">
    <AppHeader />
    <main class="flex-1">
      <NuxtPage />
    </main>
    <AppFooter />
    <AuthModal />
    <ToastHost />
  </div>
</template>
