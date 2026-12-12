<script setup>
import { onBeforeUnmount, ref } from 'vue'

const props = defineProps({
  source: { type: Object, required: true },
})
const message = ref('')
const excerpt = ref(null)
let pending

async function load(event) {
  if (!event.currentTarget.open || pending || excerpt.value) return
  const { source_id, chunk_id } = props.source
  const controller = new AbortController()
  pending = controller
  message.value = '正在读取出处…'
  try {
    const sourceId = encodeURIComponent(source_id)
    const chunkId = encodeURIComponent(chunk_id)
    const response = await fetch('/api/v1/sources/' + sourceId + '/chunks/' + chunkId, {
      signal: controller.signal,
    })
    if (controller.signal.aborted) return
    if (response.status === 410) {
      message.value = '该资料片段已撤回。'
      return
    }
    if (!response.ok) throw new Error('Source lookup failed')
    const { data } = await response.json()
    if (controller.signal.aborted) return
    excerpt.value = data.excerpt
    message.value = ''
  } catch {
    if (!controller.signal.aborted) message.value = '暂时无法读取片段。'
  } finally {
    pending = null
  }
}

onBeforeUnmount(() => pending?.abort())
</script>

<template>
  <details @toggle="load">
    <summary>查看片段</summary>
    <p v-if="message" role="status">{{ message }}</p>
    <blockquote v-if="excerpt">{{ excerpt }}</blockquote>
  </details>
</template>

<style scoped>
summary { cursor: pointer; }
blockquote { margin: 0.25rem 0; padding-left: 0.75rem; border-left: 2px solid #a4b9a9; }
</style>
