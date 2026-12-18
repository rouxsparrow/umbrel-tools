<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { db, getJSON, norm, lang, itemBy, itemName } from '../store'
import { t, L, LANES, laneName, statName, timeName, TIMES } from '../i18n'
import PatchBadge from '../components/PatchBadge.vue'
import WrIcon from '../components/WrIcon.vue'
import ItemDetail from '../components/ItemDetail.vue'

const route = useRoute(), router = useRouter()
const f = ref(JSON.parse(sessionStorage.getItem('wr-ifilter') || 'null') || { q: '', lane: '', time: '', stat: [], sort: 'name', hideComp: true })
watch(f, v => sessionStorage.setItem('wr-ifilter', JSON.stringify(v)), { deep: true })
const STATS = ['ad', 'ap', 'crit', 'as', 'armorpen', 'magicpen', 'hp', 'armor', 'mr', 'haste', 'lifesteal', 'ms', 'mana', 'healshield']
const showFilters = ref(false)
const nFilters = computed(() => (f.value.lane ? 1 : 0) + (f.value.time ? 1 : 0) + f.value.stat.length)
const toggleStat = s => { const i = f.value.stat.indexOf(s); i >= 0 ? f.value.stat.splice(i, 1) : f.value.stat.push(s) }

const list = computed(() => {
  const nq = norm(f.value.q)
  const out = db.items.filter(i =>
    (!f.value.hideComp || !i.component || nq) &&
    (!f.value.lane || i.lanes.includes(f.value.lane)) &&
    (!f.value.time || i.time === f.value.time) &&
    f.value.stat.every(s => i.groups.includes(s)) &&
    (!nq || norm(i.kw).includes(nq) || norm(i.name).includes(nq) || norm(i.nameVi || '').includes(nq)))
  const s = f.value.sort
  return out.sort(s === 'cost' ? (a, b) => (b.cost || 0) - (a.cost || 0) : s === 'recent' ? (a, b) => (b.recent || '').localeCompare(a.recent || '') : (a, b) => itemName(a).localeCompare(itemName(b), 'vi'))
})
const short = i => i.summary ? (lang.value === 'vi' && i.summary.vi ? i.summary.vi : i.summary.en) : ''

// compare tray
const cmp = ref([])
const toggleCmp = s => { const i = cmp.value.indexOf(s); i >= 0 ? cmp.value.splice(i, 1) : cmp.value.length < 3 && cmp.value.push(s) }
const cmpOpen = ref(false)
const cmpDocs = ref([])
async function openCompare() { cmpDocs.value = await Promise.all(cmp.value.map(s => getJSON(`/api/items/${s}`))); cmpOpen.value = true }
const cmpRows = computed(() => {
  const keys = [...new Set(cmpDocs.value.flatMap(d => Object.keys(d.stats || {})))]
  const num = v => { const m = String(v || '').match(/-?\d+(\.\d+)?/); return m ? parseFloat(m[0]) : null }
  return [{ k: t('cost'), vals: cmpDocs.value.map(d => d.cost) }, ...keys.map(k => ({ k, vals: cmpDocs.value.map(d => (d.stats || {})[k]) }))]
    .map(r => { const ns = r.vals.map(num); const best = Math.max(...ns.filter(x => x != null)); return { ...r, best: r.k === t('cost') ? null : best, ns } })
})

// item modal from the route
const doc = ref(null)
watch(() => route.params.slug, async s => { doc.value = s ? await getJSON(`/api/items/${s}`).catch(() => null) : null }, { immediate: true })
const close = () => (window.history.state?.back ? router.back() : router.push('/items'))
const onKey = e => { if (e.key === 'Escape') { if (doc.value) close(); else cmpOpen.value = false } }
onMounted(() => window.addEventListener('keydown', onKey))
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))
watch(doc, d => { document.body.style.overflow = d || cmpOpen.value ? 'hidden' : '' })
watch(cmpOpen, o => { document.body.style.overflow = o || doc.value ? 'hidden' : '' })
onBeforeUnmount(() => { document.body.style.overflow = '' })
</script>

<template>
  <section>
    <div class="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <div class="eyebrow mb-1">Patch {{ db.meta.patch }} · {{ list.length }} {{ t('results') }}</div>
        <h1 class="font-display text-3xl font-bold uppercase tracking-wide text-mist-100 sm:text-4xl">{{ t('items') }}</h1>
      </div>
      <div class="flex items-center gap-3">
        <label class="flex items-center gap-2 text-sm text-mist-400"><input type="checkbox" v-model="f.hideComp" class="accent-gold-500" />{{ t('hideComponents') }}</label>
        <select v-model="f.sort" class="rounded-lg border border-white/10 bg-ink-800 px-2.5 py-1.5 text-sm text-mist-100 outline-none">
          <option value="name">{{ t('name') }}</option><option value="cost">{{ t('cost') }}</option><option value="recent">{{ t('recent') }}</option>
        </select>
      </div>
    </div>

    <div class="panel mb-5 space-y-3 p-3 sm:p-4">
      <div class="flex gap-2">
        <input v-model="f.q" :placeholder="lang === 'en' ? 'Search name, stat, champion who builds it…' : 'Tìm tên, chỉ số, tướng hay lên…'" class="h-10 min-w-0 flex-1 rounded-xl border border-white/[0.08] bg-ink-800 px-4 text-sm text-mist-100 outline-none placeholder:text-mist-400 focus:border-gold-500/50" />
        <button @click="showFilters = !showFilters" class="chip shrink-0 md:hidden" :class="nFilters && 'chip-on'">{{ t('filters') }}<span v-if="nFilters"> ({{ nFilters }})</span></button>
      </div>
      <div :class="showFilters ? 'space-y-3' : 'hidden'" class="md:block md:space-y-3">
      <div class="flex flex-wrap items-center gap-1.5">
        <span class="eyebrow mr-1 w-16">{{ t('lane') }}</span>
        <button class="chip !py-1" :class="!f.lane && 'chip-on'" @click="f.lane = ''">{{ t('all') }}</button>
        <button v-for="l in LANES" :key="l" class="chip !py-1" :class="f.lane === l && 'chip-on'" @click="f.lane = f.lane === l ? '' : l">{{ laneName(l) }}</button>
      </div>
      <div class="flex flex-wrap items-center gap-1.5">
        <span class="eyebrow mr-1 w-16">{{ t('timing') }}</span>
        <button v-for="x in TIMES" :key="x" class="chip !py-1" :class="f.time === x && 'chip-on'" @click="f.time = f.time === x ? '' : x">{{ timeName(x) }}</button>
      </div>
      <div class="flex flex-wrap items-center gap-1.5">
        <span class="eyebrow mr-1 w-16">{{ t('statFilter') }}</span>
        <button v-for="s in STATS" :key="s" class="chip !py-1" :class="f.stat.includes(s) && 'chip-on'" @click="toggleStat(s)">{{ statName(s) }}</button>
      </div>
      </div>
    </div>

    <div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      <RouterLink v-for="i in list" :key="i.slug" :to="`/items/${i.slug}`"
        class="group panel relative flex gap-3 p-3 transition hover:-translate-y-0.5 hover:border-white/15">
        <WrIcon :src="i.icon" :name="i.name" :size="52" class="rounded-xl group-hover:ring-gold-400/60" />
        <div class="min-w-0 flex-1">
          <div class="flex items-baseline gap-2 pr-6">
            <span class="truncate font-semibold text-mist-100">{{ itemName(i) }}</span>
            <PatchBadge v-if="db.meta.latestPatch?.items[i.slug]" :type="db.meta.latestPatch.items[i.slug]" small class="self-center" />
            <span class="shrink-0 text-xs font-semibold text-gold-300">{{ i.cost }}</span>
          </div>
          <div class="mb-1 flex flex-wrap gap-1 text-[0.625rem]">
            <span v-if="i.time" class="rounded bg-hex-400/10 px-1.5 py-0.5 text-hex-300">{{ timeName(i.time) }}</span>
            <span v-for="g in i.groups.slice(0, 3)" :key="g" class="rounded bg-white/[0.05] px-1.5 py-0.5 text-mist-400">{{ statName(g) }}</span>
          </div>
          <p class="line-clamp-2 text-xs leading-relaxed text-mist-400">{{ short(i) }}</p>
        </div>
        <button @click.prevent="toggleCmp(i.slug)" :title="t('compare')"
          class="absolute right-2.5 top-2.5 grid h-5 w-5 place-items-center rounded border text-[0.6875rem] transition"
          :class="cmp.includes(i.slug) ? 'border-gold-400 bg-gold-500 text-ink-950' : 'border-white/15 text-transparent group-hover:text-mist-400'">✓</button>
      </RouterLink>
    </div>
    <p v-if="!list.length" class="py-12 text-center text-mist-400">{{ t('noData') }}</p>

    <!-- compare tray -->
    <Transition name="fade">
      <div v-if="cmp.length" class="fixed inset-x-0 bottom-20 z-30 mx-auto flex w-fit items-center gap-2 rounded-2xl border border-white/10 bg-ink-800/95 p-2 pl-3 shadow-2xl backdrop-blur md:bottom-6">
        <WrIcon v-for="s in cmp" :key="s" :src="itemBy[s]?.icon" :name="itemBy[s]?.name" :size="34" />
        <button @click="openCompare" :disabled="cmp.length < 2" class="ml-1 rounded-xl bg-gold-500 px-3 py-2 text-sm font-semibold text-ink-950 disabled:opacity-40">{{ t('compare') }} ({{ cmp.length }}/3)</button>
        <button @click="cmp = []" class="px-2 text-sm text-mist-400 hover:text-mist-100">{{ t('clear') }}</button>
      </div>
    </Transition>

    <Transition name="fade">
      <div v-if="cmpOpen" class="fixed inset-0 z-40 grid place-items-center bg-ink-950/75 p-3 backdrop-blur-sm" @mousedown.self="cmpOpen = false">
        <div class="panel max-h-[90dvh] w-full max-w-3xl overflow-auto bg-ink-850 p-4 sm:p-6">
          <div class="mb-4 flex items-center justify-between"><h2 class="panel-title">{{ t('compare') }}</h2><button @click="cmpOpen = false" class="chip">{{ t('close') }} ✕</button></div>
          <table class="w-full text-sm">
            <thead><tr><th></th><th v-for="d in cmpDocs" :key="d.slug" class="p-2 text-center align-bottom">
              <WrIcon :src="d.icon" :name="d.name" :size="48" class="mx-auto mb-1" /><div class="font-semibold text-mist-100">{{ itemName(d) }}</div></th></tr></thead>
            <tbody>
              <tr v-for="r in cmpRows" :key="r.k" class="border-t border-white/[0.06]">
                <td class="py-2 pr-2 text-mist-400">{{ r.k }}</td>
                <td v-for="(v, i) in r.vals" :key="i" class="py-2 text-center font-semibold" :class="r.best != null && r.ns[i] === r.best && r.vals.filter(x => x != null).length > 1 ? 'text-win' : 'text-mist-100'">{{ v ?? '–' }}</td>
              </tr>
              <tr class="border-t border-white/[0.06] align-top"><td class="py-2 pr-2 text-mist-400">{{ t('passives') }}</td>
                <td v-for="d in cmpDocs" :key="d.slug" class="p-2 text-xs text-mist-300"><div v-for="p in d.passives" :key="p.label" class="mb-2"><b class="text-hex-300">{{ p.label }}</b><br />{{ p.text }}</div></td></tr>
            </tbody>
          </table>
        </div>
      </div>
    </Transition>

    <!-- item modal -->
    <Transition name="fade">
      <div v-if="doc" class="fixed inset-0 z-40 flex items-end justify-center bg-ink-950/75 backdrop-blur-sm sm:items-center sm:p-4" @mousedown.self="close">
        <div class="panel relative max-h-[94dvh] w-full max-w-3xl overflow-y-auto rounded-b-none bg-ink-850 p-5 sm:rounded-2xl sm:p-7">
          <button @click="close" class="chip sticky top-0 z-10 float-right -mr-1 -mt-1 bg-ink-800/90 backdrop-blur">{{ t('close') }} ✕</button>
          <ItemDetail :item="doc" />
        </div>
      </div>
    </Transition>
  </section>
</template>
