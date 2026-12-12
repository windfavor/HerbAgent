<script setup>
import { onBeforeUnmount, ref } from 'vue'

const query = ref('')
const state = ref('idle')
const matches = ref([])
let pending

async function search() {
  pending?.abort()
  matches.value = []
  const q = query.value.trim()
  if (!q) {
    state.value = 'idle'
    return
  }
  const controller = new AbortController()
  pending = controller
  state.value = 'loading'
  try {
    const params = new URLSearchParams({ q })
    const response = await fetch('/api/v1/herbs?' + params, { signal: controller.signal })
    if (!response.ok) throw new Error('Herb lookup failed')
    const { data } = await response.json()
    if (controller.signal.aborted) return
    matches.value = data.items
    state.value = data.status
  } catch {
    if (!controller.signal.aborted) state.value = 'error'
  }
}

function clear() {
  pending?.abort()
  matches.value = []
  state.value = 'idle'
}

onBeforeUnmount(clear)
</script>

<template>
  <div class="lookup">
    <form role="search" @submit.prevent="search">
      <label for="herb-search">按名称或别名查药材</label>
      <div class="controls">
        <input id="herb-search" v-model="query" type="search" placeholder="例如桂枝或麻黃" @input="clear" />
        <button type="submit" :disabled="!query.trim()">查询</button>
      </div>
    </form>
    <p v-if="state === 'loading'" role="status">正在查找…</p>
    <p v-else-if="state === 'no_match'" role="status">没有匹配的药材</p>
    <p v-else-if="state === 'error'" role="alert">查询失败，请重试。</p>
    <p v-else-if="state === 'ambiguous'" role="status">这个名称有多个匹配项，请选择一味药材。</p>
    <ul v-if="matches.length">
      <li v-for="item in matches" :key="item.herb_id">
        <slot name="result" :item="item" :clear="clear">
          <RouterLink :to="{ name: 'herb-card', params: { herbId: item.herb_id } }" @click="clear">
            {{ item.name }}
            <small v-if="item.match_type === 'alias'">（匹配 {{ item.matched_name }}）</small>
          </RouterLink>
        </slot>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.lookup { padding-bottom: 1rem; border-bottom: 1px solid #d6e1d6; }
label { display: block; font-weight: 600; margin-bottom: 0.35rem; }
.controls { display: flex; gap: 0.5rem; }
input, button { font: inherit; padding: 0.5rem 0.65rem; border: 1px solid #a4b9a9; border-radius: 0.4rem; }
input { min-width: 0; flex: 1; }
button { color: white; background: #285a43; }
button:disabled { opacity: 0.65; }
</style>
