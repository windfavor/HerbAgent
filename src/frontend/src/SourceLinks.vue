<script setup>
import SourceExcerpt from './SourceExcerpt.vue'

defineProps({ sources: { type: Array, required: true }, preview: Boolean })
const emit = defineEmits(['preview-loaded'])
</script>

<template>
  <ul v-if="sources.length" class="sources" aria-label="资料出处">
    <li v-for="source in sources" :key="source.chunk_id">
      <SourceExcerpt :source="source" :preview="preview" @preview-loaded="emit('preview-loaded')" />
    </li>
  </ul>
</template>

<style scoped>
.sources { margin: .55rem 0; padding: 0; font-size: .875rem; list-style: none; }
.sources li + li { margin-top: .35rem; }
</style>
