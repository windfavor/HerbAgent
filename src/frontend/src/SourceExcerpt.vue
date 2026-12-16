<script setup>
import { computed, nextTick, onMounted, onBeforeUnmount, ref } from 'vue'

const props = defineProps({
  source: { type: Object, required: true },
  preview: Boolean,
})
const emit = defineEmits(['preview-loaded'])
const previewLimit = 180
const anchor = computed(() => {
  try {
    const url = new URL(props.source.locator.anchor)
    return ['http:', 'https:'].includes(url.protocol) ? url : null
  } catch { return null }
})
const pdf = computed(() => anchor.value && (
  /\.pdf$/i.test(anchor.value.pathname) ||
  (anchor.value.hostname === 'www.mohw.gov.tw' && /^\/dl-/.test(anchor.value.pathname))
))
const message = ref('')
const excerpt = ref(null)
const withdrawn = ref(false)
const unavailable = ref(false)
let pending

async function load(event) {
  if (event.currentTarget.open) {
    loadExcerpt()
  } else if (!props.preview) {
    pending?.abort()
    pending = null
    excerpt.value = null
    unavailable.value = false
  }
}

async function loadExcerpt() {
  if (pending || withdrawn.value) return
  unavailable.value = false
  excerpt.value = null
  const { source_id, chunk_id } = props.source
  const controller = new AbortController()
  pending = controller
  message.value = '正在读取出处…'
  try {
    const sourceId = encodeURIComponent(source_id)
    const chunkId = encodeURIComponent(chunk_id)
    const response = await fetch('/api/v1/sources/' + sourceId + '/chunks/' + chunkId, {
      signal: controller.signal, cache: 'no-store',
    })
    if (controller.signal.aborted) return
    if (response.status === 410) {
      withdrawn.value = true
      message.value = '该资料片段已撤回。'
      return
    }
    if (!response.ok) throw new Error('Source lookup failed')
    const { data } = await response.json()
    if (controller.signal.aborted) return
    if (data.license_status !== 'verified_for_display' || !data.excerpt) throw new Error('Source unavailable')
    excerpt.value = data.excerpt
    message.value = ''
    await nextTick()
    if (props.preview) emit('preview-loaded')
  } catch {
    if (!controller.signal.aborted) {
      message.value = '暂时无法读取片段。'
      unavailable.value = true
    }
  } finally {
    if (pending === controller) pending = null
  }
}

onMounted(() => { if (props.preview) loadExcerpt() })
onBeforeUnmount(() => pending?.abort())
</script>

<template>
  <p v-if="preview && excerpt" class="citation-heading">《{{ source.title }}》{{ source.edition }} · {{ source.locator.label }}</p>
  <blockquote v-if="preview && excerpt">{{ excerpt.slice(0, previewLimit) }}{{ excerpt.length > previewLimit ? '…' : '' }}</blockquote>
  <details @toggle="load">
    <summary>
      <span v-if="preview && excerpt">{{ excerpt.length > previewLimit ? '查看完整片段与原文入口' : '查看原文入口' }}</span>
      <span v-else>《{{ source.title }}》{{ source.edition }} · {{ source.locator.label }}</span>
      <small>{{ source.kind === 'classic_original' ? '古籍原文' : source.kind === 'modern_commentary' ? '现代注解' : '现代资料' }}</small>
    </summary>
    <p v-if="message" role="status">{{ message }}</p>
    <button v-if="unavailable" type="button" @click="loadExcerpt">重试读取片段</button>
    <blockquote v-if="excerpt && (!preview || excerpt.length > previewLimit)">{{ excerpt }}</blockquote>
    <a v-if="anchor && excerpt && !withdrawn" :href="anchor.href" target="_blank" rel="noopener noreferrer">
      {{ pdf ? '打开或下载原文 PDF（整本）' : '在新窗口查看原文' }}
    </a>
    <p v-if="pdf && excerpt" class="b-muted pdf-note">外部站点可能下载整本文件，站内片段可直接阅读。</p>
  </details>
</template>

<style scoped>
details { padding: .2rem .6rem; border: 1px solid var(--b-line, #d9ccb8); border-radius: .5rem; background: var(--b-surface, #fffcf5); }
summary { cursor: pointer; padding-block: .5rem; }
summary small { margin-inline-start: .35rem; }
.citation-heading { margin: .35rem 0; font-weight: 600; }
.pdf-note { margin: 0 0 .45rem; }
blockquote { margin: .25rem 0; padding-left: .75rem; border-left: 2px solid var(--b-green, #58684c); }
a { display: inline-flex; align-items: center; min-height: 44px; }
</style>
