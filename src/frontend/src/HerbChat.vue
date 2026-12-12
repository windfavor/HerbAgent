<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'
import { useRoute } from 'vue-router'
import SourceLinks from './SourceLinks.vue'

const route = useRoute()
const suggestion = computed(() => typeof route.query.herb === 'string' ? route.query.herb : '')
const session = ref(null)
const activeName = ref('')
const lookup = ref('')
const lookupMessage = ref('')
const candidates = ref([])
const question = ref('')
const turns = ref([])
const feedback = ref('')
const sending = ref(false)
const changing = ref(false)
let opening
let searchController
let pendingTurn

async function fetchData(path, options) {
  const response = await fetch('/api/v1' + path, options)
  const payload = await response.json()
  if (!response.ok) {
    const error = new Error(payload.message || '请求失败，请重试。')
    error.code = payload.code
    throw error
  }
  return payload.data
}

async function ensureSession() {
  if (session.value && Date.parse(session.value.expires_at) > Date.now()) return session.value
  if (!opening) {
    opening = fetchData('/sessions', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}',
    }).then(data => {
      session.value = data
      activeName.value = ''
      turns.value = []
      pendingTurn = undefined
      return data
    }).finally(() => { opening = undefined })
  }
  return opening
}

function auth(current) {
  return { Authorization: 'Bearer ' + current.access_token, 'Content-Type': 'application/json' }
}

async function search() {
  searchController?.abort()
  candidates.value = []
  const q = lookup.value.trim()
  if (!q) return
  const controller = new AbortController()
  searchController = controller
  lookupMessage.value = '正在查询…'
  try {
    const data = await fetchData('/herbs?' + new URLSearchParams({ q }), { signal: controller.signal })
    if (controller.signal.aborted) return
    candidates.value = data.items
    lookupMessage.value = data.status === 'ambiguous' ? '请选择要查询的药材。'
      : data.status === 'no_match' ? '没有匹配的药材。' : ''
  } catch {
    if (!controller.signal.aborted) lookupMessage.value = '名称查询失败，请重试。'
  }
}

async function change(item) {
  changing.value = true
  feedback.value = ''
  try {
    const current = await ensureSession()
    const data = await fetchData('/sessions/' + encodeURIComponent(current.session_id) + '/context', {
      method: 'PATCH', headers: auth(current),
      body: JSON.stringify({
        herb_id: item?.herb_id ?? null, origin: item ? 'catalog' : 'clear',
        expected_revision: current.context_revision,
      }),
    })
    session.value = { ...current, ...data }
    activeName.value = item?.name ?? ''
    lookupMessage.value = ''
    candidates.value = []
    pendingTurn = undefined
  } catch (error) {
    feedback.value = error.code ? error.message : '暂时无法更改药材，请重试。'
    if (error.code === 'SESSION_INVALID') session.value = null
  } finally {
    changing.value = false
  }
}

async function chooseSuggestion() {
  feedback.value = ''
  try {
    const data = await fetchData('/herbs/' + encodeURIComponent(suggestion.value))
    await change(data)
  } catch {
    feedback.value = '无法载入该药材，请按名称查询。'
  }
}

async function ask() {
  const text = question.value.trim()
  if (!text || sending.value || changing.value) return
  feedback.value = ''
  sending.value = true
  try {
    const current = await ensureSession()
    const revision = current.context_revision
    const subject = activeName.value
    if (pendingTurn?.text !== text || pendingTurn?.revision !== revision) {
      pendingTurn = { text, revision, key: crypto.randomUUID() }
    }
    const result = await fetchData('/chat', {
      method: 'POST', headers: { ...auth(current), 'Idempotency-Key': pendingTurn.key },
      body: JSON.stringify({ session_id: current.session_id, question: text, context_revision: revision }),
    })
    if (session.value?.session_id !== current.session_id || session.value?.context_revision !== result.context_revision) return
    turns.value.push({ question: text, subject, result, key: pendingTurn.key })
    question.value = ''
    pendingTurn = undefined
  } catch (error) {
    if (error.code && error.code !== 'REQUEST_IN_PROGRESS') pendingTurn = undefined
    if (error.code === 'SESSION_INVALID') session.value = null
    feedback.value = error.code ? error.message : '连接中断，保持原问题后可重试。'
  } finally {
    sending.value = false
  }
}

onBeforeUnmount(() => searchController?.abort())
</script>

<template>
  <main class="chat">
    <header>
      <RouterLink :to="{ name: 'herb-card', params: { herbId: session?.active_herb_id || 'demo_mint' } }">药材知识卡</RouterLink>
      <h1>古籍问答</h1>
      <p>查询古籍和药材资料，答复附原文出处。</p>
    </header>
    <section class="context" aria-label="当前药材">
      <div class="row">
        <p><strong>当前药材</strong> {{ activeName || '未选择' }}</p>
        <button v-if="activeName" type="button" :disabled="changing" @click="change(null)">清除</button>
        <button v-else-if="suggestion" type="button" :disabled="changing" @click="chooseSuggestion">选择来源药材</button>
      </div>
      <form role="search" @submit.prevent="search">
        <label for="chat-herb">查找药材</label>
        <div class="row">
          <input id="chat-herb" v-model="lookup" placeholder="名称或别名" />
          <button type="submit" :disabled="!lookup.trim() || changing">查询</button>
        </div>
      </form>
      <p v-if="lookupMessage" role="status">{{ lookupMessage }}</p>
      <ul v-if="candidates.length">
        <li v-for="item in candidates" :key="item.herb_id">
          <button type="button" :disabled="changing" @click="change(item)">
            {{ item.name }}<small v-if="item.match_type === 'alias'">（{{ item.matched_name }}）</small>
          </button>
        </li>
      </ul>
    </section>
    <section class="turns" aria-label="对话">
      <article v-for="turn in turns" :key="turn.key">
        <small v-if="turn.subject">{{ turn.subject }}</small>
        <h2>{{ turn.question }}</h2>
        <p class="answer">{{ turn.result.answer }}</p>
        <div v-if="turn.result.related_formula_ids?.length">
          <h3>关联方剂</h3>
          <ul>
            <li v-for="id in turn.result.related_formula_ids" :key="id">
              <RouterLink :to="{ name: 'formula-detail', params: { formulaId: id } }">{{ id }}</RouterLink>
            </li>
          </ul>
        </div>
        <div v-if="turn.result.citations.length">
          <h3>引用</h3>
          <p v-for="citation in turn.result.citations" :key="citation.chunk_id">
            <strong>{{ citation.kind === 'classic_original' ? '古籍原文' : citation.kind === 'modern_commentary' ? '现代注解' : '现代参考' }}</strong>
            {{ citation.excerpt }}
          </p>
          <SourceLinks :sources="turn.result.citations" />
        </div>
      </article>
    </section>
    <form class="compose" @submit.prevent="ask">
      <label for="chat-question">你的问题</label>
      <textarea id="chat-question" v-model="question" maxlength="1000" rows="3" placeholder="例如：桂枝的性味与归经是什么？"></textarea>
      <div class="row">
        <p v-if="feedback" role="alert">{{ feedback }}</p>
        <p v-else-if="sending" role="status">正在检索资料…</p>
        <button type="submit" :disabled="sending || changing || !question.trim()">发送</button>
      </div>
    </form>
  </main>
</template>

<style scoped>
.chat { max-width: 44rem; margin: auto; padding: 1rem; color: #1d3026; font: 1rem/1.55 system-ui, sans-serif; }
h1 { margin: 0.25rem 0; } h2 { font-size: 1.05rem; margin: 0 0 0.5rem; }
h3 { font-size: 0.9rem; }
header, section, form, article { margin-bottom: 0.8rem; }
.context, article, .compose { border: 1px solid #cbd9cb; border-radius: 0.55rem; padding: 0.8rem; }
.row { display: flex; gap: 0.55rem; align-items: center; justify-content: space-between; flex-wrap: wrap; }
label { display: block; font-weight: 600; margin-bottom: 0.3rem; }
input, textarea, button { font: inherit; padding: 0.45rem; border: 1px solid #a4b9a9; border-radius: 0.35rem; }
input { min-width: 0; flex: 1; }
textarea { width: 100%; box-sizing: border-box; resize: vertical; }
button { background: #285a43; color: white; }
button:disabled { opacity: 0.55; }
.answer { white-space: pre-wrap; overflow-wrap: anywhere; }
a { color: #285a43; }
</style>
