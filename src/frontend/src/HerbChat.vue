<script setup>
import { computed, onMounted, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import SourceLinks from './SourceLinks.vue'
import KnowledgeLink from './KnowledgeLink.vue'
import { usageNotice } from './usageNotice.js'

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
const transcript = ref(null)
const submitted = ref('')
const viewportHeight = ref('')
const viewport = window.visualViewport
function fitKeyboard() {
  viewportHeight.value = viewport && viewport.height < window.innerHeight ? Math.floor(viewport.height) + 'px' : ''
}
onMounted(() => viewport?.addEventListener('resize', fitKeyboard))
watch([() => turns.value.length, submitted, feedback], () => {
  if (transcript.value) transcript.value.scrollTop = transcript.value.scrollHeight
}, { flush: 'post' })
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
  submitted.value = text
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
    submitted.value = ''
  }
}

onBeforeUnmount(() => {
  searchController?.abort()
  viewport?.removeEventListener('resize', fitKeyboard)
})
</script>

<template>
  <main class="b-page chat" :style="viewportHeight ? { height: viewportHeight } : undefined">
    <header class="b-heading">
      <nav class="b-actions">
      <RouterLink to="/">返回首页</RouterLink>
      <RouterLink :to="{ name: 'herb-directory' }">本草阁</RouterLink>
      <RouterLink :to="{ name: 'herb-card', params: { herbId: session?.active_herb_id || 'demo_mint' } }">药材知识卡</RouterLink>
      </nav>
      <h1>古籍问答</h1>
    </header>
    <details class="b-panel context">
      <summary>当前药材 · {{ activeName || '未选择' }}</summary>
      <div class="row">

        <button v-if="activeName || turns.length" type="button" :disabled="changing" @click="change(null)">{{ activeName ? '清除药材' : '清除追问上下文' }}</button>
        <button v-if="!activeName && suggestion" type="button" :disabled="changing" @click="chooseSuggestion">选择知识卡中的药材</button>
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
    </details>
    <section ref="transcript" class="turns" aria-label="对话" role="log" tabindex="0">
      <article v-for="turn in turns" :key="turn.key">
        <p class="question">{{ turn.question }}</p>
        <div class="answer b-panel">
        <small v-if="turn.subject">{{ turn.subject }}</small>
        <p class="answer-text">{{ turn.result.answer.endsWith(usageNotice) ? turn.result.answer.slice(0, -usageNotice.length).trimEnd() : turn.result.answer }}</p>
        <div v-if="turn.result.related_formula_ids?.length">
          <h3>关联方剂</h3>
          <ul>
            <li v-for="id in turn.result.related_formula_ids" :key="id">
              <KnowledgeLink kind="formula" :id="id" />
            </li>
          </ul>
        </div>
        <div v-if="turn.result.citations.length">
          <h3>引用</h3>
          <SourceLinks :sources="turn.result.citations" />
        </div>
        </div>
      </article>
      <template v-if="submitted">
        <p class="question">{{ submitted }}</p>
        <p class="answer b-panel" role="status">正在检索资料…</p>
      </template>
    </section>
    <form class="compose b-panel" @submit.prevent="ask">
      <p class="b-muted usage">{{ usageNotice }}</p>
      <label for="chat-question">你的问题</label>
      <textarea id="chat-question" v-model="question" maxlength="1000" rows="2" :disabled="sending" placeholder="例如：桂枝的性味与归经是什么？"></textarea>
      <div class="row">
        <p v-if="feedback" role="alert">{{ feedback }}</p>
        <button type="submit" :disabled="sending || changing || !question.trim()">{{ feedback ? '重试发送' : '发送' }}</button>
      </div>
    </form>
  </main>
</template>

<style scoped>
.chat { max-width: 52rem; height: 100dvh; min-height: 0; display: flex; flex-direction: column; gap: .5rem; padding-bottom: max(.45rem, env(safe-area-inset-bottom)); overflow: hidden; }
.b-heading { margin: 0; padding-bottom: .25rem; }
.b-heading h1 { margin: .1rem 0; }
.b-actions a { min-height: 36px; }
.context { flex: none; padding-block: .35rem; max-height: 31dvh; overflow: auto; }
.context summary { cursor: pointer; min-height: 44px; line-height: 44px; }
.turns { flex: 1; min-height: 0; overflow-y: auto; overscroll-behavior: contain; padding: .25rem .2rem; scroll-padding-block: 1rem; }
.question, .answer { width: fit-content; max-width: min(94%, 42rem); box-sizing: border-box; margin-block: .35rem .7rem; }
.question { margin-inline-start: auto; border-radius: .75rem .75rem .15rem .75rem; padding: .6rem .8rem; background: var(--b-green); color: white; white-space: pre-wrap; }
.answer { border-radius: .75rem .75rem .75rem .15rem; }
.answer-text { margin: 0; white-space: pre-wrap; }
.answer h3 { font-size: .9rem; margin-bottom: .25rem; }
.compose { flex: none; padding: .5rem .75rem; }
.usage { margin: 0; }
label { display: block; font-weight: 600; }
.row { display: flex; gap: .5rem; align-items: center; flex-wrap: wrap; }
.row input { flex: 1; }
.compose .row { justify-content: flex-end; }
.compose textarea { width: 100%; resize: vertical; max-height: 25dvh; }
.compose [role=alert] { flex: 1; margin: 0; }

</style>
