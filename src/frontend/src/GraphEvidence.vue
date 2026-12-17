<script setup>
import { computed, ref, watch } from 'vue'
import SourceLinks from './SourceLinks.vue'

const props = defineProps({
  centerId: { type: String, required: true },
  version: { type: String, required: true },
})
const hops = ref('1')
const graph = ref(null)
const status = ref('loading')
const limit = ref(6)

const edgeLabels = {
  CONTAINS: '包含', HAS_TOPIC: '有关主题', HAS_ORIGIN: '基原',
  HAS_MEDICINAL_PART: '药用部位', CAUTION_WITH: '配伍注意',
}
const nodeTypes = { Herb: '药材', Formula: '方剂', Topic: '主题', Taxon: '植物', Part: '部位' }
const nodes = computed(() => new Map(graph.value?.nodes.map(node => [node.id, node])))
const labels = computed(() => new Map([...nodes.value].map(([id, node]) => [id, node.label])))

function nodeRoute(node) {
  if (node?.type === 'Herb') return { name: 'herb-card', params: { herbId: node.id } }
  if (node?.type === 'Formula') return { name: 'formula-detail', params: { formulaId: node.id } }
  if (node?.type === 'Topic') return { name: 'formulas', query: { topic: node.label } }
  return null
}
const edges = computed(() => new Map(graph.value?.edges.map((edge) => [edge.id, edge])))

const twoHopPaths = computed(() => {
  if (hops.value !== '2' || !graph.value) return []
  const paths = []
  const nextNode = (edge, start) => edge.from_id === start ? edge.to_id : edge.from_id
  const touches = (edge, node) => edge.from_id === node || edge.to_id === node
  for (const first of graph.value.edges.filter(edge => touches(edge, props.centerId))) {
    const middle = nextNode(first, props.centerId)
    for (const second of graph.value.edges.filter(edge => touches(edge, middle))) {
      const end = nextNode(second, middle)
      if (end !== props.centerId && end !== middle) paths.push({
        key: first.id + '|' + second.id, edges: [first, second], nodes: [props.centerId, middle, end],
      })
    }
  }
  return paths
})

function edgeLabel(edge) {
  const relation = edgeLabels[edge.type]
  return [labels.value.get(edge.from_id), relation, labels.value.get(edge.to_id)].join(' · ')
}

watch([() => props.centerId, () => props.version, hops], async ([id, version, depth], _, onCleanup) => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  graph.value = null
  status.value = 'loading'
  limit.value = 6
  try {
    const params = new URLSearchParams({ max_hops: depth })
    const response = await fetch('/api/v1/graph/nodes/' + encodeURIComponent(id) + '?' + params, { signal: controller.signal })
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
      <h3>路径与证据</h3>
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
      <details v-if="twoHopPaths.length" class="two-hops">
        <summary>查看两跳路径</summary>
        <details v-for="path in twoHopPaths.slice(0, limit)" :key="path.key">
          <summary>
            {{ labels.get(path.nodes[0]) }}
            <template v-for="(edge, index) in path.edges" :key="edge.id">
              {{ edge.from_id === path.nodes[index] ? '→' : '←' }} {{ edgeLabels[edge.type] }}
              {{ edge.from_id === path.nodes[index] ? '→' : '←' }} {{ labels.get(path.nodes[index + 1]) }}
            </template>
          </summary>
          <SourceLinks v-for="edge in path.edges" :key="edge.id" :sources="edge.sources" />
        </details>
      </details>
      <template v-if="graph.inferences.length">
        <h3>推理依据</h3>
        <details v-for="item in graph.inferences.slice(0, limit)" :key="item.inference_id">
          <summary>
            {{ labels.get(item.conclusion.from_id) }} · {{ labels.get(item.conclusion.to_id) }}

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
          <p class="path">
            <template v-for="id in [edge.from_id, edge.to_id]" :key="id">
              <span class="entity-type" :data-type="nodes.get(id)?.type">{{ nodeTypes[nodes.get(id)?.type] || '实体' }}</span>
              <RouterLink v-if="nodeRoute(nodes.get(id))" :to="nodeRoute(nodes.get(id))">{{ labels.get(id) }}</RouterLink>
              <span v-else>{{ labels.get(id) || '名称暂无资料' }}</span>
              <span v-if="id === edge.from_id">→ {{ edgeLabels[edge.type] }} →</span>
            </template>
          </p>
          <p v-if="edge.scope">{{ edge.scope }}</p>
          <SourceLinks :sources="edge.sources" />
        </details>
      </template>
      <button v-if="Math.max(graph.edges.length, graph.inferences.length, twoHopPaths.length) > limit"
              type="button" @click="limit += 12">
        显示更多关系和推理
      </button>
    </template>
  </section>
</template>

<style scoped>
.heading { display: flex; align-items: baseline; flex-wrap: wrap; justify-content: space-between; gap: 0.5rem; }
label, small { color: var(--b-muted); font-size: 0.875rem; }

h3 { margin-bottom: 0.4rem; font-size: 1rem; }
details { padding: 0.5rem 0.65rem; border: 1px solid var(--b-line); border-radius: 0.4rem; margin-bottom: 0.4rem; }
.path { display: flex; flex-wrap: wrap; align-items: center; gap: .35rem; }
.entity-type { font-size: .875rem; padding: .05rem .3rem; border-radius: .35rem; background: var(--b-tan); }
.entity-type[data-type="Herb"] { background: var(--b-green); color: white; }
.entity-type[data-type="Formula"] { background: var(--b-wood); color: white; }
summary { cursor: pointer; overflow-wrap: anywhere; }
ol { margin: 0.25rem 0; padding-left: 1.2rem; }
</style>
