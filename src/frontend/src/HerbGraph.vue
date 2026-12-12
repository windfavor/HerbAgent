<script setup>
import { computed, ref, watch } from 'vue'
import SourceLinks from './SourceLinks.vue'

const props = defineProps({
  herbId: { type: String, required: true },
  version: { type: String, required: true },
})
const hops = ref('2')
const graph = ref(null)
const status = ref('loading')
const limit = ref(6)

const edgeLabels = {
  CONTAINS: '包含', HAS_TOPIC: '有关主题', HAS_ORIGIN: '基原',
  HAS_MEDICINAL_PART: '药用部位', CAUTION_WITH: '配伍注意',
}
const labels = computed(() => new Map(graph.value?.nodes.map((node) => [node.id, node.label])))
const edges = computed(() => new Map(graph.value?.edges.map((edge) => [edge.id, edge])))

function edgeLabel(edge) {
  const relation = edgeLabels[edge.type]
  return [labels.value.get(edge.from_id), relation, labels.value.get(edge.to_id)].join(' · ')
}

watch([() => props.herbId, () => props.version, hops], async ([id, version, depth], _, onCleanup) => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  graph.value = null
  status.value = 'loading'
  limit.value = 6
  try {
    const params = new URLSearchParams({ herb_id: id, max_hops: depth })
    const response = await fetch('/api/v1/graph?' + params, { signal: controller.signal })
    if (!response.ok) throw new Error('Graph lookup failed')
    const { data } = await response.json()
    if (controller.signal.aborted) return
    if (data.graph_version !== version) {
      status.value = 'version-changed'
      return
    }
    graph.value = data
    status.value = 'ready'
  } catch {
    if (!controller.signal.aborted) status.value = 'error'
  }
}, { immediate: true })
</script>

<template>
  <section aria-label="知识图谱">
    <div class="heading">
      <h2>知识图谱</h2>
      <label>关系范围
        <select v-model="hops">
          <option value="1">1 跳</option>
          <option value="2">2 跳</option>
        </select>
      </label>
    </div>
    <p v-if="status === 'loading'" role="status">正在加载关联资料…</p>
    <p v-else-if="status === 'error'" role="alert">关联资料暂不可用，请刷新重试。</p>
    <p v-else-if="status === 'version-changed'" role="alert">资料版本已更新，请刷新页面。</p>
    <template v-else-if="graph">
      <p v-if="!graph.edges.length">暂无关联资料</p>
      <p v-if="graph.truncated" role="status">已显示部分关联，可切换为 1 跳查看直接关系。</p>
      <template v-if="graph.inferences.length">
        <h3>推理依据</h3>
        <details v-for="item in graph.inferences.slice(0, limit)" :key="item.inference_id">
          <summary>
            {{ labels.get(item.conclusion.from_id) }} · {{ labels.get(item.conclusion.to_id) }}
            <small>{{ item.rule_id }}</small>
          </summary>
          <p>{{ item.conclusion.text }}</p>
          <ol>
            <li v-for="id in item.premise_edge_ids" :key="id">
              {{ edgeLabel(edges.get(id)) }}
              <SourceLinks :sources="edges.get(id).sources" />
            </li>
          </ol>
        </details>
      </template>
      <template v-if="graph.edges.length">
        <h3>资料关系</h3>
        <details v-for="edge in graph.edges.slice(0, limit)" :key="edge.id">
          <summary>{{ edgeLabel(edge) }}</summary>
          <p v-if="edge.scope">{{ edge.scope }}</p>
          <SourceLinks :sources="edge.sources" />
        </details>
      </template>
      <button v-if="Math.max(graph.edges.length, graph.inferences.length) > limit"
              type="button" @click="limit += 12">
        显示更多关系和推理
      </button>
    </template>
  </section>
</template>

<style scoped>
.heading { display: flex; align-items: baseline; flex-wrap: wrap; justify-content: space-between; gap: 0.5rem; }
label, small { color: #3a644a; font-size: 0.875rem; }
select, button { font: inherit; padding: 0.4rem; }
h3 { margin-bottom: 0.4rem; font-size: 1rem; }
details { padding: 0.5rem 0.65rem; border: 1px solid #d6e1d6; border-radius: 0.4rem; margin-bottom: 0.4rem; }
summary { cursor: pointer; overflow-wrap: anywhere; }
ol { margin: 0.25rem 0; padding-left: 1.2rem; }
</style>
