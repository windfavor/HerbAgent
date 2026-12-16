<script setup>
import { usageNotice } from './usageNotice.js'
import { nextTick, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import SourceLinks from './SourceLinks.vue'
import HerbLookup from './HerbLookup.vue'
import HerbGraph from './HerbGraph.vue'

const props = defineProps({
  herbId: { type: String, required: true },
})

const route = useRoute()
const herb = ref(null)
const cautions = ref(null)
const cautionsStatus = ref('loading')
const status = ref('loading')

const materialStates = { fresh: '鲜品', dried: '干燥品', processed: '加工品' }
const factSections = [
  ['properties', '性味与归经'],
  ['effects', '传统功效'],
  ['authenticity_guide', '鉴别资料'],
  ['harvest_season', '采集季节'],
]

function medicinalPart(partId) {
  if (!partId) return '暂无资料'
  return herb.value.origins.find((origin) => origin.part_id === partId)?.medicinal_part ?? '暂无资料'
}

function factsFor(field) {
  return herb.value.facts.filter((fact) => fact.field === field)
}


watch(() => props.herbId, async (id, _previousId, onCleanup) => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  herb.value = null
  cautions.value = null
  cautionsStatus.value = 'loading'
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
    return
  }

  try {
    const params = new URLSearchParams({ herb_id: herb.value.herb_id })
    const response = await fetch('/api/v1/cautions?' + params, { signal: controller.signal })
    if (!response.ok) throw new Error('Cautions lookup failed')
    const { data } = await response.json()
    if (controller.signal.aborted) return
    if (data.graph_version !== herb.value.graph_version) throw new Error('Graph version changed')
    cautions.value = data.cautions
    cautionsStatus.value = 'ready'
  } catch {
    if (!controller.signal.aborted) cautionsStatus.value = 'error'
  }
}, { immediate: true })

watch([status, () => route.hash], async ([cardStatus, hash]) => {
  if (cardStatus !== 'ready' || !hash) return
  await nextTick()
  document.getElementById(hash.slice(1))?.scrollIntoView()
})
</script>

<template>
  <main class="b-page card" aria-label="药材知识卡">
    <nav class="b-actions">
      <a href="/demo/onnx/">返回识别</a>
      <RouterLink :to="{ name: 'herb-directory' }">本草阁</RouterLink>
    </nav>
    <HerbLookup />
    <template v-if="status === 'ready'">
      <header class="b-heading">
      <h1>{{ herb.name }}</h1>
      <SourceLinks v-if="herb.name_sources?.length" :sources="herb.name_sources" />
      <div class="b-actions">
      <RouterLink :to="{ name: 'herb-chat', query: { herb: herb.herb_id } }">古籍问答</RouterLink>
      <RouterLink :to="{ name: 'formulas', query: { herb_id: herb.herb_id } }">既有方剂</RouterLink>
      <RouterLink :to="{ name: 'association-rules', query: { herb_id: herb.herb_id } }">关联规则</RouterLink>
      <a href="#knowledge-graph">知识图谱</a>
      <a href="#cautions">配伍注意</a>
      </div>
      <p class="notice b-muted">{{ usageNotice }}</p>
      <p v-if="herb.graph_version === 'demo'" class="demo">联调样例</p>
            </header>
      <section class="b-panel"><h2>药材别名</h2>
      <p>{{ herb.aliases.join('、') || '暂无资料' }}</p></section>
      <section class="b-panel">
        <h2>基原与药用部位</h2>
        <p v-if="!herb.origins.length">暂无资料</p>
        <div v-for="origin in herb.origins" :key="JSON.stringify(origin)">
          <dl>
            <dt>基原植物</dt>
            <dd>{{ origin.botanical_name }} <i v-if="origin.scientific_name">{{ origin.scientific_name }}</i></dd>
            <dt>药用部位</dt>
            <dd>{{ origin.medicinal_part ?? '暂无资料' }}</dd>
            <dt>药材形态</dt>
            <dd>{{ materialStates[origin.material_state] ?? '暂无资料' }}</dd>
          </dl>
          <p v-if="origin.scope">{{ origin.scope }}</p>
          <SourceLinks :sources="origin.sources" />
        </div>
      </section>
      <section id="cautions" class="b-panel">
        <h2>配伍注意</h2>
        <p v-if="cautionsStatus === 'loading'" role="status">正在查询配伍资料…</p>
        <p v-else-if="cautionsStatus === 'error'" role="alert">配伍资料暂不可用，请刷新重试。</p>
        <template v-else>
          <p>{{ cautions.notice }}</p>
          <div v-for="fact in cautions.facts" :key="fact.fact_id">
            <p>{{ fact.value.text }}</p>
            <p v-if="fact.value.scope">适用范围：{{ fact.value.scope }}</p>
            <SourceLinks :sources="fact.sources" />
          </div>
        </template>
      </section>
      <section v-for="[field, title] in factSections" :id="field" :key="field" class="b-panel">
        <h2>{{ title }}</h2>
        <p v-if="!factsFor(field).length">暂无资料</p>
        <div v-for="fact in factsFor(field)" :key="fact.fact_id">
          <p>{{ fact.value.text }}</p>
          <p v-if="fact.value.scope">资料范围：{{ fact.value.scope }}</p>
          <p v-if="fact.field === 'authenticity_guide'">资料形态：{{ materialStates[fact.value.material_state] ?? '暂无资料' }}</p>
          <ul v-if="fact.value.observable_features?.length">
            <li v-for="feature in fact.value.observable_features" :key="feature">{{ feature }}</li>
          </ul>
          <p v-if="fact.field === 'harvest_season'">
            部位：{{ medicinalPart(fact.value.part_id) }} · 季节：{{ fact.value.season ?? '暂无资料' }} · 地区：{{ fact.value.region ?? '暂无资料' }}
          </p>
          <SourceLinks :sources="fact.sources" />
        </div>
      </section>
      <HerbGraph id="knowledge-graph" class="b-panel" :herb-id="herb.herb_id" :version="herb.graph_version" />
    </template>
    <p v-else-if="status === 'loading'" role="status">正在加载药材资料…</p>
    <p v-else-if="status === 'not-found'" role="status">未找到该药材</p>
    <p v-else role="alert">请求失败，请稍后刷新重试。</p>
  </main>
</template>

<style scoped>
.card { max-width: 52rem; }
.b-panel { margin-block: .65rem; }
.b-panel h2 { margin-top: 0; }
dl { display: grid; grid-template-columns: auto 1fr; gap: .2rem .75rem; }
dd { margin: 0; }
dt { color: var(--b-muted); }
</style>
