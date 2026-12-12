<script setup>
import { usageNotice } from './usageNotice.js'
import { ref, watch } from 'vue'
import SourceLinks from './SourceLinks.vue'
import HerbLookup from './HerbLookup.vue'
import HerbGraph from './HerbGraph.vue'

const props = defineProps({
  herbId: { type: String, required: true },
})

const herb = ref(null)
const status = ref('loading')

const materialStates = { fresh: '鲜品', dried: '干燥品', processed: '加工品' }
const factSections = [
  ['properties', '性味与归经'],
  ['effects', '传统功效'],
  ['cautions', '配伍注意'],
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
    <HerbLookup />
    <template v-if="status === 'ready'">
      <h1>{{ herb.name }}</h1>
      <RouterLink :to="{ name: 'herb-chat', query: { herb: herb.herb_id } }">古籍问答</RouterLink>
      · <RouterLink :to="{ name: 'formulas', query: { herb_id: herb.herb_id } }">既有方剂</RouterLink>
      <p class="notice">{{ usageNotice }}</p>
      <p v-if="herb.graph_version === 'demo'" class="demo">联调样例</p>
      <h2>药材别名</h2>
      <p>{{ herb.aliases.join('、') || '暂无资料' }}</p>
      <section>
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
      <section v-for="[field, title] in factSections" :key="field">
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
      <HerbGraph :herb-id="herb.herb_id" :version="herb.graph_version" />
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

h1 { margin-top: 1rem; }
.notice { color: #3a644a; font-size: 0.875rem; }
h2 {
  margin-top: 1.5rem;
  font-size: 1rem;
}

.demo {
  color: #3a644a;
  font-size: 0.875rem;
}
@media (max-width: 480px) {
  .card { margin: 0.75rem auto; width: calc(100% - 1rem); padding: 0.85rem; }
}
</style>
