<script setup>
import { computed, ref, watch } from 'vue'
import { db, norm, pins, togglePin, txOf } from '../store'
import { t, LANES, laneName, wrClass, pct } from '../i18n'
import WrIcon from '../components/WrIcon.vue'
import BracketPicker from '../components/BracketPicker.vue'
import PatchBadge from '../components/PatchBadge.vue'

const lane = ref(sessionStorage.getItem('wr-lane') || '')
const SORTS = ['wr', 'pick', 'ban', 'name']
const sort = ref(SORTS.includes(sessionStorage.getItem('wr-csort')) ? sessionStorage.getItem('wr-csort') : 'wr')
// descending: highest first for numbers, Z→A for names
const desc = ref(sessionStorage.getItem('wr-cdesc') ? sessionStorage.getItem('wr-cdesc') === '1' : true)
const q = ref('')
watch(sort, s => { desc.value = s !== 'name' })
watch([lane, sort, desc], () => { sessionStorage.setItem('wr-lane', lane.value); sessionStorage.setItem('wr-csort', sort.value); sessionStorage.setItem('wr-cdesc', desc.value ? '1' : '0') })

// Official Tencent stats in the chosen rank bracket. With a lane picked, that lane's; otherwise the champion's main lane.
const rk = c => txOf(c, lane.value) || {}
// ascending comparers; champions without numbers stay at the bottom whichever the direction
const num = k => (a, b) => (rk(a)[k] ?? -1) - (rk(b)[k] ?? -1)
const sorters = { name: (a, b) => a.name.localeCompare(b.name), wr: num('wr'), pick: num('pick'), ban: num('ban') }
const ordered = (a, b) => {
  if (sort.value !== 'name') {
    const ma = rk(a)[sort.value] == null, mb = rk(b)[sort.value] == null
    if (ma !== mb) return ma ? 1 : -1
  }
  return (desc.value ? -1 : 1) * sorters[sort.value](a, b)
}
const list = computed(() => {
  const nq = norm(q.value)
  return db.champions
    .filter(c => !lane.value || rk(c).lane)
    .filter(c => !nq || norm(c.name).includes(nq) || norm(c.title).includes(nq))
    .slice().sort(ordered)
})
const pinned = computed(() => pins.value.map(s => db.champions.find(c => c.slug === s)).filter(Boolean))
</script>

<template>
  <section>
    <div class="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <div class="eyebrow mb-1">Patch {{ db.meta.patch }} · {{ db.meta.champions }} {{ t('champions').toLowerCase() }}</div>
        <h1 class="font-display text-3xl font-bold uppercase tracking-wide text-mist-100 sm:text-4xl">{{ t('champions') }}</h1>
      </div>
      <div class="flex flex-wrap items-center gap-3">
      <BracketPicker />
      <label class="flex items-center gap-2 text-sm text-mist-400">
        {{ t('sortBy') }}
        <select v-model="sort" class="rounded-lg border border-white/10 bg-ink-800 px-2.5 py-1.5 text-mist-100 outline-none">
          <option value="wr">{{ t('winrate') }}</option>
          <option value="pick">{{ t('pickrate') }}</option>
          <option value="ban">{{ t('banrate') }}</option>
          <option value="name">{{ t('name') }}</option>
        </select>
        <button type="button" @click="desc = !desc" :title="desc ? t('sortDesc') : t('sortAsc')" :aria-label="desc ? t('sortDesc') : t('sortAsc')"
          class="grid h-8 w-8 place-items-center rounded-lg border border-white/10 bg-ink-800 text-mist-100 transition hover:border-gold-400/50 hover:text-gold-300">
          <svg viewBox="0 0 20 20" class="h-4 w-4 transition-transform" :class="desc ? '' : 'rotate-180'" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10 4v12M5 11l5 5 5-5"/></svg>
        </button>
      </label>
      </div>
    </div>

    <div v-if="pinned.length" class="mb-6">
      <div class="eyebrow mb-2">★ {{ t('pinned') }}</div>
      <div class="flex gap-3 overflow-x-auto pb-1">
        <RouterLink v-for="c in pinned" :key="c.slug" :to="`/c/${c.slug}`"
          class="group flex shrink-0 flex-col items-center gap-1.5 rounded-xl px-2 py-1.5 hover:bg-white/[0.04]">
          <WrIcon :src="c.icon" :name="c.name" :size="56" round ring="ring-2 ring-gold-500/50 group-hover:ring-gold-400" />
          <span class="text-xs font-medium text-mist-200">{{ c.name }}</span>
        </RouterLink>
      </div>
    </div>

    <div class="mb-5 flex flex-wrap items-center gap-2">
      <button class="chip" :class="!lane && 'chip-on'" @click="lane = ''">{{ t('all') }}</button>
      <button v-for="l in LANES" :key="l" class="chip" :class="lane === l && 'chip-on'" @click="lane = lane === l ? '' : l">{{ laneName(l) }}</button>
      <input v-model="q" :placeholder="t('name') + '…'" class="ml-auto h-9 w-full rounded-full border border-white/[0.08] bg-ink-800 px-4 text-sm text-mist-100 outline-none placeholder:text-mist-400 focus:border-gold-500/50 sm:w-56" />
    </div>

    <div class="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
      <RouterLink v-for="c in list" :key="c.slug" :to="`/c/${c.slug}`"
        class="group panel relative flex items-center gap-3 overflow-hidden p-3 transition hover:-translate-y-0.5 hover:border-white/15">
        <WrIcon :src="c.icon" :name="c.name" :size="52" class="rounded-xl transition group-hover:ring-gold-400/60" />
        <div class="min-w-0 flex-1">
          <div class="flex items-center gap-1">
            <span class="truncate font-semibold text-mist-100">{{ c.name }}</span>
            <PatchBadge v-if="db.meta.latestPatch?.champions[c.slug]" :type="db.meta.latestPatch.champions[c.slug]" small />
          </div>
          <div class="truncate text-xs text-mist-400">{{ laneName(rk(c).lane || c.main || c.lanes[0]) }}</div>
          <div v-if="rk(c).rank" class="mt-1 flex items-baseline gap-2 text-xs">
            <span class="font-display text-sm font-bold text-gold-300">T{{ rk(c).tier }}</span>
            <span :class="wrClass(rk(c).wr)" class="font-semibold">{{ pct(rk(c).wr) }}</span>
            <span class="text-mist-400">{{ t('ban') }} {{ pct(rk(c).ban, 0) }}</span>
          </div>
        </div>
        <button @click.prevent="togglePin(c.slug)" :title="pins.includes(c.slug) ? t('unpin') : t('pin')"
          class="absolute right-2 top-2 text-sm transition"
          :class="pins.includes(c.slug) ? 'text-gold-400' : 'text-transparent group-hover:text-mist-400 hover:!text-gold-300'">★</button>
      </RouterLink>
    </div>
    <p v-if="!list.length" class="py-12 text-center text-mist-400">{{ t('noData') }}</p>
  </section>
</template>
