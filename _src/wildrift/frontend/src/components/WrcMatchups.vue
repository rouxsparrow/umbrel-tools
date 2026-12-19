<script setup>
// wildriftcore counters and duo synergies, in one panel with two tabs.
import { computed, ref } from 'vue'
import { queryRef } from '../queryRef'
import { t } from '../i18n'
import WrIcon from './WrIcon.vue'

const p = defineProps({ data: Object })
const tab = queryRef('mu', 'counters')
const TIERS = [['hard', 'wrcHard', 'text-loss'], ['unfavorable', 'wrcUnfav', 'text-loss/80'], ['skill', 'wrcSkill', 'text-mist-300'], ['favorable', 'wrcFav', 'text-win']]
const groups = computed(() => TIERS.map(([k, l, cls]) => ({ k, l, cls, list: p.data.counters.list.filter(x => x.tier === k) })).filter(g => g.list.length))
const open = ref(null)
const toggle = k => (open.value = open.value === k ? null : k)
const edgeTxt = e => (e > 0 ? '+' + e : e < 0 ? '−' + -e : '±0')
</script>

<template>
  <section class="panel p-4 sm:p-5">
    <div class="mb-3 flex flex-wrap items-center justify-between gap-2">
      <div class="flex gap-1.5">
        <button v-for="[k, l] in [['counters', 'wrcCounters'], ['duos', 'wrcDuos']]" :key="k" @click="tab = k" class="chip" :class="tab === k && 'chip-on'">{{ t(l) }}</button>
      </div>
      <a :href="data.source + (tab === 'duos' ? 'synergies/' : 'counters/')" target="_blank" rel="noopener" class="text-[0.6875rem] text-mist-400 hover:text-gold-300">wildriftcore · {{ data.updated }} ↗</a>
    </div>
    <!-- counters -->
    <div v-if="tab === 'counters'" class="space-y-4">
      <p v-if="data.counters.keyItem" class="text-sm text-mist-300"><span class="eyebrow mr-2">{{ t('wrcKeyItem') }}</span>{{ data.counters.keyItem }}</p>
      <div v-for="g in groups" :key="g.k">
        <div class="eyebrow mb-2" :class="g.cls">{{ t(g.l) }} · {{ g.list.length }}</div>
        <!-- compact portrait grid; tap one to open its notes under the group -->
        <div class="grid grid-cols-[repeat(auto-fill,minmax(72px,1fr))] gap-1.5 sm:grid-cols-[repeat(auto-fill,96px)]">
          <button v-for="x in g.list" :key="x.name" @click="toggle(x.name)" :title="x.name"
            class="group relative flex min-w-0 flex-col items-center gap-1 rounded-lg p-1 transition"
            :class="open === x.name ? 'bg-gold-500/10 ring-1 ring-gold-500/50' : 'hover:bg-white/[0.04]'">
            <WrIcon :src="x.ref.icon" :name="x.name" :size="60" round />
            <span class="absolute right-0.5 top-0.5 rounded px-1 font-display text-xs font-bold leading-4"
              :class="x.edge > 0 ? 'bg-loss/20 text-loss' : x.edge < 0 ? 'bg-win/20 text-win' : 'bg-white/10 text-mist-300'">{{ edgeTxt(x.edge) }}</span>
            <span class="w-full truncate text-center text-sm font-medium leading-tight text-mist-200 group-hover:text-mist-100">{{ x.name }}</span>
          </button>
        </div>
        <template v-for="x in g.list" :key="'d' + x.name">
          <div v-if="open === x.name" class="mt-2 space-y-2 rounded-xl bg-ink-800/60 p-3 text-xs leading-relaxed">
            <div class="flex flex-wrap items-center gap-2">
              <span class="text-sm font-semibold text-mist-100">{{ x.name }}</span>
              <span class="font-display font-bold" :class="x.edge > 0 ? 'text-loss' : x.edge < 0 ? 'text-win' : 'text-mist-300'">{{ edgeTxt(x.edge) }}</span>
              <span v-for="tg in x.tags" :key="tg" class="rounded bg-white/[0.06] px-1.5 py-0.5 text-[0.625rem] text-mist-300">{{ tg }}</span>
              <RouterLink v-if="x.ref.slug" :to="`/matchup?me=${data.slug}&vs=${x.ref.slug}`" class="ml-auto text-gold-300 hover:underline">⚔ {{ t('matchup') }}</RouterLink>
            </div>
            <p v-if="x.key" class="text-mist-200"><b class="text-gold-300">{{ t('wrcKey') }}:</b> {{ x.key }}</p>
            <p v-if="x.how" class="text-mist-300"><b class="text-mist-100">{{ t('wrcHow') }}:</b> {{ x.how }}</p>
          </div>
        </template>
      </div>
      <p class="text-[0.6875rem] text-mist-400">{{ t('wrcEdgeNote') }}</p>
    </div>

    <!-- duos -->
    <div v-else class="space-y-5">
      <div class="space-y-2">
        <div v-for="d in data.synergies.duos" :key="d.name" class="rounded-xl bg-ink-800/60 p-3">
          <div class="flex items-center gap-3">
            <RouterLink :to="d.ref.slug ? `/c/${d.ref.slug}` : ''"><WrIcon :src="d.ref.icon" :name="d.name" :size="36" round /></RouterLink>
            <div class="min-w-0 flex-1">
              <div class="font-medium text-mist-100">{{ d.name }}</div>
              <div class="text-[0.6875rem] text-mist-400">{{ d.badges.join(' · ') }}</div>
            </div>
            <span class="grid h-7 w-7 place-items-center rounded-lg font-display font-bold" :class="d.tier === 'S' ? 'bg-gold-500/20 text-gold-300' : d.tier === 'A' ? 'bg-win/15 text-win' : 'bg-white/[0.06] text-mist-300'">{{ d.tier }}</span>
          </div>
          <p class="mt-2 text-xs leading-relaxed text-mist-300">{{ d.why }}</p>
          <div v-if="d.combo.length" class="mt-2 flex flex-wrap items-center gap-1 text-[0.6875rem]">
            <span class="eyebrow mr-1">Combo</span>
            <template v-for="(s, i) in d.combo" :key="i"><span class="rounded bg-white/[0.06] px-1.5 py-0.5 text-mist-200">{{ s }}</span><span v-if="i < d.combo.length - 1" class="text-mist-400/50">→</span></template>
          </div>
        </div>
      </div>
      <div v-for="[k, l, cls] in [['comps', 'wrcComps', 'text-win'], ['traps', 'wrcTraps', 'text-loss']]" :key="k">
        <template v-if="data.synergies[k].length">
          <div class="eyebrow mb-2" :class="cls">{{ t(l) }}</div>
          <div class="space-y-2">
            <div v-for="x in data.synergies[k]" :key="x.h" class="rounded-xl border border-white/[0.05] p-3 text-xs leading-relaxed">
              <div class="mb-1 font-semibold text-mist-100">{{ x.h }}</div>
              <p class="text-mist-300">{{ x.p }}</p>
              <p v-if="x.how" class="mt-1 text-mist-400"><b class="text-mist-200">{{ t('wrcHow') }}:</b> {{ x.how }}</p>
            </div>
          </div>
        </template>
      </div>
    </div>

  </section>
</template>
