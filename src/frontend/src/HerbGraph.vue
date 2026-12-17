<script setup>
import { computed, ref, shallowRef, watch } from 'vue'
import GraphCanvas from './GraphCanvas.vue'
import GraphEvidence from './GraphEvidence.vue'
import SourceLinks from './SourceLinks.vue'

const props = defineProps({
  herbId: { type: String, required: true },
  version: { type: String, required: true },
})
const nodeKinds = {
  Herb: { label: '药材', foreground: '#fffdf6', background: '#405943', border: '#354c38' },
  Formula: { label: '方剂', foreground: '#493e54', background: '#e9deef', border: '#ad9ab8' },
  Topic: { label: '知识主题', foreground: '#664718', background: '#f1dfad', border: '#bda064' },
  Taxon: { label: '基原', foreground: '#1f5157', background: '#dceced', border: '#82a4a6' },
  Part: { label: '药用部位', foreground: '#365039', background: '#dce9d1', border: '#8fa985' },
  Source: { label: '文献', foreground: '#5f462f', background: '#ecdfcc', border: '#b8a084' },
}
const relations = {
  CONTAINS: ['包含', '方剂', '来源资料记载该药材为这首既有方剂的组成。'],
  HAS_TOPIC: ['相关主题', '主题', '知识库记录该药材与主题的关联及适用范围。'],
  HAS_ORIGIN: ['基原', '基原', '资料列出的药材来源，适用范围见随边证据。'],
  HAS_MEDICINAL_PART: ['药用部位', '药用部位', '资料记录用于这一药材的部位。'],
  CAUTION_WITH: ['配伍注意', '配伍注意', '来源明确记载的配伍注意，适用条件见原文。'],
}

const center = ref(props.herbId)
const previous = ref([])
const neighborhoods = shallowRef(new Map())
const positions = shallowRef(new Map())
const selection = ref(null)
const status = ref('loading')
const busy = ref(false)
const notice = ref('')
const filter = ref('')
const showEvidence = ref(false)
const resetting = ref(0)
const fitting = ref(0)
const detail = ref(null)
const detailStatus = ref('')
let width = 0
let generation = 0

async function request(path, signal) {
  const response = await fetch('/api/v1/' + path, { signal })
  if (!response.ok) throw new Error(response.status === 404 ? 'missing' : 'unavailable')
  const { data } = await response.json()
  if (data.graph_version !== props.version) throw new Error('version')
  return data
}

function neighbor(edge, id) {
  return edge.from_id === id ? edge.to_id : edge.from_id
}

function uniqueSources(sources) {
  return [...new Map(sources.map(item => [item.chunk_id, item])).values()]
}

const network = computed(() => {
  const nodes = new Map()
  const edges = new Map()
  const pending = [center.value]
  const visited = new Set()
  for (const id of pending) {
    if (visited.has(id) || !neighborhoods.value.has(id)) continue
    visited.add(id)
    const graph = neighborhoods.value.get(id)
    for (const node of graph.nodes) nodes.set(node.id, node)
    for (const edge of graph.edges) {
      const key = JSON.stringify([edge.from_id, edge.type, edge.to_id])
      const match = edges.get(key)
      if (!match) edges.set(key, { ...edge, id: key, scopes: edge.scope ? [edge.scope] : [] })
      else {
        match.sources = uniqueSources([...match.sources, ...edge.sources])
        if (edge.scope && !match.scopes.includes(edge.scope)) match.scopes.push(edge.scope)
      }
      pending.push(neighbor(edge, id))
    }
  }
  return { nodes, edges: [...edges.values()] }
})
const centerNode = computed(() => network.value.nodes.get(center.value))
const allowed = computed(() => [...new Set(network.value.edges.map(edge => edge.type))])
const plotEdges = computed(() => network.value.edges.filter(edge => !filter.value || edge.type === filter.value)
  .map(edge => ({
    ...edge, caption: relations[edge.type][0], description: edgeTitle(edge),
  })))
const plotNodes = computed(() => {
  const ids = new Set([center.value, ...plotEdges.value.flatMap(edge => [edge.from_id, edge.to_id])])
  return [...network.value.nodes.values()].filter(node => ids.has(node.id) && positions.value.has(node.id)).map(node => {
    const kind = nodeKinds[node.type]
    const qualifier = node.id !== center.value && [...network.value.nodes.values()].some(
      other => other.id !== node.id && other.label === node.label,
    ) ? kind.label : null
    return {
      ...node, qualifier, ...size(node), ...positions.value.get(node.id),
      colors: { backgroundColor: kind.background, color: kind.foreground, borderColor: kind.border },
    }
  })
})
const selectedNode = computed(() => selection.value?.kind === 'node' ? network.value.nodes.get(selection.value.id) : null)
const selectedEdge = computed(() => selection.value?.kind === 'edge' ? plotEdges.value.find(edge => edge.id === selection.value.id) : null)
const nodeEdges = computed(() => selectedNode.value ? network.value.edges.filter(edge => [edge.from_id, edge.to_id].includes(selectedNode.value.id)) : [])
const nodeSources = computed(() => uniqueSources([
  ...(detail.value?.name_sources ?? []),
  ...(detail.value?.source ? [detail.value.source] : []),
  ...nodeEdges.value.flatMap(edge => edge.sources),
]))
const nodeProperties = computed(() => (detail.value?.facts ?? []).filter(fact => ['properties', 'effects', 'authenticity_guide', 'harvest_season'].includes(fact.field)))

function edgeTitle(edge) {
  const { nodes } = network.value
  return `${nodes.get(edge.from_id)?.label} → ${relations[edge.type][0]} → ${nodes.get(edge.to_id)?.label}`
}

function size(node) {
  if (node.id === center.value) return { width: 120, height: 60 }
  return { width: node.label.length > 7 ? 114 : 88, height: node.label.length > 7 ? 58 : 44 }
}

function initialLayout(graph) {
  const layout = new Map([[center.value, { x: 0, y: 0 }]])
  const others = graph.nodes.filter(node => node.id !== center.value)
    .sort((a, b) => a.type.localeCompare(b.type) || a.label.localeCompare(b.label, 'zh'))
  const small = width > 0 && width < 440
  const count = others.length
  const rx = small ? 118 + Math.max(0, count - 6) * 14 : 205 + Math.max(0, count - 7) * 18
  const ry = (small ? 122 : 142) + Math.max(0, count - 7) * 10
  for (const [index, node] of others.entries()) {
    const angle = 2 * Math.PI * index / count - Math.PI / 2
    layout.set(node.id, { x: Math.cos(angle) * rx, y: Math.sin(angle) * ry })
  }
  positions.value = layout
}

function placeBranch(graph, id) {
  const layout = new Map(positions.value)
  const parent = layout.get(id)
  const angle = Math.atan2(parent.y, parent.x)
  const added = graph.nodes.filter(node => !layout.has(node.id))
  for (const [index, node] of added.entries()) {
    const spread = Math.min(.8, 2.6 / Math.max(1, added.length - 1))
    const fan = (index - (added.length - 1) / 2) * spread
    for (let slot = 0; ; slot += 1) {
      const adjustment = Math.ceil((slot % 9) / 2) * (slot % 2 ? 1 : -1) * Math.PI / 7
      const offset = fan + adjustment
      const radius = 142 + Math.floor(slot / 9) * 105
      const x = parent.x + Math.cos(angle + offset) * radius
      const y = parent.y + Math.sin(angle + offset) * radius
      if ([...layout.values()].every(pos => Math.abs(x - pos.x) >= 126 || Math.abs(y - pos.y) >= 74)) {
        layout.set(node.id, { x, y })
        break
      }
    }
  }
  positions.value = layout
}

function moveNode(id, position) {
  positions.value = new Map(positions.value).set(id, position)
}

function setSize(value) {
  const first = !width
  width = value
  if (first && neighborhoods.value.size === 1) initialLayout(neighborhoods.value.get(center.value))
}

async function loadCenter(id) {
  const requestId = ++generation
  center.value = id
  neighborhoods.value = new Map()
  positions.value = new Map()
  status.value = 'loading'
  busy.value = false
  notice.value = ''
  filter.value = ''
  selection.value = null
  resetting.value += 1
  try {
    const data = await request('graph/nodes/' + encodeURIComponent(id))
    if (requestId !== generation) return
    initialLayout(data)
    neighborhoods.value = new Map([[id, data]])
    status.value = 'ready'
  } catch (error) {
    if (requestId === generation) status.value = error.message
  }
}
watch([() => props.herbId, () => props.version], ([id]) => {
  previous.value = []
  loadCenter(id)
}, { immediate: true })

function recenter(id) {
  previous.value = [...previous.value, center.value]
  loadCenter(id)
}

function goBack() {
  const trail = [...previous.value]
  const id = trail.pop()
  previous.value = trail
  loadCenter(id)
}

async function toggleBranch(id) {
  if (neighborhoods.value.has(id)) {
    const next = new Map(neighborhoods.value)
    next.delete(id)
    neighborhoods.value = next
    // Discard inaccessible branches so reopening a parent restores one hop.
    neighborhoods.value = new Map([...next].filter(([nodeId]) => network.value.nodes.has(nodeId)))
    if (!allowed.value.includes(filter.value)) filter.value = ''
    notice.value = ''
    return
  }
  const requestId = generation
  const networkBeforeExpand = new Set(network.value.nodes.keys())
  busy.value = true
  notice.value = ''
  try {
    const data = await request('graph/nodes/' + encodeURIComponent(id))
    if (requestId !== generation) return
    placeBranch(data, id)
    neighborhoods.value = new Map(neighborhoods.value).set(id, data)
    if (data.nodes.some(node => !networkBeforeExpand.has(node.id))) fitting.value += 1
    if (data.truncated) notice.value = '此分支达到查询上限，完整证据可切换中心后查看。'
    else if (!data.edges.some(link => !networkBeforeExpand.has(neighbor(link, id)))) notice.value = '已显示此节点收录的直接关系。'
  } catch (error) {
    if (requestId === generation) notice.value = error.message === 'version' ? '资料版本已更新，请刷新知识卡。' : '关联暂不可用，请重试。'
  } finally {
    if (requestId === generation) busy.value = false
  }
}

function select(kind, id) {
  selection.value = kind ? { kind, id } : null
  notice.value = ''
}

function applyFilter(type) {
  filter.value = type
  selection.value = null
}

function routeFor(node) {
  if (node.type === 'Herb') return { name: 'herb-card', params: { herbId: node.id } }
  if (node.type === 'Formula') return { name: 'formula-detail', params: { formulaId: node.id } }
  if (node.type === 'Topic') return { name: 'formulas', query: { topic: node.label } }
  return null
}

watch(selectedNode, async (node, _, onCleanup) => {
  detail.value = null
  detailStatus.value = ''
  if (!node || !['Herb', 'Formula'].includes(node.type)) return
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  detailStatus.value = 'loading'
  try {
    const path = (node.type === 'Herb' ? 'herbs/' : 'formulas/') + encodeURIComponent(node.id)
    const result = await request(path, controller.signal)
    if (!controller.signal.aborted) {
      detail.value = result
      detailStatus.value = 'ready'
    }
  } catch {
    if (!controller.signal.aborted) detailStatus.value = 'error'
  }
})
</script>

<template>
  <section class="explorer" aria-label="知识图谱">
    <div class="graph-heading">
      <h2>知识图谱</h2>
      <span v-if="centerNode">当前中心 · {{ centerNode.label }}</span>
      <button v-if="previous.length" type="button" @click="goBack">返回上一中心</button>
    </div>
    <p v-if="status === 'loading'" role="status">正在加载图谱…</p>
    <p v-else-if="status === 'version'" role="alert">资料版本已更新，请刷新知识卡。</p>
    <p v-else-if="status === 'missing'" role="status">该图谱节点未收录。</p>
    <p v-else-if="status !== 'ready'" role="alert">图谱暂不可用。 <button type="button" @click="loadCenter(center)">重试</button></p>
    <template v-else>
      <div class="filters" aria-label="关系筛选">
        <button type="button" :aria-pressed="!filter" @click="applyFilter('')">全部</button>
        <button v-for="type in allowed" :key="type" type="button" :aria-pressed="filter === type" @click="applyFilter(type)">{{ relations[type][1] }}</button>
      </div>
      <p v-if="!network.edges.length" role="status">当前中心未收录关联关系。</p>
      <div class="legend" aria-label="节点分类">
        <span v-for="type in [...new Set(plotNodes.map(node => node.type))]" :key="type">
          <i :style="{ background: nodeKinds[type].background, borderColor: nodeKinds[type].border }" />{{ nodeKinds[type].label }}
        </span>
      </div>
      <GraphCanvas :nodes="plotNodes" :edges="plotEdges" :center="center" :selection="selection" :reset="resetting" :fit="fitting"
        @select="select" @move="moveNode" @size="setSize" />
      <p v-if="neighborhoods.get(center)?.truncated" role="status">此中心显示了查询上限以内的关联。</p>
      <p v-if="notice" role="status">{{ notice }}</p>

      <section v-if="selectedNode" class="graph-detail" aria-label="节点详情">
        <h3>{{ selectedNode.label }} <small>{{ nodeKinds[selectedNode.type].label }}</small></h3>
        <div class="detail-actions">
          <button v-if="selectedNode.id !== center" type="button" :disabled="busy" @click="toggleBranch(selectedNode.id)">
            {{ neighborhoods.has(selectedNode.id) ? '收起关联' : '展开关联' }}
          </button>
          <button v-if="selectedNode.id !== center" type="button" @click="recenter(selectedNode.id)">设为中心节点</button>
          <RouterLink v-if="routeFor(selectedNode)" :to="routeFor(selectedNode)" @click="select(null)">
            {{ selectedNode.type === 'Herb' ? '查看知识卡片' : selectedNode.type === 'Formula' ? '查看方剂' : '查看主题方剂' }}
          </RouterLink>
        </div>
        <p v-if="detailStatus === 'loading'" role="status">正在读取节点属性…</p>
        <p v-else-if="detailStatus === 'error'" role="status">节点属性暂不可读取，仍可核对已加载的关系出处。</p>
        <p v-if="selectedNode.scientific_name">学名 · <i>{{ selectedNode.scientific_name }}</i></p>
        <p v-if="detail?.items?.length">原方组成 · {{ detail.items.map(item => item.name).join('、') }}</p>
        <p v-if="detail?.aliases?.length">名称写法 · {{ detail.aliases.join('、') }}</p>
        <ul v-if="detail?.origins?.length || nodeProperties.length">
          <li v-for="origin in detail?.origins" :key="JSON.stringify(origin)">
            {{ origin.botanical_name }} <i v-if="origin.scientific_name">{{ origin.scientific_name }}</i>
            <span v-if="origin.medicinal_part"> · {{ origin.medicinal_part }}</span>
            <SourceLinks :sources="origin.sources" />
          </li>
          <li v-for="fact in nodeProperties" :key="fact.fact_id">
            {{ fact.value.text }}
            <SourceLinks :sources="fact.sources" />
          </li>
        </ul>
        <p v-if="!nodeSources.length">当前节点未收录可展示出处。</p>
        <SourceLinks v-else :sources="nodeSources" />
      </section>

      <section v-if="selectedEdge" class="graph-detail" aria-label="关系详情">
        <h3>{{ edgeTitle(selectedEdge) }}</h3>
        <p>来源记录 · {{ relations[selectedEdge.type][2] }}</p>
        <p v-for="scope in selectedEdge.scopes" :key="scope">{{ scope }}</p>
        <SourceLinks :sources="selectedEdge.sources" />
      </section>

      <details class="path-evidence" @toggle="showEvidence = $event.currentTarget.open">
        <summary>关联路径与证据</summary>
        <GraphEvidence v-if="showEvidence" :center-id="center" :version="version" />
      </details>
    </template>
  </section>
</template>

<style scoped>
.explorer { min-width: 0; }
.graph-heading, .filters, .legend, .detail-actions { display: flex; flex-wrap: wrap; align-items: center; gap: .4rem .6rem; }
.graph-heading h2 { margin: 0 auto 0 0; }
.graph-heading span { color: var(--b-muted); }
.filters { margin-block: .7rem .4rem; }
.filters button { background: var(--b-surface); color: var(--b-wood); padding: .38rem .65rem; }
.filters button[aria-pressed="true"] { background: var(--b-wood); color: var(--b-surface); }
.legend { margin-block: .35rem .6rem; font-size: .8rem; color: var(--b-muted); }
.legend span { display: inline-flex; align-items: center; gap: .25rem; }
.legend i { width: .75rem; height: .75rem; border: 1px solid; border-radius: 3px; }
.graph-detail, .path-evidence { margin-top: .7rem; padding: .65rem .8rem; border: 1px solid var(--b-line); background: var(--b-surface); border-radius: .55rem; }
.graph-detail h3 { margin: 0 0 .35rem; }
.path-evidence summary { cursor: pointer; }
@media (max-width: 520px) { .legend { gap: .3rem .55rem; } .filters button { font-size: .85rem; } }
</style>
