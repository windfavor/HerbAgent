import { createApp } from 'vue'
import { createRouter, createWebHistory, RouterView } from 'vue-router'
import './knowledge.css'
import HerbDirectory from './HerbDirectory.vue'
import HerbCard from './HerbCard.vue'
import FormulaView from './FormulaView.vue'
import HerbChat from './HerbChat.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/herbs', name: 'herb-directory', component: HerbDirectory },
    { path: '/formulas', name: 'formulas', component: FormulaView },
    { path: '/formulas/:formulaId', name: 'formula-detail', component: FormulaView },
    { path: '/association-rules', name: 'association-rules', component: FormulaView },
    { path: '/chat', name: 'herb-chat', component: HerbChat },
    { path: '/', redirect: '/herbs/demo_mint' },
    { path: '/herbs/:herbId', name: 'herb-card', component: HerbCard, props: true },
  ],
})

createApp(RouterView).use(router).mount('#app')
