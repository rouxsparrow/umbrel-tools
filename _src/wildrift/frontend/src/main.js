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
    { path: '/tier', redirect: '/' },
    { path: '/timing', name: 'timing', component: () => import('./views/TimingView.vue') },
    { path: '/matchup', name: 'matchup', component: () => import('./views/MatchupView.vue') },
    { path: '/status', name: 'status', component: () => import('./views/StatusView.vue') },
    { path: '/:p(.*)*', redirect: '/' },
  ],
  scrollBehavior(to, from, saved) {
    // coming back (e.g. closing an item opened from a champion page): the page loads its data first, so wait
    // until it is tall enough to scroll to where it was, for up to 2 s
    if (saved) return new Promise(resolve => {
      const t0 = Date.now()
      const tick = () => (document.documentElement.scrollHeight >= saved.top + window.innerHeight || Date.now() - t0 > 2000
        ? resolve(saved) : requestAnimationFrame(tick))
      tick()
    })
    if (to.name === 'items' && from.name === 'items') return false
    if (to.path === from.path) return false // only the query changed (lane, tab): stay where you are
    return { top: 0 }
  },
})
createApp(App).use(router).mount('#app')
