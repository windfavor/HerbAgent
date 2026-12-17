<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps({ nodes: Array, edges: Array, center: String, selection: Object, reset: Number, fit: Number })
const emit = defineEmits(['select', 'move', 'size'])
const surface = ref(null)
const viewport = ref({ width: 0, height: 0 })
const zoom = ref(1)
const pan = ref({ x: 0, y: 0 })
const pointers = new Map()
let resize
let gesture

const byId = computed(() => new Map(props.nodes.map(node => [node.id, node])))
const related = computed(() => {
  const ids = new Set()
  if (props.selection?.kind === 'node') ids.add(props.selection.id)
  for (const edge of props.edges) {
    if (focusedEdge(edge)) {
      ids.add(edge.from_id)
      ids.add(edge.to_id)
    }
  }
  return ids
})
const drawnEdges = computed(() => props.edges.map(edge => {
  const from = byId.value.get(edge.from_id)
  const to = byId.value.get(edge.to_id)
  const boundary = (node, other) => {
    const dx = other.x - node.x
    const dy = other.y - node.y
    const scale = Math.min((node.width / 2 + 3) / Math.abs(dx), (node.height / 2 + 3) / Math.abs(dy), 0.49)
    return { x: node.x + dx * scale, y: node.y + dy * scale }
  }
  const start = boundary(from, to)
  const end = boundary(to, from)
  return { ...edge, start, end, x: (start.x + end.x) / 2, y: (start.y + end.y) / 2 }
}))
const transform = computed(() => {
  const x = viewport.value.width / 2 + pan.value.x
  const y = viewport.value.height / 2 + pan.value.y
  return `translate(${x}px, ${y}px) scale(${zoom.value})`
})

function focusedEdge(edge) {
  if (!props.selection) return true
  return props.selection.kind === 'edge' ? edge.id === props.selection.id
    : [edge.from_id, edge.to_id].includes(props.selection.id)
}

function setZoom(value, x = viewport.value.width / 2, y = viewport.value.height / 2) {
  const next = Math.min(2.2, Math.max(0.48, value))
  const ratio = next / zoom.value
  const cx = x - viewport.value.width / 2
  const cy = y - viewport.value.height / 2
  pan.value = { x: cx - (cx - pan.value.x) * ratio, y: cy - (cy - pan.value.y) * ratio }
  zoom.value = next
}

function resetView() {
  pan.value = { x: 0, y: 0 }
  zoom.value = 1
}
watch(() => props.reset, resetView)
watch(() => props.fit, () => {
  if (!props.nodes.length || !viewport.value.width) return
  const left = Math.min(...props.nodes.map(node => node.x - node.width / 2))
  const right = Math.max(...props.nodes.map(node => node.x + node.width / 2))
  const top = Math.min(...props.nodes.map(node => node.y - node.height / 2))
  const bottom = Math.max(...props.nodes.map(node => node.y + node.height / 2))
  zoom.value = Math.max(0.48, Math.min(1, (viewport.value.width - 28) / (right - left),
    (viewport.value.height - 64) / (bottom - top)))
  pan.value = { x: -(left + right) / 2 * zoom.value, y: -(top + bottom) / 2 * zoom.value - 12 }
}, { flush: 'post' })

function point(event) {
  return { x: event.clientX, y: event.clientY }
}

function distance(a, b) {
  return Math.hypot(a.x - b.x, a.y - b.y)
}

function start(event) {
  if (event.button !== 0) return
  const node = event.target.closest('[data-node-id]')?.dataset.nodeId
  const edge = event.target.closest('[data-edge-id]')?.dataset.edgeId
  pointers.set(event.pointerId, point(event))
  if (pointers.size === 1) {
    surface.value.focus({ preventScroll: true })
    gesture = {
      node, edge, point: point(event), camera: { ...pan.value }, original: byId.value.get(node),
      moved: false,
    }
  } else {
    gesture.moved = true
  }
  surface.value.setPointerCapture(event.pointerId)
}

function move(event) {
  const previous = pointers.get(event.pointerId)
  if (!previous) return
  const next = point(event)
  if (pointers.size === 2) {
    const other = [...pointers].find(([id]) => id !== event.pointerId)[1]
    const rect = surface.value.getBoundingClientRect()
    const before = distance(previous, other)
    if (before > 0) {
      setZoom(zoom.value * distance(next, other) / before,
        (previous.x + other.x) / 2 - rect.left, (previous.y + other.y) / 2 - rect.top)
      pan.value = { x: pan.value.x + (next.x - previous.x) / 2, y: pan.value.y + (next.y - previous.y) / 2 }
    }
  } else if (pointers.size === 1 && gesture) {
    const dx = next.x - gesture.point.x
    const dy = next.y - gesture.point.y
    if (gesture.moved || Math.hypot(dx, dy) > 5) {
      gesture.moved = true
      if (gesture.original) emit('move', gesture.node, {
        x: gesture.original.x + dx / zoom.value, y: gesture.original.y + dy / zoom.value,
      })
      else pan.value = { x: gesture.camera.x + dx, y: gesture.camera.y + dy }
    }
  }
  pointers.set(event.pointerId, next)
}

function end(event) {
  if (!pointers.delete(event.pointerId) || !gesture) return
  if (pointers.size === 1) {
    gesture = { moved: true, point: [...pointers.values()][0], camera: { ...pan.value } }
  } else if (!pointers.size) {
    if (!gesture.moved && event.type === 'pointerup') {
      if (gesture.node) emit('select', 'node', gesture.node)
      else if (gesture.edge) emit('select', 'edge', gesture.edge)
      else emit('select', null)
    }
    gesture = null
  }
}

function wheel(event) {
  if (!event.ctrlKey && !event.metaKey) return
  event.preventDefault()
  const rect = surface.value.getBoundingClientRect()
  setZoom(zoom.value * Math.exp(-event.deltaY / 400), event.clientX - rect.left, event.clientY - rect.top)
}

function onKey(event) {
  if (event.target !== surface.value) return
  const shifts = { ArrowLeft: [28, 0], ArrowRight: [-28, 0], ArrowUp: [0, 28], ArrowDown: [0, -28] }
  if (!shifts[event.key]) return
  event.preventDefault()
  const [x, y] = shifts[event.key]
  pan.value = { x: pan.value.x + x, y: pan.value.y + y }
}

onMounted(() => {
  resize = new ResizeObserver(([entry]) => {
    const { width, height } = entry.contentRect
    viewport.value = { width, height }
    emit('size', width)
  })
  resize.observe(surface.value)
  surface.value.addEventListener('wheel', wheel, { passive: false })
})
onBeforeUnmount(() => {
  resize?.disconnect()
  surface.value?.removeEventListener('wheel', wheel)
})
</script>

<template>
  <div class="canvas-wrap">
    <div ref="surface" class="graph-canvas" tabindex="0" aria-label="图谱画布，可拖动或使用方向键平移"
         @pointerdown="start" @pointermove="move" @pointerup="end" @pointercancel="end"
         @lostpointercapture="end" @keydown="onKey">
      <div class="world" :style="{ transform }">
        <svg class="edge-layer" width="1" height="1" aria-label="图谱关系">
          <g v-for="edge in drawnEdges" :key="edge.id" class="relation"
             :class="{ dimmed: !focusedEdge(edge), active: selection?.id === edge.id }"
             :data-edge-id="edge.id" tabindex="0" role="button" :aria-label="edge.description"
             @keydown.enter.prevent="emit('select', 'edge', edge.id)" @keydown.space.prevent="emit('select', 'edge', edge.id)">
            <line class="hit" :x1="edge.start.x" :y1="edge.start.y" :x2="edge.end.x" :y2="edge.end.y" />
            <line class="shaft" :x1="edge.start.x" :y1="edge.start.y" :x2="edge.end.x" :y2="edge.end.y" />
            <path class="arrow" d="M -8 -4 L 0 0 L -8 4"
              :transform="`translate(${edge.end.x} ${edge.end.y}) rotate(${Math.atan2(edge.end.y - edge.start.y, edge.end.x - edge.start.x) * 180 / Math.PI})`" />
            <text :x="edge.x" :y="edge.y - 4" text-anchor="middle">{{ edge.caption }}</text>
          </g>
        </svg>
        <button v-for="node in nodes" :key="node.id" type="button" class="graph-node"
                :class="{ central: node.id === center, dimmed: selection && !related.has(node.id), active: selection?.id === node.id }"
                :data-node-id="node.id" :aria-pressed="selection?.id === node.id"
                :style="{ left: node.x + 'px', top: node.y + 'px', width: node.width + 'px', minHeight: node.height + 'px', ...node.colors }"
                @click="event => { if (!event.detail) emit('select', 'node', node.id) }">
          {{ node.label }}<small v-if="node.qualifier">{{ node.qualifier }}</small>
        </button>
      </div>
    </div>
    <div class="zoom-controls" aria-label="图谱视图控制">
      <button type="button" aria-label="缩小图谱" @click="setZoom(zoom / 1.2)">−</button>
      <button type="button" aria-label="放大图谱" @click="setZoom(zoom * 1.2)">+</button>
      <button type="button" @click="resetView">重置视图</button>
    </div>
  </div>
</template>

<style scoped>
.canvas-wrap { position: relative; min-width: 0; }
.graph-canvas { position: relative; height: 28rem; overflow: hidden; border: 1px solid var(--b-line); border-radius: .65rem; touch-action: none; cursor: grab; user-select: none; background: radial-gradient(#b49e7d38 1px, transparent 1px) 0 0 / 18px 18px, #fcf8ef; }
.graph-canvas:active { cursor: grabbing; }
.world { position: absolute; width: 1px; height: 1px; left: 0; top: 0; transform-origin: top left; }
.edge-layer { position: absolute; overflow: visible; }
.relation { cursor: pointer; }
.hit { stroke: transparent; stroke-width: 20px; }
.shaft, .arrow { stroke: #a28f74; stroke-width: 1.5px; fill: none; pointer-events: none; }
.relation text { fill: #624d37; font: 12px system-ui, sans-serif; paint-order: stroke; stroke: #fcf8ef; stroke-width: 4px; }
.relation.active :is(.shaft, .arrow), .relation:focus-visible :is(.shaft, .arrow) { stroke: #4d6246; stroke-width: 3px; }
.graph-canvas :is(.graph-node, .graph-node:disabled) { position: absolute; transform: translate(-50%, -50%); box-shadow: 0 2px 5px #654b361e; padding: .3rem .4rem; border-radius: .6rem; font: 600 .86rem/1.27 system-ui, sans-serif; white-space: normal; overflow-wrap: anywhere; }
.graph-node small { display: block; color: inherit; font-weight: 400; font-size: .68rem; }
.graph-node.central { font-size: 1.15rem; border-width: 2px; }
.graph-node.active { box-shadow: 0 0 0 3px #a78754; }
.dimmed { opacity: .28; }
.zoom-controls { position: absolute; bottom: .55rem; right: .55rem; display: flex; gap: .32rem; }
.zoom-controls button { padding-inline: .52rem; min-width: 44px; font-size: .8rem; }
@media (max-width: 520px) { .graph-canvas { height: 24rem; } }
</style>
