<script>
const resolved = new Map()
const pending = new Map()

function lookup(kind, id) {
  const key = kind + ':' + id
  if (resolved.has(key)) return Promise.resolve(resolved.get(key))
  if (!pending.has(key)) {
    const path = kind === 'formula' ? 'formulas' : 'herbs'
    pending.set(key, fetch('/api/v1/' + path + '/' + encodeURIComponent(id))
      .then(async response => {
        if (!response.ok) return null
        const { data } = await response.json()
        if (data?.name) resolved.set(key, data)
        return data
      }).catch(() => null).finally(() => pending.delete(key)))
  }
  return pending.get(key)
}
</script>

<script setup>
import { computed, ref, watch } from 'vue'
import SourceLinks from './SourceLinks.vue'

const props = defineProps({
  id: { type: String, required: true },
  kind: { type: String, default: 'herb' },
  showSource: Boolean,
})
const data = ref(null)
const loading = ref(false)
const href = computed(() => props.kind === 'formula'
  ? { name: 'formula-detail', params: { formulaId: props.id } }
  : { name: 'herb-card', params: { herbId: props.id } })

watch(() => [props.kind, props.id], async ([kind, id], _, onCleanup) => {
  let current = true
  onCleanup(() => { current = false })
  data.value = null
  loading.value = true
  const item = await lookup(kind, id)
  if (current) {
    data.value = item
    loading.value = false
  }
}, { immediate: true })
</script>

<template>
  <RouterLink v-if="data?.name" :to="href">{{ data.name }}</RouterLink>
  <span v-else>{{ loading ? '正在读取名称…' : kind === 'formula' ? '方剂名称暂无资料' : '药材名称暂无资料' }}</span>
  <SourceLinks v-if="showSource && data?.source" :sources="[data.source]" />
</template>
