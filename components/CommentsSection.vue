<script setup lang="ts">
const props = defineProps<{ slug: string }>()

const { api } = useApi()
const { isAuthed, authModal, user } = useAuth()
const toast = useToast()
const { timeAgo } = useFormat()

interface CommentRow { id: number; user: string; body: string; created_at: string }
const comments = ref<CommentRow[]>([])
const loading = ref(true)
const body = ref('')
const busy = ref(false)

async function load() {
  try {
    const res = await api<{ comments: CommentRow[] }>(`/markets/${props.slug}/comments`)
    comments.value = res.comments
  } catch {}
  loading.value = false
}

async function post() {
  if (!isAuthed.value) {
    authModal.value = true
    return
  }
  if (!body.value.trim()) return
  busy.value = true
  try {
    await api(`/markets/${props.slug}/comments`, { method: 'POST', body: { body: body.value.trim() } })
    body.value = ''
    await load()
  } catch (e: any) {
    toast.error(e?.data?.detail || 'Could not post comment')
  } finally {
    busy.value = false
  }
}

onMounted(load)
</script>

<template>
  <div>
    <form class="flex gap-2 mb-5" @submit.prevent="post">
      <div class="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-arc to-arc-violet text-sm font-extrabold text-ink-950">
        {{ isAuthed && user ? user.username.slice(0, 1).toUpperCase() : '?' }}
      </div>
      <input
        v-model="body"
        class="input flex-1"
        :placeholder="isAuthed ? 'Share your analysis...' : 'Sign in to join the conversation'"
        maxlength="800"
        :aria-label="'Write a comment'"
      />
      <button type="submit" class="btn-primary !px-5" :disabled="busy || !body.trim()">Post</button>
    </form>

    <div v-if="loading" class="space-y-4">
      <div v-for="i in 3" :key="i" class="flex gap-3">
        <div class="skeleton h-9 w-9 rounded-full" />
        <div class="flex-1 space-y-2">
          <div class="skeleton h-3 w-32" />
          <div class="skeleton h-3 w-full" />
        </div>
      </div>
    </div>

    <div v-else-if="comments.length === 0" class="text-sm text-mist-dim py-6 text-center">
      No comments yet. Be the first to share a take.
    </div>

    <ul v-else class="space-y-4">
      <li v-for="c in comments" :key="c.id" class="flex gap-3">
        <span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-ink-700 text-sm font-bold text-paper">
          {{ c.user.slice(0, 1).toUpperCase() }}
        </span>
        <div class="min-w-0 flex-1">
          <p class="text-sm">
            <span class="font-bold">{{ c.user }}</span>
            <span class="text-mist-dim text-xs ml-2">{{ timeAgo(c.created_at) }}</span>
          </p>
          <p class="text-sm text-paper-dim mt-0.5 leading-relaxed break-words">{{ c.body }}</p>
        </div>
      </li>
    </ul>
  </div>
</template>
