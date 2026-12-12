<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'

const items = ref([])
const state = ref('loading')
const query = ref('')
const visible = ref(24)
let pending

const matches = computed(() => {
  const term = query.value.normalize('NFKC').trim().toLowerCase()
  return items.value.filter(item => [item.name, ...item.aliases].some(
    name => name.normalize('NFKC').toLowerCase().includes(term),
  ))
})
watch(query, () => { visible.value = 24 })

async function load() {
  pending?.abort()
  const request = new AbortController()
  pending = request
  state.value = 'loading'
  try {
    const response = await fetch('/api/v1/knowledge-ui/herb-directory', { signal: request.signal })
    if (!response.ok) throw new Error('Directory unavailable')
    const { data } = await response.json()
    if (!request.signal.aborted) {
      items.value = data.items
      state.value = 'ready'
    }
  } catch {
    if (!request.signal.aborted) state.value = 'error'
  }
}
load()
onBeforeUnmount(() => pending?.abort())
</script>

<template>
  <main class="b-page directory">
    <header class="b-heading">
      <RouterLink to="/">返回首页</RouterLink>
      <h1>本草阁</h1>
    </header>
    <label for="directory-search">搜索药材名称或别名</label>
    <input id="directory-search" v-model="query" type="search" :disabled="state !== 'ready'" />
    <p v-if="state === 'loading'" role="status">正在载入药材目录…</p>
    <p v-else-if="state === 'error'" role="alert">目录暂不可用。 <button type="button" @click="load">重试</button></p>
    <template v-else>
      <p v-if="!matches.length" role="status">未找到匹配药材。</p>
      <template v-else>
        <p role="status">找到 {{ matches.length }} 味药材</p>
        <ul class="cabinet" aria-label="药材目录">
          <li v-for="item in matches.slice(0, visible)" :key="item.herb_id">
            <RouterLink :to="{ name: 'herb-card', params: { herbId: item.herb_id } }">
              <span>{{ item.name }}</span>
            </RouterLink>
          </li>
        </ul>
        <button v-if="matches.length > visible" type="button" @click="visible += 24">显示更多药材</button>
      </template>
    </template>
  </main>
</template>

<style scoped>
.directory label { display: block; }
.directory input { width: min(100%, 28rem); }
.cabinet {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 9rem), 1fr));
  gap: .65rem; padding: .75rem; margin-block: 1rem; border-radius: .65rem;
  background: var(--b-wood); list-style: none;
}
.cabinet a {
  display: grid; place-items: center; gap: .5rem; min-height: 6rem; padding: .75rem;
  text-decoration: none; background: linear-gradient(155deg, #887052, var(--b-wood));
  border: 1px solid #b99a72; border-radius: .4rem; color: var(--b-text);
  box-shadow: inset 0 0 0 3px #0002, 0 2px 3px #0003; transition: transform 180ms ease, filter 180ms ease;
}
.cabinet a:hover, .cabinet a:focus-visible { transform: translateY(-3px); filter: brightness(1.13); }
.cabinet span { background: var(--b-paper); padding: .12rem .65rem; border-radius: 2px; font-family: var(--b-serif); text-align: center; }
.cabinet a::after { content: ''; width: .82rem; height: .82rem; border: 2px solid #e5c781; border-radius: 50%; box-shadow: 0 2px 3px #0009; }
@media (max-width: 550px) { .cabinet { grid-template-columns: repeat(auto-fit, minmax(min(100%, 6rem), 1fr)); gap: .45rem; } }
@media (prefers-reduced-motion: reduce) { .cabinet a { transition: none; } }
</style>
