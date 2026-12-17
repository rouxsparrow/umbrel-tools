<script setup>
import { computed, ref, watch } from 'vue'
import { db, norm, pins, togglePin, txOf } from '../store'
import { t, LANES, laneName, wrClass, pct } from '../i18n'
import WrIcon from '../components/WrIcon.vue'
import BracketPicker from '../components/BracketPicker.vue'

const lane = ref(sessionStorage.getItem('wr-lane') || '')
const sort = ref(sessionStorage.getItem('wr-csort') || 'rank')
const q = ref('')
watch([lane, sort], () => { sessionStorage.setItem('wr-lane', lane.value); sessionStorage.setItem('wr-csort', sort.value) })

// Official Tencent stats in the chosen rank bracket. With a lane picked, that lane's; otherwise the champion's main lane.
const rk = c => txOf(c, lane.value) || {}
const sorters = {
  name: (a, b) => a.name.localeCompare(b.name),
  // tier first (T0 best), then the place in the lane relative to the lane's size
  rank: (a, b) => (rk(a).tier ?? 9) - (rk(b).tier ?? 9) || (rk(a).rank ?? 999) / (rk(a).of || 1) - (rk(b).rank ?? 999) / (rk(b).of || 1),
  wr: (a, b) => (rk(b).wr ?? 0) - (rk(a).wr ?? 0),
  pick: (a, b) => (rk(b).pick ?? 0) - (rk(a).pick ?? 0),
  ban: (a, b) => (rk(b).ban ?? 0) - (rk(a).ban ?? 0),
}
const list = computed(() => {
  const nq = norm(q.value)
  return db.champions
    .filter(c => !lane.value || rk(c).lane)
    .filter(c => !nq || norm(c.name).includes(nq) || norm(c.title).includes(nq))
    .slice().sort(sorters[sort.value])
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
          <option value="rank">{{ t('rank') }}</option>
          <option value="wr">{{ t('winrate') }}</option>
          <option value="pick">{{ t('pickrate') }}</option>
          <option value="ban">{{ t('banrate') }}</option>
          <option value="name">{{ t('name') }}</option>
        </select>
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
