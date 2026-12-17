import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import './style.css'
import App from './App.vue'
import ChampionsView from './views/ChampionsView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'champions', component: ChampionsView },
    { path: '/c/:slug', name: 'champion', component: () => import('./views/ChampionView.vue') },
    { path: '/items/:slug?', name: 'items', component: () => import('./views/ItemsView.vue') },
    { path: '/matchup', name: 'matchup', component: () => import('./views/MatchupView.vue') },
    { path: '/status', name: 'status', component: () => import('./views/StatusView.vue') },
    { path: '/:p(.*)*', redirect: '/' },
  ],
  scrollBehavior(to, from, saved) {
    if (saved) return saved
    if (to.name === 'items' && from.name === 'items') return false
    return { top: 0 }
  },
})
createApp(App).use(router).mount('#app')
