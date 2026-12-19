<script setup>
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { db, lang, loadBootstrap } from './store'
import { t } from './i18n'
import CommandPalette from './components/CommandPalette.vue'
import TipLayer from './components/TipLayer.vue'
import PatchNotice from './components/PatchNotice.vue'

const route = useRoute()
const palette = ref(null)
onMounted(loadBootstrap)
const tabs = [
  { to: '/', key: 'champions', match: n => n === 'champions' || n === 'champion', icon: 'M12 3l7 4v6c0 4-3 7-7 8-4-1-7-4-7-8V7z' },
  { to: '/items', key: 'items', match: n => n === 'items', icon: 'M4 7h16v12H4zM9 7V5h6v2' },
  { to: '/timing', key: 'timing', match: n => n === 'timing', icon: 'M12 7v5l3 2M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z' },
  { to: '/matchup', key: 'matchup', match: n => n === 'matchup', icon: 'M5 19 19 5M14 5h5v5M5 5l5 5m4 4 5 5m0-5v5h-5' },
  { to: '/status', key: 'status', desktopOnly: true, match: n => n === 'status', icon: 'M4 19V9m6 10V5m6 14v-7m4 7H2' },
]
</script>

<template>
  <div class="min-h-dvh bg-[radial-gradient(1200px_600px_at_80%_-10%,rgba(79,210,234,0.07),transparent),radial-gradient(900px_500px_at_0%_0%,rgba(217,164,65,0.06),transparent)]">
    <header class="sticky top-0 z-30 border-b border-white/[0.06] bg-ink-900/80 backdrop-blur-xl pt-[env(safe-area-inset-top)]">
      <div class="mx-auto flex h-14 max-w-7xl items-center gap-3 px-4">
        <RouterLink to="/" class="flex items-center gap-2.5">
          <img src="/icon.svg" alt="" class="h-8 w-8" />
          <span class="hidden font-display text-lg font-bold uppercase tracking-[0.12em] sm:inline"><span class="gold-text">Wild Rift</span> <span class="text-mist-300">Companion</span></span>
        </RouterLink>
        <nav class="ml-4 hidden items-center gap-1 md:flex">
          <RouterLink v-for="x in tabs" :key="x.key" :to="x.to"
            class="rounded-lg px-3 py-1.5 text-sm font-medium transition"
            :class="x.match(route.name) ? 'bg-white/[0.07] text-mist-100' : 'text-mist-400 hover:text-mist-100'">{{ t(x.key) }}</RouterLink>
        </nav>
        <button @click="palette.open()" class="ml-auto flex h-9 min-w-0 flex-1 items-center gap-2 rounded-xl border border-white/[0.08] bg-ink-800/80 px-3 text-left text-sm text-mist-400 transition hover:border-white/20 sm:max-w-xs">
          <svg class="h-4 w-4 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
          <span class="truncate">{{ t('search') }}</span>
          <kbd class="ml-auto hidden rounded border border-white/10 px-1.5 text-[0.6875rem] text-mist-400 sm:inline">⌘K</kbd>
        </button>
        <div class="flex rounded-lg border border-white/[0.08] p-0.5 text-xs font-semibold">
          <button v-for="l in ['vi', 'en']" :key="l" @click="lang = l" class="rounded-md px-2 py-1 uppercase transition"
            :class="lang === l ? 'bg-gold-500/20 text-gold-300' : 'text-mist-400 hover:text-mist-100'">{{ l }}</button>
        </div>
      </div>
    </header>

    <main class="mx-auto max-w-7xl px-4 pb-28 pt-5 md:pb-12">
      <RouterView v-if="route.path === '/status'" />
      <div v-else-if="db.error" class="panel mx-auto mt-16 max-w-md p-6 text-center">
        <div class="panel-title mb-2">{{ t('noData') }}</div>
        <p class="text-sm text-mist-400">{{ t('firstCrawl') }}</p>
        <RouterLink to="/status" class="chip mt-4">{{ t('firstCrawlLink') }}</RouterLink>
      </div>
      <div v-else-if="!db.ready" class="mt-24 text-center text-mist-400">{{ t('loading') }}</div>
      <template v-else><PatchNotice /><RouterView /></template>
    </main>

    <nav class="fixed inset-x-0 bottom-0 z-30 border-t border-white/[0.06] bg-ink-900/90 pb-[env(safe-area-inset-bottom)] backdrop-blur-xl md:hidden">
      <div class="grid grid-cols-4">
        <RouterLink v-for="x in tabs.filter(x => !x.desktopOnly)" :key="x.key" :to="x.to" class="flex flex-col items-center gap-1 py-2.5 text-[0.6875rem] font-medium"
          :class="x.match(route.name) ? 'text-gold-300' : 'text-mist-400'">
          <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path :d="x.icon"/></svg>
          {{ t(x.key) }}
        </RouterLink>
      </div>
    </nav>
    <CommandPalette ref="palette" />
    <TipLayer />
  </div>
</template>
