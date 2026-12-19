<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { db, champBy, itemBy, getJSON, pins, lang, itemName } from '../store'
import { t, LANES, laneName, wrClass, skillName, counterTitle } from '../i18n'
import { vTip } from '../tip'
import { threats, buildClass, suggest } from '../situational'
import WrIcon from '../components/WrIcon.vue'
import ItemRef from '../components/ItemRef.vue'
import WrBar from '../components/WrBar.vue'
import ChampPicker from '../components/ChampPicker.vue'

const route = useRoute(), router = useRouter()
const meSlug = computed(() => (champBy.value[route.query.me] ? route.query.me : null))
const vs = computed(() => String(route.query.vs || '').split(',').filter(s => champBy.value[s]).slice(0, 5))
const me = computed(() => champBy.value[meSlug.value])
const enemies = computed(() => vs.value.map(s => champBy.value[s]))
const myLanes = computed(() => (me.value ? LANES.filter(l => me.value.lanes.includes(l) || me.value.main === l) : []))
const lane = computed(() => (myLanes.value.includes(route.query.lane) ? route.query.lane : me.value?.main && myLanes.value.includes(me.value.main) ? me.value.main : myLanes.value[0]))
const setQ = q => router.replace({ query: { ...route.query, ...q } })

const pickMe = ref(null), pickEnemy = ref(null)
function onPickMe(s) { setQ({ me: s, lane: undefined }) }
function onPickEnemy(s) { setQ({ vs: [...vs.value, s].join(',') }) }
function removeEnemy(s) { setQ({ vs: vs.value.filter(x => x !== s).join(',') || undefined }) }
if (!route.query.me && pins.value[0]) setQ({ me: pins.value[0] })

// full documents for my champion and a single enemy (abilities, builds, matchup lists)
const myDoc = ref(null), foeDoc = ref(null)
watch(meSlug, async s => { myDoc.value = s ? await getJSON(`/api/champions/${s}`).catch(() => null) : null }, { immediate: true })
const foeSlug = computed(() => (vs.value.length === 1 ? vs.value[0] : null))
watch(foeSlug, async s => { foeDoc.value = s ? await getJSON(`/api/champions/${s}`).catch(() => null) : null }, { immediate: true })

// every enemy's document, for wr-meta's counter items (merged below)
const foeDocs = ref({})
watch(vs, async list => {
  for (const s of list) if (!foeDocs.value[s]) {
    const d = await getJSON(`/api/champions/${s}`).catch(() => null)
    if (d) foeDocs.value = { ...foeDocs.value, [s]: d }
  }
}, { immediate: true })
const counterRows = computed(() => {
  const rows = new Map()
  for (const s of vs.value) {
    const d = foeDocs.value[s], wm = (lang.value === 'vi' && d?.wmVi) || d?.wm
    for (const r of wm?.counterItems || []) {
      const row = rows.get(r.title) || { title: r.title, who: [], items: new Map() }
      row.who.push(champBy.value[s])
      for (const x of r.items || []) row.items.set(x.name, x)
      rows.set(r.title, row)
    }
  }
  return [...rows.values()].map(r => ({ ...r, items: [...r.items.values()] })).sort((a, b) => b.who.length - a.who.length)
})
const th = computed(() => threats(enemies.value))
const bclass = computed(() => buildClass(me.value, lane.value))
const tips = computed(() => (me.value ? suggest(db.rules || [], th.value, bclass.value, bclass.value === 'support' && me.value.traits?.cls === 'Tank') : []))
const myItems = computed(() => {
  const s = new Set(), d = myDoc.value
  if (!d) return s
  for (const b of d.builds || []) if (b.role === lane.value) for (const x of [...b.cores, ...b.boots]) (x.items || []).forEach(i => s.add(i))
  for (const g of Object.values(d.china || {})) for (const p of g.players) p.items.forEach(i => i.slug && s.add(i.slug))
  return s
})
const ref_ = s => { const i = itemBy.value[s]; return i ? { slug: i.slug, name: i.name, icon: i.icon } : { slug: null, name: s } }
const BCLASS = { ad: ['Sát thương vật lý', 'Physical damage'], ap: ['Sát thương phép', 'Magic damage'], tank: ['Tank', 'Tank'], support: ['Hỗ trợ', 'Support'] }

// head to head: what each side's wildlegends lists say about the other
const direct = computed(() => {
  const out = [], a = myDoc.value, b = foeDoc.value
  if (!a || !b) return out
  const scan = (doc, other, mine) => {
    const w = doc.wl || {}, m = w.matchups || {}
    for (const [k, list] of [['easy', m.good], ['hard', m.hard]])
      for (const x of list || []) if (x.slug === other) out.push({ who: doc.slug, kind: mine ? k : (k === 'easy' ? 'hard' : 'easy'), wr: x.wr, games: x.games, mine })
    for (const [k, key] of [['strong', 'Strong Against'], ['weak', 'Weak Against']])
      for (const x of (w.counters || {})[key] || []) if (x.slug === other) out.push({ who: doc.slug, kind: mine ? k : (k === 'strong' ? 'weak' : 'strong'), guide: true, mine })
  }
  scan(a, b.slug, true); scan(b, a.slug, false)
  return out
})
const watchSkills = computed(() => {
  const d = foeDoc.value, tr = champBy.value[foeSlug.value]?.traits
  if (!d || !tr) return []
  const flags = k => [['cc', 'hardCc'], ['mobile', 'rMob'], ['heal', 'heals'], ['shield', 'shields'], ['invuln', 'invuln']].filter(([f]) => (tr[f] || []).includes(k)).map(([, l]) => l)
  return ((d.wl || {}).skills || []).map(s => ({ ...s, flags: flags(s.key) })).filter(s => s.flags.length)
})
const openSkill = ref(null)
const foeBuild = computed(() => {
  const d = foeDoc.value
  if (!d) return null
  const main = champBy.value[d.slug]?.main
  const b = (d.builds || []).find(x => x.role === main) || (d.builds || [])[0]
  const GROUP = { Top: 'rotas', Mid: 'rotas', ADC: 'rotas', Jungle: 'selva', Support: 'suporte' }
  const top = ((d.china || {})[GROUP[b?.role]] || {}).players?.[0]
  return { lane: b?.role, core: b?.cores?.[0], boots: b?.boots?.[0], top }
})
const RATINGS = [['dmg', 'rDmg'], ['tough', 'rTough'], ['cc', 'rCc'], ['mob', 'rMob'], ['util', 'rUtil']]
const profile = computed(() => [
  ['heal', 'heals'], ['shield', 'shields'], ['cc', 'hardCc'], ['tanks', 'tanky'], ['burst', 'assassins'], ['autos', 'marksmen'], ['mobile', 'mobileC'],
].map(([k, l]) => ({ k, l, v: th.value[k], who: th.value.who[k] })).filter(x => x.who.length))
</script>

<template>
  <section>
    <div class="mb-5">
      <div class="eyebrow mb-1">Patch {{ db.meta.patch }}</div>
      <h1 class="font-display text-3xl font-bold uppercase tracking-wide text-mist-100 sm:text-4xl">{{ t('matchup') }}</h1>
    </div>

    <!-- setup -->
    <div class="panel mb-5 grid gap-4 p-4 sm:p-5 md:grid-cols-[auto_auto_1fr] md:items-center">
      <div>
        <div class="eyebrow mb-2">{{ t('youPlay') }}</div>
        <div class="flex items-center gap-3">
          <button @click="pickMe.open()" class="group shrink-0">
            <WrIcon v-if="me" :src="me.icon" :name="me.name" :size="64" class="rounded-2xl ring-2 ring-gold-500/60 group-hover:ring-gold-300" />
            <span v-else class="grid h-16 w-16 place-items-center rounded-2xl border-2 border-dashed border-white/15 text-2xl text-mist-400 group-hover:border-gold-400/60">+</span>
          </button>
          <div v-if="me" class="min-w-0">
            <div class="font-semibold text-mist-100">{{ me.name }}</div>
            <div class="mt-1 flex flex-wrap gap-1">
              <button v-for="l in myLanes" :key="l" class="chip !px-2 !py-0.5 !text-xs" :class="lane === l && 'chip-on'" @click="setQ({ lane: l })">{{ laneName(l) }}</button>
            </div>
            <div class="mt-1 text-[0.6875rem] text-mist-400">{{ t('buildClass') }}: {{ BCLASS[bclass]?.[lang === 'en' ? 1 : 0] }}</div>
          </div>
          <div v-else class="text-sm text-mist-400">{{ t('pickYours') }}</div>
        </div>
      </div>
      <div class="hidden font-display text-3xl font-bold text-loss/80 md:block">VS</div>
      <div>
        <div class="eyebrow mb-2">{{ t('enemyTeam') }} <span class="text-mist-400/70">{{ vs.length }}/5</span></div>
        <div class="flex flex-wrap items-center gap-2">
          <div v-for="e in enemies" :key="e.slug" class="group relative">
            <RouterLink :to="`/c/${e.slug}`"><WrIcon :src="e.icon" :name="e.name" :size="52" class="rounded-xl ring-2 ring-loss/40" /></RouterLink>
            <button @click="removeEnemy(e.slug)" class="absolute -right-1.5 -top-1.5 grid h-5 w-5 place-items-center rounded-full bg-ink-950 text-[0.6875rem] text-mist-300 ring-1 ring-white/20 hover:text-loss">✕</button>
          </div>
          <button v-if="vs.length < 5" @click="pickEnemy.open()" class="grid h-[52px] w-[52px] place-items-center rounded-xl border-2 border-dashed border-white/15 text-xl text-mist-400 hover:border-loss/60 hover:text-mist-100" :title="t('pickEnemy')">+</button>
        </div>
      </div>
    </div>

    <p v-if="!me || !vs.length" class="panel p-6 text-center text-sm text-mist-400">{{ t('matchupHint') }}</p>

    <div v-else class="grid gap-5 lg:grid-cols-[minmax(0,1fr)_380px]">
      <div class="min-w-0 space-y-5">
        <!-- suggestions -->
        <section class="panel p-4 sm:p-5">
          <h2 class="panel-title mb-4">{{ t('suggestions') }} <span class="text-mist-400">· {{ me.name }} {{ laneName(lane) }}</span></h2>
          <p v-if="!tips.length" class="text-sm text-mist-400">{{ t('noSuggest') }}</p>
          <div class="space-y-3">
            <div v-for="r in tips" :key="r.id" class="rounded-xl border border-white/[0.06] bg-ink-800/60 p-3.5">
              <div class="mb-1.5 flex flex-wrap items-center gap-2">
                <span class="font-semibold text-mist-100">{{ r.title[lang] }}</span>
                <span class="flex -space-x-1.5">
                  <WrIcon v-for="e in th.who[r.metric] || []" :key="e.slug" :src="e.icon" :name="e.name" :size="20" round class="ring-2 ring-ink-800" />
                </span>
              </div>
              <p class="mb-3 text-sm leading-relaxed text-mist-300">{{ r.why[lang] }}</p>
              <div class="flex flex-wrap gap-2">
                <div v-for="s in r.items" :key="s" class="relative">
                  <ItemRef :item="ref_(s)" :size="40" label class="rounded-lg bg-ink-900/60 py-1 pl-1 pr-2.5" :class="myItems.has(s) && 'ring-1 ring-gold-500/50'" />
                </div>
                <span v-if="r.spell" class="chip !cursor-default">{{ t('spell') }}: {{ r.spell }}</span>
              </div>
            </div>
          </div>
          <p class="mt-3 flex items-center gap-2 text-[0.6875rem] text-mist-400"><span class="inline-block h-3 w-3 rounded ring-1 ring-gold-500/60"></span>{{ t('youUse') }}</p>
          <p class="mt-1 text-[0.6875rem] leading-relaxed text-mist-400">{{ t('heuristic') }}</p>
        </section>

        <!-- wr-meta counter items for the whole enemy team -->
        <section v-if="counterRows.length" class="panel p-4 sm:p-5">
          <div class="mb-1 flex items-baseline justify-between gap-2">
            <h2 class="panel-title">{{ t('counterTeam') }}</h2>
            <span class="text-[0.6875rem] text-mist-400">wr-meta</span>
          </div>
          <p class="mb-4 text-[0.6875rem] leading-relaxed text-mist-400">{{ t('counterTeamNote') }}</p>
          <div class="space-y-2.5">
            <div v-for="r in counterRows" :key="r.title" class="grid gap-3 rounded-2xl border border-white/[0.05] bg-ink-800/40 p-3 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-center">
              <div class="flex min-w-0 items-center gap-2.5">
                <div class="font-display text-sm font-bold uppercase tracking-wide text-mist-100">{{ counterTitle(r.title) }}</div>
                <span class="flex -space-x-1.5">
                  <WrIcon v-for="e in r.who" :key="e.slug" :src="e.icon" :name="e.name" :size="24" round class="ring-2 ring-ink-800" :title="e.name" />
                </span>
              </div>
              <div class="flex flex-wrap gap-1.5">
                <template v-for="x in r.items" :key="x.name">
                  <ItemRef v-if="x.slug && !x.spell" v-tip="x.tip ? { title: itemName(x), icon: x.icon, text: x.tip } : null" :notitle="!!x.tip" :notip="!!x.tip" :item="x" :size="40"
                    class="rounded-lg" :class="myItems.has(x.slug) && 'ring-2 ring-gold-500/60'" />
                  <WrIcon v-else v-tip="{ title: x.name, icon: x.icon, text: x.tip }" :src="x.icon" :name="x.name" :size="40" class="cursor-help" />
                </template>
              </div>
            </div>
          </div>
        </section>

        <!-- head to head -->
        <section v-if="foeSlug" class="panel p-4 sm:p-5">
          <h2 class="panel-title mb-4">{{ t('headToHead') }}</h2>
          <div class="grid grid-cols-2 gap-3">
            <div v-for="(c, i) in [me, champBy[foeSlug]]" :key="c.slug" class="rounded-xl border p-3" :class="i ? 'border-loss/25 bg-loss/[0.04]' : 'border-gold-500/25 bg-gold-500/[0.04]'">
              <div class="mb-3 flex items-center gap-2.5">
                <WrIcon :src="c.icon" :name="c.name" :size="40" round />
                <div class="min-w-0">
                  <div class="truncate font-semibold text-mist-100">{{ c.name }}</div>
                  <div class="truncate text-[0.6875rem] text-mist-400">{{ [c.traits?.cls, c.traits?.alt].filter(Boolean).join(' / ') }} · {{ c.traits?.range }}</div>
                </div>
                <span class="ml-auto rounded px-1.5 py-0.5 text-[0.625rem] font-bold" :class="c.traits?.dmg === 'ap' ? 'bg-hex-400/15 text-hex-300' : 'bg-loss/15 text-loss'">{{ c.traits?.dmg === 'ap' ? 'AP' : 'AD' }}</span>
              </div>
              <div class="space-y-1.5">
                <div v-for="[k, l] in RATINGS" :key="k" class="grid grid-cols-[5.5rem_1fr] items-center gap-2 text-[0.6875rem] text-mist-400">
                  {{ t(l) }}
                  <div class="flex gap-0.5"><span v-for="n in 3" :key="n" class="h-1.5 flex-1 rounded-full" :class="n <= (c.traits?.r?.[k] || 0) ? (i ? 'bg-loss/80' : 'bg-gold-400') : 'bg-white/[0.07]'"></span></div>
                </div>
              </div>
            </div>
          </div>

          <div class="mt-4">
            <p v-if="myDoc && foeDoc && !direct.length" class="text-sm text-mist-400">{{ t('noDirect') }}</p>
            <div v-for="(d, i) in direct" :key="i" class="flex items-center gap-2 border-b border-white/[0.05] py-2 text-sm last:border-0">
              <span class="rounded px-1.5 py-0.5 text-[0.625rem] font-semibold uppercase" :class="['easy', 'strong'].includes(d.kind) ? 'bg-win/15 text-win' : 'bg-loss/15 text-loss'">{{ t({ easy: 'easy', hard: 'hard', strong: 'strongVs', weak: 'weakVs' }[d.kind]) }}</span>
              <span v-if="!d.guide" class="text-mist-300">{{ t('meVsThem') }} {{ champBy[d.who]?.name }} {{ t('vs') }} {{ champBy[d.who === me.slug ? foeSlug : me.slug]?.name }}: <b :class="wrClass(d.wr)">{{ d.wr }}%</b> <span class="text-mist-400">({{ d.games }} {{ t('games') }})</span></span>
              <span v-else class="text-mist-300">wildlegends guide · {{ champBy[d.who]?.name }}</span>
            </div>
          </div>

          <div v-if="watchSkills.length" class="mt-5">
            <h3 class="eyebrow mb-2">{{ t('watchOut') }} · {{ champBy[foeSlug].name }}</h3>
            <div class="space-y-2">
              <button v-for="s in watchSkills" :key="s.key" @click="openSkill = openSkill === s.key ? null : s.key" class="block w-full rounded-xl bg-ink-800/60 p-2.5 text-left hover:bg-ink-800">
                <div class="flex items-center gap-3">
                  <WrIcon :src="s.icon" :name="s.name" :size="36" />
                  <div class="min-w-0 flex-1">
                    <div class="text-sm"><b class="text-gold-300">{{ skillName(s.key) }}</b> <span class="font-medium text-mist-100">{{ s.name }}</span></div>
                    <div class="flex flex-wrap gap-1">
                      <span v-for="f in s.flags" :key="f" class="rounded-full px-1.5 py-0.5 text-[0.625rem]" :class="f === 'hardCc' ? 'bg-loss/15 text-loss' : 'bg-white/[0.06] text-mist-300'">{{ t(f) }}</span>
                    </div>
                  </div>
                </div>
                <p v-if="openSkill === s.key" class="mt-2 whitespace-pre-line text-xs leading-relaxed text-mist-300">{{ ((lang === 'vi' && s.descVi) || s.desc).replace(/^(\[[^\]]+\],?\s*)+/, '') }}</p>
              </button>
            </div>
          </div>

          <div v-if="foeBuild?.core" class="mt-5">
            <h3 class="eyebrow mb-2">{{ t('theyBuild') }} · {{ laneName(foeBuild.lane) }}</h3>
            <div class="flex flex-wrap items-center gap-1.5">
              <ItemRef v-for="(it, i) in foeBuild.core.refs" :key="i" :item="it" :size="38" />
              <span class="mx-1 h-6 w-px bg-white/10"></span>
              <ItemRef v-if="foeBuild.boots" :item="foeBuild.boots.refs[0]" :size="38" />
              <span class="ml-auto text-xs text-mist-400">CN · <span :class="wrClass(foeBuild.core.wr)">{{ foeBuild.core.wr }}%</span></span>
            </div>
            <div v-if="foeBuild.top" class="mt-2 flex flex-wrap items-center gap-1.5">
              <ItemRef v-for="(it, i) in foeBuild.top.items" :key="i" :item="it" :size="30" />
              <span class="ml-auto text-xs text-mist-400">China #{{ foeBuild.top.rank }}</span>
            </div>
          </div>
        </section>
      </div>

      <!-- enemy profile -->
      <aside class="min-w-0 space-y-5">
        <section class="panel p-4 sm:p-5">
          <h2 class="panel-title mb-4">{{ t('threats') }}</h2>
          <div class="mb-1 flex justify-between text-xs"><span class="text-loss">{{ t('physical') }} {{ Math.round(th.ad * 100) }}%</span><span class="text-hex-300">{{ t('magic') }} {{ Math.round(th.ap * 100) }}%</span></div>
          <div class="mb-5 flex h-2.5 overflow-hidden rounded-full bg-white/[0.06]">
            <div class="bg-loss/80" :style="{ width: th.ad * 100 + '%' }"></div><div class="bg-hex-400/80" :style="{ width: th.ap * 100 + '%' }"></div>
          </div>
          <div class="space-y-3">
            <div v-for="p in profile" :key="p.k" class="flex items-center gap-3">
              <span class="w-28 shrink-0 text-sm text-mist-300">{{ t(p.l) }}</span>
              <span class="flex flex-wrap gap-1">
                <RouterLink v-for="e in p.who" :key="e.slug" :to="`/c/${e.slug}`"><WrIcon :src="e.icon" :name="e.name" :size="26" round /></RouterLink>
              </span>
              <span v-if="p.k === 'cc'" class="ml-auto text-xs text-mist-400">{{ p.v }} {{ t('skills') }}</span>
            </div>
          </div>
        </section>
      </aside>
    </div>

    <ChampPicker ref="pickMe" :title="t('pickYours')" @pick="onPickMe" />
    <ChampPicker ref="pickEnemy" :title="t('pickEnemy')" :exclude="[...vs, meSlug].filter(Boolean)" @pick="onPickEnemy" />
  </section>
</template>
