<script setup>
import SourceLinks from './SourceLinks.vue'

defineProps({ formula: { type: Object, required: true } })

const relationNames = { CONTAINS: '包含', HAS_TOPIC: '相关主题' }
</script>

<template>
  <p v-if="formula.reason">{{ formula.reason }}</p>
  <p>版本 {{ formula.version }}</p>
  <SourceLinks :sources="[formula.source]" />

  <section v-if="formula.paths?.length">
    <h3>关联依据</h3>
    <ul>
      <li v-for="path in formula.paths" :key="path.edge_ids.join('|')">
        <span>{{ path.nodes[0].label }}</span>
        <template v-for="(edge, index) in path.edges" :key="edge.id">
          <span> → {{ relationNames[edge.type] }} → {{ path.nodes[index + 1].label }}</span>
        </template>
        <div v-for="edge in path.edges" :key="edge.id">
          <SourceLinks :sources="edge.sources" />
        </div>
      </li>
    </ul>
  </section>

  <section>
    <h3>原方组成</h3>
    <ol>
      <li v-for="item in formula.items" :key="item.item_id">
        {{ item.raw_name }}
        <RouterLink :to="{ name: 'herb-card', params: { herbId: item.herb_id } }">
          {{ item.raw_name === item.name ? '药材资料' : item.name }}
        </RouterLink>
        <SourceLinks :sources="[item.source]" />
      </li>
    </ol>
  </section>

  <section>
    <h3>配伍注意</h3>
    <p>{{ formula.cautions.notice }}</p>
    <div v-for="fact in formula.cautions.facts" :key="fact.fact_id">
      <p>{{ fact.value.text }}</p>
      <p v-if="fact.value.scope">适用范围：{{ fact.value.scope }}</p>
      <SourceLinks :sources="fact.sources" />
    </div>
    <div v-for="result in formula.cautions.inferences" :key="result.inference.inference_id">
      <p>{{ result.inference.conclusion.text }}</p>
      <div v-for="edge in result.edges" :key="edge.id">
        <p v-if="edge.scope">适用范围：{{ edge.scope }}</p>
        <SourceLinks :sources="edge.sources" />
      </div>
    </div>
  </section>
</template>
