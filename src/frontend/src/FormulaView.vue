<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import FormulaEvidence from './FormulaEvidence.vue'
import HerbLookup from './HerbLookup.vue'
import KnowledgeLink from './KnowledgeLink.vue'
import SourceLinks from './SourceLinks.vue'
import { usageNotice } from './usageNotice.js'

const route = useRoute()
const router = useRouter()
const data = ref(null)
const state = ref('idle')
const topic = ref('')
const visibleRules = ref(12)
const detailPaths = ref([])
const percentage = new Intl.NumberFormat('zh-CN', { style: 'percent', maximumFractionDigits: 2 })
const lift = new Intl.NumberFormat('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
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
  detailPaths.value = []
  visibleRules.value = 12
  topic.value = topicParam
  const params = new URLSearchParams()
  if (herb) params.set('herb_id', herb)
  if (topicParam && !isRules.value) params.set('topic', topicParam)
  const filters = params.toString()
  if (isRules.value) params.set('limit', '100')
  const query = isDetail.value ? '' : params.toString()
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
      : body.code === 'INSUFFICIENT_TRANSACTIONS' ? 'insufficient'
        : body.code === 'RULES_UNAVAILABLE' ? 'rules-unavailable' : 'error'
    if (response.ok && isDetail.value && filters) {
      const context = await fetch('/api/v1/formulas?' + filters, { signal: controller.signal })
      if (context.ok) {
        const { data: results } = await context.json()
        if (!controller.signal.aborted && results.graph_version === body.data.graph_version) {
          detailPaths.value = results.items.find(item => item.formula_id === formulaId)?.paths ?? []
        }
      }
    }
  } catch {
    if (!controller.signal.aborted && !data.value) state.value = 'error'
  }
}, { immediate: true })
</script>

<template>
  <main class="b-page formulas">
    <nav class="b-actions" aria-label="方剂相关页面">
      <RouterLink to="/">返回首页</RouterLink>
      <RouterLink :to="{ name: 'herb-directory' }">本草阁</RouterLink>
      <RouterLink :to="{ name: 'herb-card', params: { herbId: selectedHerb || 'demo_mint' } }">药材知识卡</RouterLink>
      <RouterLink :to="{ name: 'formulas', query: selectedHerb ? { herb_id: selectedHerb } : {} }">方剂查询</RouterLink>
      <RouterLink :to="{ name: 'association-rules', query: selectedHerb ? { herb_id: selectedHerb } : {} }">关联规则</RouterLink>
    </nav>
    <header class="b-heading"><h1>{{ isRules ? '方剂样本关联规则' : isDetail ? data?.name || '方剂详情' : '既有方剂查询' }}</h1>
    <p class="b-muted">{{ data?.usage_notice || usageNotice }}</p></header>
    <template v-if="!isDetail">
      <HerbLookup>
        <template #result="{ item, clear }">
          <RouterLink :to="{ name: route.name, query: queryFor(item.herb_id) }" @click="clear">
            {{ item.name }}
          </RouterLink>
        </template>
      </HerbLookup>
      <p v-if="selectedHerb">
        已选药材 <KnowledgeLink :id="selectedHerb" />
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
    <p v-else-if="state === 'rules-unavailable'" role="alert">规则快照暂不可用，可能缺失或已失效。</p>
    <p v-else-if="state === 'error'" role="alert">资料暂不可用，请稍后重试。</p>
    <template v-else-if="data">
      <article v-if="isDetail" class="b-panel"><FormulaEvidence :formula="{ ...data, paths: detailPaths }" /></article>
      <template v-else-if="isRules">
        <div class="b-panel"><p>{{ data.data_scope }}，共 {{ data.n_transactions }} 首。最低共现 {{ data.parameters.min_count }} 次，最低置信度 {{ data.parameters.min_confidence }}，最低提升度 {{ data.parameters.min_lift }}。</p>
        <p>本次返回 {{ data.rules.length }} 条达标规则{{ data.rules.length === 100 ? '（单次查询上限）' : '' }}。</p>
        <details><summary>数据版本</summary><p>{{ data.dataset_version }} · {{ data.rules_version }}</p></details></div>
        <p v-if="data.empty_reason" role="status">
          {{ data.empty_reason === 'below_threshold' ? '当前样本没有达到阈值的规则。' : '没有包含所选药材的达标规则。' }}
        </p>
        <article v-for="rule in data.rules.slice(0, visibleRules)" :key="rule.rule_id" class="b-panel">
          <h2>
            <template v-for="(id, index) in rule.lhs" :key="id"><span v-if="index">、</span><KnowledgeLink :id="id" /></template>
            <span aria-label="关联至"> → </span>
            <template v-for="(id, index) in rule.rhs" :key="id"><span v-if="index">、</span><KnowledgeLink :id="id" /></template>
          </h2>
          <dl class="metrics">
            <div><dt>支持度</dt><dd>{{ percentage.format(rule.support) }}</dd></div>
            <div><dt>置信度</dt><dd>{{ percentage.format(rule.confidence) }}</dd></div>
            <div><dt>提升度</dt><dd>{{ lift.format(rule.lift) }}</dd></div>
          </dl>
          <p>左项 {{ rule.n_lhs }} 首，右项 {{ rule.n_rhs }} 首，共现 {{ rule.n_union }} 首</p>
          <details @toggle="event => rule.open = event.currentTarget.open">
            <summary>支持方剂（{{ rule.formula_ids.length }} 首）</summary>
            <ul v-if="rule.open">
              <li v-for="id in rule.formula_ids" :key="id">
                <KnowledgeLink :id="id" kind="formula" show-source />
              </li>
            </ul>
          </details>
        </article>
        <button v-if="data.rules.length > visibleRules" type="button" @click="visibleRules += 12">显示更多规则</button>
      </template>
      <template v-else>
        <p v-if="!data.items.length" role="status">未找到匹配的既有方剂，请尝试清除药材筛选或更换主题。</p>
        <article v-for="item in data.items" :key="item.formula_id" class="b-panel">
          <h2><RouterLink :to="{ name: 'formula-detail', params: { formulaId: item.formula_id }, query: route.query }">{{ item.name }}</RouterLink></h2>
          <p>{{ item.reason }}</p>
          <SourceLinks :sources="[item.source]" />
          <RouterLink class="detail-link" :to="{ name: 'formula-detail', params: { formulaId: item.formula_id }, query: route.query }">查看详情</RouterLink>
        </article>
      </template>
    </template>
  </main>
</template>

<style scoped>
.formulas { max-width: 52rem; }
article { margin-block: .65rem; }
article h2 { margin-top: 0; }
.metrics { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: .35rem; margin: .5rem 0; }
.metrics > div { padding: .35rem .45rem; border-radius: .45rem; background: var(--b-paper); }
.metrics dd { margin: 0; font-weight: 650; font-variant-numeric: tabular-nums; }
.metrics dt { font-size: .875rem; color: var(--b-muted); }
form { margin-block: .5rem; }
label { display: block; font-weight: 600; }
.controls { display: flex; flex-wrap: wrap; gap: .5rem; }
input { flex: 1; }
.detail-link { display: inline-flex; align-items: center; min-height: 44px; }
summary { cursor: pointer; }
</style>
