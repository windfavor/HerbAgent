import { createApp } from 'vue'
import { createRouter, createWebHistory, RouterView } from 'vue-router'
import HerbCard from './HerbCard.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: '/herbs/demo_mint' },
    { path: '/herbs/:herbId', name: 'herb-card', component: HerbCard, props: true },
  ],
})

createApp(RouterView).use(router).mount('#app')
