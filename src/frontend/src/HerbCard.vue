<script setup>
import { ref, watch } from 'vue'

const props = defineProps({
  herbId: { type: String, required: true },
})

const herb = ref(null)
const status = ref('loading')

watch(() => props.herbId, async (id, _previousId, onCleanup) => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  herb.value = null
  status.value = 'loading'

  try {
    const response = await fetch(`/api/v1/herbs/${encodeURIComponent(id)}`, {
      signal: controller.signal,
    })
    if (controller.signal.aborted) return
    if (response.status === 404) {
      status.value = 'not-found'
      return
    }
    if (!response.ok) throw new Error(`HTTP ${response.status}`)

    const { data: card } = await response.json()
    if (controller.signal.aborted) return
    herb.value = card
    status.value = 'ready'
  } catch {
    if (!controller.signal.aborted) status.value = 'error'
  }
}, { immediate: true })
</script>

<template>
  <main class="card" aria-label="药材知识卡">
    <template v-if="status === 'ready'">
      <h1>{{ herb.name }}</h1>
      <p v-if="herb.graph_version === 'demo'" class="demo">联调样例</p>
      <h2>药材别名</h2>
      <p>{{ herb.aliases.join('、') || '暂无资料' }}</p>
    </template>
    <p v-else-if="status === 'loading'" role="status">正在加载药材资料…</p>
    <p v-else-if="status === 'not-found'" role="status">未找到该药材</p>
    <p v-else role="alert">请求失败，请稍后刷新重试。</p>
  </main>
</template>

<style>
body {
  margin: 0;
  background: #f1f5f1;
  color: #1d3026;
  font-family: system-ui, "Microsoft YaHei", sans-serif;
  line-height: 1.6;
}

.card {
  box-sizing: border-box;
  max-width: 36rem;
  margin: 3rem auto;
  width: calc(100% - 2rem);
  padding: 1.5rem;
  background: white;
  border: 1px solid #cbd9cb;
  border-radius: 0.75rem;
}

h1, h2, p {
  margin: 0;
}

h2 {
  margin-top: 1.5rem;
  font-size: 1rem;
}

.demo {
  color: #3a644a;
  font-size: 0.875rem;
}
</style>
