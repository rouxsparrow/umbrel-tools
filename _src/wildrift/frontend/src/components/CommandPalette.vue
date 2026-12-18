<script setup>
// Quick search: ⌘K / Ctrl+K or "/" anywhere. Champions and items, arrow keys + Enter.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { db, norm, itemName } from '../store'
import { t, laneName } from '../i18n'
import WrIcon from './WrIcon.vue'

const router = useRouter()
const show = ref(false), q = ref(''), sel = ref(0), input = ref(null)
const open = async () => { show.value = true; q.value = ''; sel.value = 0; await nextTick(); input.value?.focus() }
const close = () => { show.value = false }
defineExpose({ open })

function score(name, nq) {
  const n = norm(name)
  if (!nq) return 0
  if (n === nq) return 100
  if (n.startsWith(nq)) return 80 - n.length / 10
  const words = name.toLowerCase().split(/[\s'.-]+/).map(norm)
  if (words.some(w => w.startsWith(nq))) return 60
  if (n.includes(nq)) return 40
  return -1
}
const results = computed(() => {
  const nq = norm(q.value)
  if (!nq) return []
  const champs = db.champions.map(c => ({ kind: 'champion', s: score(c.name, nq), x: c })).filter(r => r.s >= 0)
  const items = db.items.map(i => ({ kind: 'item', s: Math.max(score(i.name, nq), i.nameVi ? score(i.nameVi, nq) : -1) - (i.component ? 5 : 0), x: i })).filter(r => r.s >= 0)
  return [...champs.sort((a, b) => b.s - a.s).slice(0, 6), ...items.sort((a, b) => b.s - a.s).slice(0, 8)]
})
watch(q, () => { sel.value = 0 })
function go(r) {
  if (!r) return
  router.push(r.kind === 'champion' ? `/c/${r.x.slug}` : `/items/${r.x.slug}`)
  close()
}
function onKey(e) {
  const typing = /INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName || '')
  if ((e.key === 'k' && (e.metaKey || e.ctrlKey)) || (e.key === '/' && !typing && !show.value)) {
    e.preventDefault(); show.value ? close() : open(); return
  }
  if (!show.value) return
  if (e.key === 'Escape') close()
  else if (e.key === 'ArrowDown') { e.preventDefault(); sel.value = Math.min(sel.value + 1, results.value.length - 1) }
  else if (e.key === 'ArrowUp') { e.preventDefault(); sel.value = Math.max(sel.value - 1, 0) }
  else if (e.key === 'Enter') go(results.value[sel.value])
}
onMounted(() => window.addEventListener('keydown', onKey))
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))
</script>

<template>
  <Transition name="fade">
    <div v-if="show" class="fixed inset-0 z-50 flex items-start justify-center bg-ink-950/70 p-4 pt-[12vh] backdrop-blur-sm" @mousedown.self="close">
      <div class="panel w-full max-w-xl overflow-hidden bg-ink-850">
        <div class="flex items-center gap-3 border-b border-white/[0.06] px-4">
          <svg class="h-5 w-5 text-mist-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
          <input ref="input" v-model="q" :placeholder="t('search')" class="h-14 flex-1 bg-transparent text-base text-mist-100 outline-none placeholder:text-mist-400" />
          <kbd class="rounded border border-white/10 px-1.5 text-[0.6875rem] text-mist-400">Esc</kbd>
        </div>
        <ul class="max-h-[60vh] overflow-y-auto p-2">
          <li v-for="(r, i) in results" :key="r.kind + r.x.slug">
            <button @click="go(r)" @mousemove="sel = i" class="flex w-full items-center gap-3 rounded-xl px-3 py-2 text-left"
              :class="sel === i ? 'bg-white/[0.07]' : ''">
              <WrIcon :src="r.x.icon" :name="r.x.name" :size="34" :round="r.kind === 'champion'" />
              <span class="min-w-0 flex-1">
                <span class="block truncate font-medium text-mist-100">{{ r.kind === 'item' ? itemName(r.x) : r.x.name }}</span>
                <span class="block truncate text-xs text-mist-400">
                  {{ r.kind === 'champion' ? r.x.lanes.map(laneName).join(' · ') : (r.x.cost ? r.x.cost + ' ' + t('gold') : '') }}
                </span>
              </span>
              <span class="eyebrow">{{ r.kind === 'champion' ? t('champions') : t('items') }}</span>
            </button>
          </li>
          <li v-if="q && !results.length" class="px-3 py-6 text-center text-sm text-mist-400">{{ t('noData') }}</li>
          <li v-if="!q" class="px-3 py-5 text-center text-sm text-mist-400">↑ ↓ · Enter · Esc</li>
        </ul>
      </div>
    </div>
  </Transition>
</template>
