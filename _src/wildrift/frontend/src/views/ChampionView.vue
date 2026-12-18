<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { db, getJSON, pins, togglePin, champBy, lang, bracket } from '../store'
import { t, LANES, laneName, wrClass, pct } from '../i18n'
import WrIcon from '../components/WrIcon.vue'
import ItemRef from '../components/ItemRef.vue'
import WrBar from '../components/WrBar.vue'
import ChinaTop from '../components/ChinaTop.vue'
import Abilities from '../components/Abilities.vue'
import WrcBuild from '../components/WrcBuild.vue'
import WrcMatchups from '../components/WrcMatchups.vue'
import WrcTips from '../components/WrcTips.vue'
import RuneBoard from '../components/RuneBoard.vue'
import BracketPicker from '../components/BracketPicker.vue'
import PopularBuilds from '../components/PopularBuilds.vue'
import PatchBadge from '../components/PatchBadge.vue'
import PatchHistory from '../components/PatchHistory.vue'
import { runeTip, vTip } from '../tip'

const route = useRoute(), router = useRouter()
const c = ref(null), err = ref(null)
watch(() => route.params.slug, async slug => {
  if (!slug) return
  err.value = null
  try { c.value = await getJSON(`/api/champions/${slug}`) } catch (e) { err.value = e.message; c.value = null }
}, { immediate: true })

const w = computed(() => c.value?.wl || {})
const lanes = computed(() => {
  if (!c.value) return []
  const s = new Set([...(c.value.lanes || []), ...((w.value.ranks || []).map(r => r.role)),
    ...Object.values(c.value.tx || {}).flatMap(b => Object.keys(b))])
  return LANES.filter(l => s.has(l))
})
const lane = computed({
  get: () => (lanes.value.includes(route.query.lane) ? route.query.lane : lanes.value.includes(w.value.role) ? w.value.role : lanes.value[0]),
  set: v => router.replace({ query: { ...route.query, lane: v } }),
})
// official Tencent stats for this lane in the chosen rank bracket
const rank = computed(() => c.value?.tx?.[bracket.value]?.[lane.value] || null)
const isMain = computed(() => !w.value.role || lane.value === w.value.role)
const GROUP = { Top: 'rotas', Mid: 'rotas', ADC: 'rotas', Jungle: 'selva', Support: 'suporte' }
const china = computed(() => { const ch = c.value?.china || {}; return ch[GROUP[lane.value]] || null })
const popular = computed(() => c.value?.popular?.[GROUP[lane.value]] || null)
const guide = computed(() => {
  const B = w.value.builds || {}
  return ['start', 'core', 'boots', 'final'].filter(k => (B[k] || []).length).map(k => ({ k, items: B[k] }))
})
const guideRunes = computed(() => (w.value.runes || [])[0] || [])
const m = computed(() => w.value.matchups || null)
const counters = computed(() => w.value.counters || {})
const runeIcon = s => db.runes[s]?.icon
const spellIcon = s => db.spells[s]?.icon
const champIcon = x => (x.slug && champBy.value[x.slug]?.icon) || null
const trend = computed(() => {
  const rows = (c.value?.trend || []).filter(r => r.lane === lane.value && r.bracket === bracket.value)
  return rows.length > 1 ? { now: rows[0], prev: rows[1] } : null
})
const wrc = computed(() => (c.value?.wrc ? c.value.wrc[lang.value === 'en' ? 'en' : 'vi'] : null))
const SRC = computed(() => [
  ['wl', 'wildlegends', guide.value.length && isMain.value],
  ['wrc', 'wildriftcore', !!wrc.value],
].filter(x => x[2]))
const srcPick = ref(null)
const src = computed(() => (SRC.value.some(x => x[0] === srcPick.value) ? srcPick.value : SRC.value[0]?.[0]))
const srcNote = computed(() => ({
  wl: `${t('srcGuide')} · ${laneName(w.value.role)}`,
  wrc: `${t('srcWrc')} · ${wrc.value?.updated || ''}`,
}[src.value]))
</script>

<template>
  <div v-if="err" class="panel mx-auto mt-12 max-w-md p-6 text-center text-mist-400">{{ err }}</div>
  <div v-else-if="!c" class="mt-24 text-center text-mist-400">{{ t('loading') }}</div>
  <article v-else>
    <!-- hero -->
    <section class="relative -mx-4 -mt-5 mb-6 overflow-hidden sm:mx-0 sm:mt-0 sm:rounded-3xl sm:border sm:border-white/[0.06]">
      <img v-if="c.splash" :src="c.splash" alt="" class="absolute inset-0 h-full w-full object-cover object-[center_20%] opacity-60" />
      <div class="absolute inset-0 bg-gradient-to-t from-ink-900 via-ink-900/75 to-ink-900/10"></div>
      <div class="absolute inset-0 bg-gradient-to-r from-ink-900/90 via-ink-900/30 to-transparent"></div>
      <div class="relative flex flex-col gap-5 px-5 pb-5 pt-24 sm:px-8 sm:pb-7 sm:pt-36">
        <div class="flex items-end gap-4">
          <WrIcon :src="c.icon" :name="c.name" :size="84" class="rounded-2xl ring-2 ring-gold-500/60" />
          <div class="min-w-0 flex-1">
            <div class="eyebrow text-mist-300">{{ c.title }}</div>
            <h1 class="font-display text-4xl font-bold uppercase leading-none tracking-wide text-white sm:text-6xl">{{ c.name }}</h1>
            <div class="mt-2 text-xs text-mist-400">Patch {{ w.patch || db.meta.patch }}<span v-if="w.updated"> · {{ t('updated') }} {{ w.updated }}</span></div>
          </div>
          <RouterLink :to="{ path: '/matchup', query: { me: c.slug, lane } }" class="chip shrink-0 bg-ink-900/60 backdrop-blur">⚔ <span class="hidden sm:inline">{{ t('matchup') }}</span></RouterLink>
          <PatchBadge v-if="db.meta.latestPatch?.champions[c.slug]" :type="db.meta.latestPatch.champions[c.slug]" class="self-center" />
          <button @click="togglePin(c.slug)" class="chip shrink-0" :class="pins.includes(c.slug) && 'chip-on'">★ <span class="hidden sm:inline">{{ pins.includes(c.slug) ? t('unpin') : t('pin') }}</span></button>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <button v-for="l in lanes" :key="l" @click="lane = l" class="chip backdrop-blur" :class="lane === l ? 'chip-on' : 'bg-ink-900/60'">
            {{ laneName(l) }}<span v-if="l === w.role" class="text-[10px] opacity-70">· {{ t('mainLane') }}</span>
          </button>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <BracketPicker />
          <span class="text-[10px] text-mist-400">{{ t('txSrc') }} · {{ (db.meta.txDay || '').split('-').reverse().join('/') }}</span>
        </div>
        <div v-if="!rank" class="max-w-2xl rounded-xl border border-white/[0.07] bg-ink-900/60 px-3 py-2.5 text-sm text-mist-400 backdrop-blur">{{ t('noLaneData') }}</div>
        <div v-else class="grid max-w-2xl grid-cols-4 gap-2">
          <div v-for="tile in [
              { k: 'rank', v: '#' + rank.rank, sub: `T${rank.tier} · ${rank.rank}/${rank.of}`, cls: 'gold-text' },
              { k: 'winrate', s: 'wrShort', v: pct(rank.wr, 2), cls: wrClass(rank.wr), d: trend && rank.wr - trend.prev.wr },
              { k: 'pickrate', s: 'pickShort', v: pct(rank.pick, 2), cls: 'text-mist-100' },
              { k: 'banrate', s: 'banShort', v: pct(rank.ban, 2), cls: 'text-mist-100' }]" :key="tile.k"
            class="rounded-xl border border-white/[0.07] bg-ink-900/60 px-3 py-2.5 backdrop-blur">
            <div class="eyebrow truncate text-[10px]"><span class="sm:hidden">{{ t(tile.s || tile.k) }}</span><span class="hidden sm:inline">{{ t(tile.k) }}</span></div>
            <div class="font-display text-lg font-bold sm:text-2xl" :class="tile.cls">{{ tile.v }}</div>
            <div v-if="tile.sub" class="truncate text-[10px] text-mist-400">{{ tile.sub }}</div>
            <div v-else-if="tile.d" class="text-[10px]" :class="tile.d > 0 ? 'text-win' : 'text-loss'">{{ tile.d > 0 ? '▲' : '▼' }} {{ Math.abs(tile.d).toFixed(2) }}</div>
          </div>
        </div>
      </div>
    </section>

    <div class="grid gap-5 lg:grid-cols-[minmax(0,1fr)_400px]">
      <div class="min-w-0 space-y-5">
        <!-- builds: one panel, a tab per source -->
        <section v-if="SRC.length" class="panel p-4 sm:p-5">
          <div class="mb-4 flex flex-wrap items-center justify-between gap-2">
            <h2 class="panel-title">{{ t('buildsTitle') }}</h2>
            <div class="flex gap-1 rounded-xl bg-ink-900/70 p-1">
              <button v-for="[k, name] in SRC" :key="k" @click="srcPick = k"
                class="rounded-lg px-3 py-1 text-xs font-semibold transition" :class="src === k ? 'bg-gold-500/15 text-gold-300' : 'text-mist-400 hover:text-mist-100'">{{ name }}</button>
            </div>
          </div>
          <p class="-mt-2 mb-4 text-[11px] text-mist-400">{{ srcNote }}</p>

          <div v-if="src === 'wl'" class="grid gap-4 xl:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]">
            <div class="rounded-2xl border border-white/[0.05] bg-ink-800/40 p-3.5">
              <div class="eyebrow mb-3">{{ t('runes') }}</div>
              <RuneBoard v-if="db.runeLayout" :runes="guideRunes" />
              <div v-else class="flex flex-wrap gap-2">
                <WrIcon v-for="(r, i) in guideRunes" :key="r.name" v-tip="runeTip(r)" :src="r.icon" :name="r.name" :size="i ? 30 : 40" round class="cursor-help bg-transparent ring-0" />
              </div>
            </div>
            <div class="grid content-start gap-3">
              <div v-if="(w.spells || []).length" class="rounded-2xl border border-white/[0.05] bg-ink-800/40 p-3.5">
                <div class="eyebrow mb-2.5">{{ t('spells') }}</div>
                <div class="flex gap-2">
                  <WrIcon v-for="s in w.spells" :key="s.name" v-tip="{ title: s.name, icon: s.icon, text: s.desc }" :src="s.icon" :name="s.name" :size="48" class="cursor-help" />
                </div>
              </div>
              <div class="grid grid-cols-2 gap-3 sm:grid-cols-[auto_auto_1fr]">
                <div v-for="g in ['start', 'boots', 'core'].map(k => guide.find(x => x.k === k)).filter(Boolean)" :key="g.k" :class="g.k === 'core' && 'col-span-2 sm:col-span-1'" class="rounded-2xl border border-white/[0.05] bg-ink-800/40 p-3.5">
                  <div class="eyebrow mb-2.5 whitespace-nowrap">{{ t(g.k) }}</div>
                  <div class="flex flex-wrap gap-1.5"><ItemRef v-for="(it, i) in g.items" :key="i" :item="it" :size="48" /></div>
                </div>
              </div>
              <div v-for="g in guide.filter(g => g.k === 'final')" :key="g.k" class="rounded-2xl border border-white/[0.05] bg-ink-800/40 p-3.5">
                <div class="eyebrow mb-2.5">{{ t(g.k) }}</div>
                <div class="grid grid-cols-6 gap-1.5"><ItemRef v-for="(it, i) in g.items" :key="i" :item="it" fluid /></div>
              </div>
            </div>
          </div>

          <WrcBuild v-else-if="src === 'wrc'" :key="c.slug + lane" :data="wrc" :lane="lane" />

        </section>

        <PopularBuilds v-if="popular" :key="c.slug + popular.players" :data="popular" />

        <WrcMatchups v-if="wrc" :key="c.slug" :data="wrc" />

        <ChinaTop v-if="china" :group="china" />

        <WrcTips v-if="wrc" :data="wrc" :champ="c" />

        <section v-if="(c.patches || []).length" class="panel p-4 sm:p-5">
          <h2 class="panel-title mb-3">{{ t('champHistory') }}</h2>
          <PatchHistory :entries="c.patches" :show="3" />
        </section>
      </div>

      <aside class="min-w-0 space-y-5">
        <Abilities :champ="c" />

        <section v-if="m || counters['Strong Against'] || counters['Weak Against']" class="panel p-4 sm:p-5">
          <h2 class="panel-title mb-4">{{ t('matchups') }}</h2>
          <div v-if="m" class="grid gap-4 sm:grid-cols-2 lg:grid-cols-1">
            <div v-for="grp in [{ k: 'easy', list: m.good, tone: 'text-win' }, { k: 'hard', list: m.hard, tone: 'text-loss' }]" :key="grp.k">
              <div class="eyebrow mb-2" :class="grp.tone">{{ t(grp.k) }}</div>
              <div class="space-y-2">
                <RouterLink v-for="x in grp.list" :key="x.name" :to="x.slug ? `/c/${x.slug}` : ''" class="flex items-center gap-3 rounded-lg px-1 py-0.5 hover:bg-white/[0.03]">
                  <WrIcon :src="champIcon(x)" :name="x.name" :size="32" round />
                  <div class="min-w-0 flex-1">
                    <div class="flex items-baseline justify-between text-sm">
                      <span class="truncate font-medium text-mist-100">{{ x.name }}</span>
                      <span :class="wrClass(x.wr)" class="font-semibold">{{ x.wr }}%</span>
                    </div>
                    <WrBar :value="x.wr" :wr="x.wr" />
                    <div class="text-[10px] text-mist-400">{{ x.games }} {{ t('games') }}</div>
                  </div>
                </RouterLink>
              </div>
            </div>
          </div>
          <div class="mt-4 space-y-3 border-t border-white/[0.06] pt-4">
            <div v-for="grp in [{ k: 'strongVs', list: counters['Strong Against'] }, { k: 'weakVs', list: counters['Weak Against'] }]" :key="grp.k">
              <template v-if="(grp.list || []).length">
                <div class="eyebrow mb-2">{{ t(grp.k) }}</div>
                <div class="flex flex-wrap gap-2">
                  <RouterLink v-for="x in grp.list" :key="x.name" :to="x.slug ? `/c/${x.slug}` : ''" class="chip !py-1 !pl-1">
                    <WrIcon :src="champIcon(x)" :name="x.name" :size="22" round />{{ x.name }}
                  </RouterLink>
                </div>
              </template>
            </div>
          </div>
          <p v-if="m" class="mt-3 text-[11px] leading-relaxed text-mist-400">wildlegends · {{ m.games }} {{ t('games') }} {{ String(m.role || '').toUpperCase() }}</p>
        </section>

      </aside>
    </div>
  </article>
</template>
