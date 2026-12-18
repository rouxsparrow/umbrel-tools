<script setup>
// Searchable champion grid in a sheet. Emits `pick` with the slug.
import { computed, nextTick, ref } from 'vue'
import { db, norm, pins } from '../store'
import { t, LANES, laneName } from '../i18n'
import WrIcon from './WrIcon.vue'

const p = defineProps({ exclude: { type: Array, default: () => [] }, title: String })
const emit = defineEmits(['pick'])
const show = ref(false), q = ref(''), lane = ref(''), input = ref(null)
async function open(l = '') { show.value = true; q.value = ''; lane.value = l; await nextTick(); if (window.matchMedia('(min-width: 768px)').matches) input.value?.focus() }
defineExpose({ open })
const list = computed(() => {
  const nq = norm(q.value)
  const pinned = new Set(pins.value)
  return db.champions
    .filter(c => !p.exclude.includes(c.slug))
    .filter(c => !lane.value || c.lanes.includes(lane.value))
    .filter(c => !nq || norm(c.name).includes(nq))
    .slice().sort((a, b) => (pinned.has(b.slug) - pinned.has(a.slug)) || a.name.localeCompare(b.name))
})
function pick(c) { emit('pick', c.slug); show.value = false }
function onEnter() { if (list.value[0]) pick(list.value[0]) }
</script>

<template>
  <Transition name="fade">
    <div v-if="show" class="fixed inset-0 z-50 flex items-end justify-center bg-ink-950/75 backdrop-blur-sm sm:items-center sm:p-4" @mousedown.self="show = false" @keydown.esc="show = false">
      <div class="panel flex max-h-[85dvh] w-full max-w-2xl flex-col rounded-b-none bg-ink-850 p-4 sm:rounded-2xl">
        <div class="mb-3 flex items-center gap-2">
          <h2 class="panel-title flex-1">{{ title }}</h2>
          <button @click="show = false" class="chip">{{ t('close') }} ✕</button>
        </div>
        <input ref="input" v-model="q" @keydown.enter="onEnter" :placeholder="t('name') + '…'" class="mb-3 h-10 w-full rounded-xl border border-white/[0.08] bg-ink-800 px-4 text-sm text-mist-100 outline-none placeholder:text-mist-400 focus:border-gold-500/50" />
        <div class="mb-3 flex flex-wrap gap-1.5">
          <button class="chip !py-1" :class="!lane && 'chip-on'" @click="lane = ''">{{ t('all') }}</button>
          <button v-for="l in LANES" :key="l" class="chip !py-1" :class="lane === l && 'chip-on'" @click="lane = lane === l ? '' : l">{{ laneName(l) }}</button>
        </div>
        <div class="grid grid-cols-4 gap-2 overflow-y-auto pb-2 sm:grid-cols-6">
          <button v-for="c in list" :key="c.slug" @click="pick(c)" class="group flex flex-col items-center gap-1 rounded-xl p-1.5 hover:bg-white/[0.05]">
            <WrIcon :src="c.icon" :name="c.name" :size="52" class="rounded-xl group-hover:ring-gold-400/70" :ring="pins.includes(c.slug) ? 'ring-gold-500/60' : ''" />
            <span class="w-full truncate text-center text-[0.6875rem] text-mist-300">{{ c.name }}</span>
          </button>
        </div>
      </div>
    </div>
  </Transition>
</template>
