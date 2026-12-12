<script setup>
import SourceExcerpt from './SourceExcerpt.vue'

defineProps({
  sources: { type: Array, required: true },
})
</script>

<template>
  <ul class="sources" aria-label="资料出处">
    <li v-for="source in sources" :key="source.chunk_id">
      <a :href="source.locator.anchor" target="_blank" rel="noopener noreferrer">
        《{{ source.title }}》{{ source.edition }}，{{ source.locator.label }}
      </a>
      <SourceExcerpt :source="source" />
    </li>
  </ul>
</template>

<style scoped>
.sources {
  margin: 0.25rem 0 0;
  padding-left: 1.25rem;
  font-size: 0.875rem;
}

a {
  color: #285a43;
  overflow-wrap: anywhere;
}
</style>
