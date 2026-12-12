<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import FormulaEvidence from './FormulaEvidence.vue'
import HerbLookup from './HerbLookup.vue'
import { usageNotice } from './usageNotice.js'

const route = useRoute()
const router = useRouter()
const data = ref(null)
const state = ref('idle')
const topic = ref('')
const selectedHerb = computed(() => typeof route.query.herb_id === 'string' ? route.query.herb_id : '')
const currentTopic = computed(() => typeof route.query.topic === 'string' ? route.query.topic : '')
const isRules = computed(() => route.name === 'association-rules')
const isDetail = computed(() => route.name === 'formula-detail')

function queryFor(item) {
  const query = {}
  if (item) query.herb_id = item
  if (topic.value.trim() && !isRules.value) query.topic = topic.value.trim()
  return query
}

watch([() => route.name, () => route.params.formulaId, selectedHerb, currentTopic], async (
  [, formulaId, herb, topicParam], _previous, onCleanup,
) => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  data.value = null
  topic.value = topicParam
  const params = new URLSearchParams()
  if (herb && !isDetail.value) params.set('herb_id', herb)
  if (topicParam && !isRules.value && !isDetail.value) params.set('topic', topicParam)
  const query = params.toString()
  if (!isRules.value && !isDetail.value && !query) {
    state.value = 'idle'
    return
  }
  state.value = 'loading'
  const path = isRules.value ? 'association-rules' : isDetail.value
    ? 'formulas/' + encodeURIComponent(formulaId) : 'formulas'
  try {
    const response = await fetch('/api/v1/' + path + (query ? '?' + query : ''), {
      signal: controller.signal,
    })
    const body = await response.json()
    if (controller.signal.aborted) return
    data.value = response.ok ? body.data : null
    state.value = response.ok ? 'ready' : response.status === 404 ? 'missing'
      : body.code === 'INSUFFICIENT_TRANSACTIONS' ? 'insufficient' : 'error'
  } catch {
    if (!controller.signal.aborted) state.value = 'error'
  }
}, { immediate: true })
</script>

<template>
  <main class="formulas">
    <nav aria-label="知识导航">
      <RouterLink :to="{ name: 'herb-card', params: { herbId: selectedHerb || 'demo_mint' } }">药材知识卡</RouterLink>
      <RouterLink :to="{ name: 'formulas', query: selectedHerb ? { herb_id: selectedHerb } : {} }">方剂查询</RouterLink>
      <RouterLink :to="{ name: 'association-rules', query: selectedHerb ? { herb_id: selectedHerb } : {} }">关联规则</RouterLink>
    </nav>
    <h1>{{ isRules ? '方剂样本关联规则' : isDetail ? data?.name || '方剂详情' : '既有方剂查询' }}</h1>
    <p>{{ data?.usage_notice || usageNotice }}</p>
    <template v-if="!isDetail">
      <HerbLookup>
        <template #result="{ item, clear }">
          <RouterLink :to="{ name: route.name, query: queryFor(item.herb_id) }" @click="clear">
            {{ item.name }}
          </RouterLink>
        </template>
      </HerbLookup>
      <p v-if="selectedHerb">
        已选药材 <RouterLink :to="{ name: 'herb-card', params: { herbId: selectedHerb } }">{{ selectedHerb }}</RouterLink>
        · <RouterLink :to="{ name: route.name, query: queryFor('') }">清除药材筛选</RouterLink>
      </p>
      <form v-if="!isRules" role="search" @submit.prevent="router.push({ name: 'formulas', query: queryFor(selectedHerb) })">
        <label for="formula-topic">规范主题名称</label>
        <div class="controls">
          <input id="formula-topic" v-model="topic" type="search" placeholder="例如温通经脉" />
          <button :disabled="!topic.trim() && !selectedHerb">查询</button>
        </div>
      </form>
      <p v-if="isRules">规则描述样本里的药材共现，不表示疗效或安全性。</p>
    </template>

    <p v-if="state === 'loading'" role="status">正在加载资料…</p>
    <p v-else-if="state === 'missing'" role="status">{{ isDetail ? '未找到该方剂' : '未找到该药材' }}</p>
    <p v-else-if="state === 'insufficient'" role="alert">有效方剂事务不足，无法提供规则。</p>
    <p v-else-if="state === 'error'" role="alert">资料暂不可用，请稍后重试。</p>
    <template v-else-if="data">
      <article v-if="isDetail"><FormulaEvidence :formula="data" /></article>
      <template v-else-if="isRules">
        <p>{{ data.data_scope }}，共 {{ data.n_transactions }} 首。最低共现 {{ data.parameters.min_count }} 次，最低置信度 {{ data.parameters.min_confidence }}，最低提升度 {{ data.parameters.min_lift }}。</p>
        <p v-if="data.empty_reason" role="status">
          {{ data.empty_reason === 'below_threshold' ? '当前样本没有达到阈值的规则。' : '没有包含所选药材的达标规则。' }}
        </p>
        <article v-for="rule in data.rules" :key="rule.rule_id">
          <h2>
            <RouterLink v-for="id in rule.lhs" :key="id" :to="{ name: 'herb-card', params: { herbId: id } }">{{ id }}</RouterLink>
            →
            <RouterLink v-for="id in rule.rhs" :key="id" :to="{ name: 'herb-card', params: { herbId: id } }">{{ id }}</RouterLink>
          </h2>
          <dl class="metrics">
            <div><dt>支持度</dt><dd>{{ rule.support }}</dd></div>
            <div><dt>置信度</dt><dd>{{ rule.confidence }}</dd></div>
            <div><dt>提升度</dt><dd>{{ rule.lift }}</dd></div>
          </dl>
          <p>左项 {{ rule.n_lhs }} 首，右项 {{ rule.n_rhs }} 首，共现 {{ rule.n_union }} 首</p>
          <details>
            <summary>支持方剂（{{ rule.formula_ids.length }} 首）</summary>
            <ul>
              <li v-for="id in rule.formula_ids" :key="id">
                <RouterLink :to="{ name: 'formula-detail', params: { formulaId: id } }">{{ id }}</RouterLink>
              </li>
            </ul>
          </details>
        </article>
      </template>
      <template v-else>
        <p v-if="!data.items.length" role="status">未找到匹配的既有方剂。</p>
        <article v-for="item in data.items" :key="item.formula_id">
          <h2><RouterLink :to="{ name: 'formula-detail', params: { formulaId: item.formula_id } }">{{ item.name }}</RouterLink></h2>
          <FormulaEvidence :formula="item" />
        </article>
      </template>
    </template>
  </main>
</template>

<style scoped>
.formulas { max-width: 44rem; margin: auto; padding: 1rem; color: #1d3026; font: 1rem/1.55 system-ui, sans-serif; overflow-wrap: anywhere; }
nav, .metrics { display: flex; flex-wrap: wrap; gap: 0.5rem 1.25rem; }
nav { padding-block: 0.5rem; }
article { margin-block: 1rem; padding: clamp(0.75rem, 3vw, 1.25rem); border: 1px solid #cbd9cb; border-radius: 0.55rem; }
.metrics dd { margin: 0; font-variant-numeric: tabular-nums; }
form { margin-top: 1rem; }
label { display: block; font-weight: 600; }
.controls { display: flex; flex-wrap: wrap; gap: 0.5rem; }
input, button { box-sizing: border-box; padding: 0.55rem; font: inherit; border: 1px solid #a4b9a9; border-radius: 0.4rem; min-height: 44px; }
input { flex: 1; min-width: 0; }
button { background: #285a43; color: white; }
button:disabled { opacity: 0.6; }
a { color: #285a43; }
</style>
