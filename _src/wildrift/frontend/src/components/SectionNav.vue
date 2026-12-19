<script setup>
// Jump between the blocks of a long page. Desktop: a rail of dots on the right edge, the name shows on hover.
// Phone: a floating "Mục lục" button that opens a sheet from the bottom. Blocks opt in with data-toc="label".
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { t } from '../i18n'

// a small line icon per block, by the block's id
const ICON = {
  's-build': '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>',
  's-popular': '<path d="M3 3v18h18"/><path d="M7 16v-4"/><path d="M12 16V8"/><path d="M17 16v-7"/>',
  's-counters': '<path d="M14.5 17.5 3 6V3h3l11.5 11.5"/><path d="m13 19 6-6"/><path d="m16 16 4 4"/><path d="m19 21 2-2"/><path d="M14.5 6.5 18 3h3v3l-3.5 3.5"/><path d="m5 14 4 4"/><path d="m7 17-3 3"/><path d="m3 19 2 2"/>',
  's-china': '<path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z"/><path d="M4 22v-7"/>',
  's-skills': '<path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/>',
  's-counteritems': '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
  's-tips': '<path d="M9 18h6"/><path d="M10 22h4"/><path d="M15.09 14c.18-.98.65-1.74 1.41-2.5A4.65 4.65 0 0 0 18 8 6 6 0 0 0 6 8c0 1 .23 2.23 1.5 3.5A4.61 4.61 0 0 1 8.91 14"/>',
  's-patch': '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l4 2"/>',
  's-matchups': '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
}
const svg = id => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="h-full w-full">${ICON[id] || '<circle cx="12" cy="12" r="3"/>'}</svg>`

const p = defineProps({ watchKey: String })
const items = ref([])
const active = ref(null)
const open = ref(false)

function spy() {
  // the last block whose top has passed the upper third of the screen; the first one before that
  const line = window.innerHeight * 0.35
  let cur = items.value[0]?.id
  for (const x of items.value) {
    const el = document.getElementById(x.id)
    if (el && el.getBoundingClientRect().top <= line) cur = x.id
  }
  active.value = cur
}
function scan() {
  // in page order from top to bottom (the side column sits beside the first blocks on desktop)
  const els = [...document.querySelectorAll('[data-toc]')].filter(el => el.offsetParent !== null)
    .sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top)
  items.value = els.map(el => ({ id: el.id, label: el.dataset.toc }))
  spy()
}
function go(id) {
  open.value = false
  document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}
let timer
const rescan = () => { clearTimeout(timer); timer = setTimeout(() => nextTick(scan), 150) }
onMounted(() => { rescan(); window.addEventListener('scroll', spy, { passive: true }) })
watch(() => p.watchKey, rescan)
onBeforeUnmount(() => { window.removeEventListener('scroll', spy); clearTimeout(timer) })
defineExpose({ rescan })
</script>

<template>
  <!-- desktop rail -->
  <nav v-if="items.length > 2" class="fixed right-2 top-1/2 z-30 hidden -translate-y-1/2 flex-col items-end gap-0.5 rounded-full bg-ink-950/80 py-1.5 pr-1.5 ring-1 ring-white/10 backdrop-blur lg:flex" aria-label="Mục lục">
    <button v-for="x in items" :key="x.id" @click="go(x.id)" class="group relative flex items-center py-0.5 pl-1.5">
      <span class="pointer-events-none absolute right-11 whitespace-nowrap rounded-lg bg-ink-950/95 px-2.5 py-1 text-xs font-semibold text-mist-100 opacity-0 ring-1 ring-white/10 transition group-hover:opacity-100"
        :class="active === x.id && 'text-gold-300'">{{ x.label }}</span>
      <span class="grid h-8 w-8 place-items-center rounded-full p-[7px] transition"
        :class="active === x.id ? 'bg-gold-500/20 text-gold-300 ring-1 ring-gold-400/60 shadow-[0_0_10px_rgba(245,196,81,0.35)]' : 'text-mist-400 group-hover:bg-white/[0.06] group-hover:text-mist-100'"
        v-html="svg(x.id)" />
    </button>
  </nav>

  <!-- phone: floating button + bottom sheet -->
  <template v-if="items.length > 2">
    <button @click="open = true" class="fixed bottom-[calc(4.75rem+env(safe-area-inset-bottom))] right-4 z-30 flex items-center md:bottom-4 gap-2 rounded-full bg-ink-900/95 px-4 py-2.5 text-sm font-semibold text-gold-300 shadow-lg ring-1 ring-gold-400/40 backdrop-blur lg:hidden">
      <span aria-hidden="true">☰</span>{{ t('toc') }}
    </button>
    <Transition enter-from-class="opacity-0" leave-to-class="opacity-0" enter-active-class="transition" leave-active-class="transition">
      <div v-if="open" class="fixed inset-0 z-40 bg-ink-950/70 backdrop-blur-sm lg:hidden" @click.self="open = false">
        <div class="absolute inset-x-0 bottom-0 max-h-[75vh] overflow-y-auto rounded-t-3xl border-t border-white/10 bg-ink-900 p-4 pb-[calc(2rem+env(safe-area-inset-bottom))]">
          <div class="mx-auto mb-3 h-1 w-10 rounded-full bg-white/15" />
          <div class="eyebrow mb-2 px-2">{{ t('toc') }}</div>
          <button v-for="x in items" :key="x.id" @click="go(x.id)"
            class="flex w-full items-center gap-3 rounded-xl px-3 py-3 text-left text-base"
            :class="active === x.id ? 'bg-gold-500/10 text-gold-300' : 'text-mist-100 active:bg-white/5'">
            <span class="h-5 w-5 shrink-0" :class="active === x.id ? 'text-gold-300' : 'text-mist-400'" v-html="svg(x.id)" />{{ x.label }}
          </button>
        </div>
      </div>
    </Transition>
  </template>
</template>
