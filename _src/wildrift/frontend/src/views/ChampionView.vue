<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { db, getJSON, pins, togglePin, champBy, lang } from '../store'
import { t, LANES, laneName, wrClass, pct } from '../i18n'
import WrIcon from '../components/WrIcon.vue'
import ItemRef from '../components/ItemRef.vue'
import WrBar from '../components/WrBar.vue'
import ChinaTop from '../components/ChinaTop.vue'
import Abilities from '../components/Abilities.vue'
import WrcBuild from '../components/WrcBuild.vue'
import WrcMatchups from '../components/WrcMatchups.vue'
import WrcTips from '../components/WrcTips.vue'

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
  const s = new Set([...(c.value.lanes || []), ...((w.value.ranks || []).map(r => r.role))])
  return LANES.filter(l => s.has(l))
})
const lane = computed({
  get: () => (lanes.value.includes(route.query.lane) ? route.query.lane : lanes.value.includes(w.value.role) ? w.value.role : lanes.value[0]),
  set: v => router.replace({ query: { ...route.query, lane: v } }),
})
const rank = computed(() => (w.value.ranks || []).find(r => r.role === lane.value))
const cn = computed(() => (c.value?.builds || []).find(b => b.role === lane.value))
const isMain = computed(() => !w.value.role || lane.value === w.value.role)
const GROUP = { Top: 'rotas', Mid: 'rotas', ADC: 'rotas', Jungle: 'selva', Support: 'suporte' }
const china = computed(() => { const ch = c.value?.china || {}; return ch[GROUP[lane.value]] || null })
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
  const rows = (c.value?.trend || []).filter(r => r.lane === lane.value)
  return rows.length > 1 ? { now: rows[0], prev: rows[1] } : null
})
const openRune = ref(null)
const wrc = computed(() => (c.value?.wrc ? c.value.wrc[lang.value === 'en' ? 'en' : 'vi'] : null))
const SRC = computed(() => [
  ['wl', 'wildlegends', guide.value.length && isMain.value],
  ['wrc', 'wildriftcore', !!wrc.value],
  ['rpn', 'riftpatchnotes', !!cn.value],
].filter(x => x[2]))
const srcPick = ref(null)
const src = computed(() => (SRC.value.some(x => x[0] === srcPick.value) ? srcPick.value : SRC.value[0]?.[0]))
const srcNote = computed(() => ({
  wl: `${t('srcGuide')} · ${laneName(w.value.role)}`,
  wrc: `${t('srcWrc')} · ${wrc.value?.updated || ''}`,
  rpn: `${t('cnStats')} · ${laneName(cn.value?.role)}${c.value?.updated ? ' · ' + c.value.updated : ''}`,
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
          <button @click="togglePin(c.slug)" class="chip shrink-0" :class="pins.includes(c.slug) && 'chip-on'">★ <span class="hidden sm:inline">{{ pins.includes(c.slug) ? t('unpin') : t('pin') }}</span></button>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <button v-for="l in lanes" :key="l" @click="lane = l" class="chip backdrop-blur" :class="lane === l ? 'chip-on' : 'bg-ink-900/60'">
            {{ laneName(l) }}<span v-if="l === w.role" class="text-[10px] opacity-70">· {{ t('mainLane') }}</span>
          </button>
        </div>
        <div v-if="rank" class="grid max-w-2xl grid-cols-4 gap-2">
          <div v-for="tile in [
              { k: 'rank', v: '#' + rank.position, sub: rank.label, cls: 'gold-text' },
              { k: 'winrate', s: 'wrShort', v: pct(rank.wrN, 2), cls: wrClass(rank.wrN), d: trend && rank.wrN - trend.prev.wr },
              { k: 'pickrate', s: 'pickShort', v: pct(rank.pickN, 2), cls: 'text-mist-100' },
              { k: 'banrate', s: 'banShort', v: pct(rank.banN, 2), cls: 'text-mist-100' }]" :key="tile.k"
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

          <div v-if="src === 'wl'">
          <div class="grid gap-4 sm:grid-cols-[auto_auto_auto_1fr]">
            <div v-for="g in guide" :key="g.k" :class="g.k === 'final' && 'sm:col-span-4'">
              <div class="eyebrow mb-2">{{ t(g.k) }}</div>
              <div class="flex flex-wrap items-center gap-1.5">
                <template v-for="(it, i) in g.items" :key="i">
                  <ItemRef :item="it" :size="g.k === 'final' ? 48 : 42" />
                  <span v-if="g.k === 'final' && i < g.items.length - 1" class="text-mist-400/50">›</span>
                </template>
              </div>
            </div>
          </div>
          <div class="mt-5 grid gap-4 border-t border-white/[0.06] pt-4 sm:grid-cols-[1fr_auto]">
            <div v-if="guideRunes.length">
              <div class="eyebrow mb-2">{{ t('runes') }}</div>
              <div class="flex flex-wrap gap-2">
                <button v-for="(r, i) in guideRunes" :key="r.name" @click="openRune = openRune === r ? null : r"
                  class="flex items-center gap-2 rounded-xl border px-2 py-1.5 text-left transition"
                  :class="openRune === r ? 'border-gold-500/50 bg-gold-500/10' : 'border-white/[0.06] bg-ink-800/60 hover:border-white/15'">
                  <WrIcon :src="r.icon" :name="r.name" :size="i ? 26 : 34" round class="bg-transparent ring-0" />
                  <span class="text-xs"><b class="block font-semibold text-mist-100">{{ r.name }}</b><span class="text-mist-400">{{ r.short }}</span></span>
                </button>
              </div>
              <p v-if="openRune" class="mt-2 whitespace-pre-line rounded-xl bg-ink-800/80 p-3 text-xs leading-relaxed text-mist-300">{{ openRune.desc }}</p>
            </div>
            <div v-if="(w.spells || []).length">
              <div class="eyebrow mb-2">{{ t('spells') }}</div>
              <div class="flex gap-2">
                <div v-for="s in w.spells" :key="s.name" :title="s.desc" class="flex items-center gap-2 rounded-xl border border-white/[0.06] bg-ink-800/60 px-2 py-1.5">
                  <WrIcon :src="s.icon" :name="s.name" :size="30" />
                  <span class="text-xs font-semibold text-mist-100">{{ s.name }}</span>
                </div>
              </div>
            </div>
          </div>
          </div>

          <WrcBuild v-else-if="src === 'wrc'" :key="c.slug + lane" :data="wrc" :lane="lane" />

          <div v-else-if="src === 'rpn'">
          <div class="grid gap-5 md:grid-cols-2">
            <div>
              <div class="eyebrow mb-2">{{ t('cnCores') }}</div>
              <div class="space-y-2">
                <div v-for="(b, i) in cn.cores" :key="i" class="rounded-xl border border-white/[0.05] bg-ink-800/60 p-2.5" :class="i === 0 && 'border-gold-500/30'">
                  <div class="flex items-center gap-1.5">
                    <template v-for="(it, j) in b.refs" :key="j">
                      <ItemRef :item="it" :size="36" /><span v-if="j < b.refs.length - 1" class="text-mist-400/40">›</span>
                    </template>
                    <div class="ml-auto text-right text-xs">
                      <div :class="wrClass(b.wr)" class="font-semibold">{{ pct(b.wr) }}</div>
                      <div class="text-mist-400">{{ pct(b.pick) }} {{ t('pick') }}</div>
                    </div>
                  </div>
                  <WrBar class="mt-2" :value="b.pick" :max="Math.max(...cn.cores.map(x => x.pick))" :wr="b.wr" />
                </div>
              </div>
            </div>
            <div class="space-y-5">
              <div>
                <div class="eyebrow mb-2">{{ t('cnBoots') }}</div>
                <div class="space-y-2">
                  <div v-for="(b, i) in cn.boots" :key="i" class="flex items-center gap-3 rounded-xl border border-white/[0.05] bg-ink-800/60 p-2">
                    <ItemRef :item="b.refs[0]" :size="32" label />
                    <div class="ml-auto text-right text-xs"><span :class="wrClass(b.wr)" class="font-semibold">{{ pct(b.wr) }}</span> <span class="text-mist-400">· {{ pct(b.pick) }}</span></div>
                  </div>
                </div>
              </div>
              <div>
                <div class="eyebrow mb-2">{{ t('cnSpells') }}</div>
                <div class="flex flex-wrap gap-2">
                  <div v-for="(s, i) in cn.spells" :key="i" class="flex items-center gap-2 rounded-xl border border-white/[0.05] bg-ink-800/60 p-2">
                    <WrIcon v-for="x in s.spells" :key="x.slug" :src="spellIcon(x.slug)" :name="x.name" :size="26" />
                    <span class="text-xs"><span :class="wrClass(s.wr)" class="font-semibold">{{ pct(s.wr) }}</span> <span class="text-mist-400">· {{ pct(s.pick, 0) }}</span></span>
                  </div>
                </div>
              </div>
            </div>
          </div>
          <div class="mt-5">
            <div class="eyebrow mb-2">{{ t('cnRunes') }}</div>
            <div class="grid gap-2 sm:grid-cols-2">
              <div v-for="(r, i) in cn.runes" :key="i" class="flex items-center gap-2 rounded-xl border border-white/[0.05] bg-ink-800/60 p-2.5">
                <WrIcon v-for="(x, j) in r.runes" :key="x.slug" :src="runeIcon(x.slug)" :name="x.name" :size="j ? 24 : 32" round class="bg-transparent ring-0" />
                <div class="ml-auto text-right text-xs">
                  <div :class="wrClass(r.wr)" class="font-semibold">{{ pct(r.wr) }}</div>
                  <div class="text-mist-400">{{ pct(r.pick, 0) }}</div>
                </div>
              </div>
            </div>
          </div>
          </div>
        </section>

        <WrcMatchups v-if="wrc" :key="c.slug" :data="wrc" />

        <ChinaTop v-if="china" :group="china" />

        <WrcTips v-if="wrc" :data="wrc" :champ="c" />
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

        <section v-for="tip in (w.tips || []).filter(x => x.text)" :key="tip.title" class="panel p-4 sm:p-5">
          <h2 class="panel-title mb-2">{{ tip.title || t('tips') }}</h2>
          <p class="whitespace-pre-line text-sm leading-relaxed text-mist-300">{{ tip.text }}</p>
        </section>
      </aside>
    </div>
  </article>
</template>
