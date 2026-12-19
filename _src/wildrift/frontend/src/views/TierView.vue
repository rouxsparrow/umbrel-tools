<script setup>
// wr-meta tier list: every champion's tier per lane, for the rank bracket picked (shared with the other pages).
import { computed, ref } from 'vue'
import { queryRef } from '../queryRef'
import { useRoute, useRouter } from 'vue-router'
import { db, bracket, lang, norm } from '../store'
import { t, LANES, laneName, wrClass } from '../i18n'
import { vTip } from '../tip'
import WrIcon from '../components/WrIcon.vue'
import TierHex from '../components/TierHex.vue'
import BracketPicker from '../components/BracketPicker.vue'

// embedded: shown inside the champion list, which owns the lane chips, the bracket picker and the search box
const props = defineProps({ embedded: Boolean, laneProp: { type: String, default: '' }, query: { type: String, default: '' } })
const route = useRoute(), router = useRouter()
const lane = computed(() => props.embedded ? (props.laneProp || 'all') : (LANES.includes(route.query.lane) ? route.query.lane : 'all'))
const setLane = l => router.replace({ query: { ...route.query, lane: l === 'all' ? undefined : l } })
const TIERS = ['S+', 'S', 'A', 'B']
const sortBy = queryRef('sort', 'score')

const rows = computed(() => {
  const out = []
  for (const c of db.champions || []) {
    const st = c.wm?.[bracket.value] || {}
    for (const [ln, v] of Object.entries(st)) {
      if (lane.value !== 'all' && ln !== lane.value) continue
      if (v?.tier && (!props.query || norm(c.name).includes(norm(props.query)))) out.push({ c, lane: ln, ...v })
    }
  }
  const key = sortBy.value
  return out.sort((a, b) => (b[key] ?? 0) - (a[key] ?? 0))
})
const groups = computed(() => TIERS.map(tier => ({ tier, list: rows.value.filter(r => r.tier === tier) })).filter(g => g.list.length))
// champions wr-meta has no tier for (in this lane): still listed, so every champion stays one tap away
const untiered = computed(() => {
  if (!props.embedded) return []
  const has = new Set(rows.value.map(r => r.c.slug))
  return (db.champions || []).filter(c => !has.has(c.slug)
    && (!props.query || norm(c.name).includes(norm(props.query)))
    && (lane.value === 'all' ? !Object.keys(c.wm?.[bracket.value] || {}).length : (c.lanes || []).includes(lane.value)))
    .sort((a, b) => a.name.localeCompare(b.name))
})
const tipOf = r => ({ title: r.c.name, icon: r.c.icon, sub: laneName(r.lane),
  text: `${t('winrate')} ${r.win}% · ${t('pickrate')} ${r.pick}% · ${t('banrate')} ${r.ban}%` + (r.trend ? `\n${t('trend')} ${r.trend > 0 ? '+' : ''}${r.trend}` : '') })
const updated = computed(() => (db.meta?.wmUpdated ? new Date(db.meta.wmUpdated).toLocaleDateString(lang.value === 'en' ? 'en-GB' : 'vi-VN') : ''))
const LANE_ICON = { Top: 'T', Jungle: 'J', Mid: 'M', ADC: 'A', Support: 'S' }
</script>

<template>
  <section>
    <div v-if="!embedded" class="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <div class="eyebrow mb-1">Patch {{ db.meta?.patch }}</div>
        <h1 class="font-display text-3xl font-bold uppercase tracking-wide text-mist-100 sm:text-4xl">{{ t('tierList') }}</h1>
        <p class="mt-1 text-xs text-mist-400">{{ t('tierNote') }}<span v-if="updated"> · {{ updated }}</span></p>
      </div>
      <BracketPicker />
    </div>

    <div class="mb-4 flex flex-wrap items-center gap-2">
      <template v-if="!embedded">
      <button class="chip" :class="lane === 'all' && 'chip-on'" @click="setLane('all')">{{ t('allLanes') }}</button>
      <button v-for="l in LANES" :key="l" class="chip" :class="lane === l && 'chip-on'" @click="setLane(l)">{{ laneName(l) }}</button>
      </template>
      <span v-else class="text-xs text-mist-400">{{ t('tierNote') }}<span v-if="updated"> · {{ updated }}</span></span>
      <div class="ml-auto flex gap-1 rounded-xl bg-ink-900/70 p-1">
        <button v-for="k in ['score', 'win', 'pick', 'ban']" :key="k" @click="sortBy = k"
          class="rounded-lg px-2.5 py-1 text-xs font-semibold" :class="sortBy === k ? 'bg-gold-500/15 text-gold-300' : 'text-mist-400 hover:text-mist-100'">
          {{ t({ score: 'tierScore', win: 'wrShort', pick: 'pickShort', ban: 'banShort' }[k]) }}
        </button>
      </div>
    </div>

    <p v-if="!groups.length && !untiered.length" class="panel p-6 text-center text-sm text-mist-400">{{ t('noTier') }}</p>
    <div class="space-y-3">
      <div v-for="g in groups" :key="g.tier" class="panel grid gap-3 p-3 sm:grid-cols-[4rem_1fr] sm:p-4">
        <div class="flex items-center gap-2 sm:flex-col sm:justify-center">
          <TierHex :tier="g.tier" :size="44" />
          <span class="text-[0.6875rem] text-mist-400">{{ g.list.length }}</span>
        </div>
        <div class="grid grid-cols-[repeat(auto-fill,minmax(4.25rem,1fr))] gap-2">
          <RouterLink v-for="r in g.list" :key="r.c.slug + r.lane" :to="{ path: `/c/${r.c.slug}`, query: { lane: r.lane } }" v-tip="tipOf(r)"
            class="group flex flex-col items-center gap-1 rounded-xl p-1.5 text-center hover:bg-white/[0.04]">
            <span class="relative">
              <WrIcon :src="r.c.icon" :name="r.c.name" :size="52" class="rounded-xl transition group-hover:ring-gold-400/70" />
              <span v-if="lane === 'all'" class="absolute -bottom-1 -right-1 grid h-5 w-5 place-items-center rounded-md bg-ink-950 text-[0.625rem] font-bold text-mist-300 ring-1 ring-white/15">{{ LANE_ICON[r.lane] }}</span>
              <span v-if="r.trend" class="absolute -left-1 -top-1 rounded bg-ink-950 px-1 text-[0.5625rem] font-bold ring-1 ring-white/10" :class="r.trend > 0 ? 'text-win' : 'text-loss'">{{ r.trend > 0 ? '▲' : '▼' }}</span>
            </span>
            <span class="w-full truncate text-xs font-medium text-mist-200">{{ r.c.name }}</span>
            <span class="text-[0.6875rem] font-semibold" :class="wrClass(r.win)">{{ r.win }}%</span>
          </RouterLink>
        </div>
      </div>
    </div>
    <div v-if="untiered.length" class="panel mt-3 grid gap-3 p-3 sm:grid-cols-[4rem_1fr] sm:p-4">
      <div class="flex items-center text-center text-[0.6875rem] leading-tight text-mist-400 sm:justify-center">{{ t('untiered') }}</div>
      <div class="grid grid-cols-[repeat(auto-fill,minmax(4.25rem,1fr))] gap-2">
        <RouterLink v-for="c in untiered" :key="c.slug" :to="{ path: `/c/${c.slug}`, query: lane !== 'all' ? { lane } : {} }"
          class="group flex flex-col items-center gap-1 rounded-xl p-1.5 text-center opacity-70 hover:bg-white/[0.04] hover:opacity-100">
          <WrIcon :src="c.icon" :name="c.name" :size="52" class="rounded-xl" />
          <span class="w-full truncate text-xs font-medium text-mist-200">{{ c.name }}</span>
        </RouterLink>
      </div>
    </div>
  </section>
</template>
