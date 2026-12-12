<script setup>
import SourceExcerpt from './SourceExcerpt.vue'

defineProps({ sources: { type: Array, required: true } })
</script>

<template>
  <ul v-if="sources.length" class="sources" aria-label="资料出处">
    <li v-for="source in sources" :key="source.chunk_id">
      <SourceExcerpt :source="source" />
    </li>
  </ul>
</template>

<style scoped>
.sources { margin: .55rem 0; padding: 0; font-size: .875rem; list-style: none; }
.sources li + li { margin-top: .35rem; }
</style>
