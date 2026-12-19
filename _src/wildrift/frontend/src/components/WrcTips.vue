<script setup>
// "Mechanics & tips", a tab per source. wildriftcore: combo cards with ability icons, tips, mistakes, interactions,
// FAQ. wr-meta: its free combo, lane tips against the champion (laning, strategy, power spikes), strengths and
// weaknesses.
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { t, laneName } from '../i18n'
import { lang } from '../store'
import WrIcon from './WrIcon.vue'
import WmText from './WmText.vue'
import { skillTip, vTip } from '../tip'

const p = defineProps({ data: Object, wm: Object, lane: String, champ: Object })
const wmLane = computed(() => p.wm?.lanes?.[p.lane] || Object.values(p.wm?.lanes || {})[0] || {})
const hasWm = computed(() => !!(p.wm && ((p.wm.combos || []).length || (wmLane.value.tips || []).length || (wmLane.value.proscons || []).length)))
const SRC = computed(() => [['wrc', 'wildriftcore', !!p.data], ['wm', 'wr-meta', hasWm.value]].filter(x => x[2]))
// the chosen tab is kept in the URL (?tips=wm) so it survives a trip to an item page and back
const route = useRoute(), router = useRouter()
const pick = computed({
  get: () => route.query.tips || null,
  set: v => router.replace({ query: { ...route.query, tips: v } }),
})
const src = computed(() => (SRC.value.some(x => x[0] === pick.value) ? pick.value : SRC.value[0]?.[0]))
const DIFF = { hard: ['wrcLvl3', 'border-loss/50 text-loss'], medium: ['wrcLvl2', 'border-gold-500/50 text-gold-300'], easy: ['wrcLvl1', 'border-white/15 text-mist-200'] }
// "LANING AGAINST SWAIN" -> localized heading
const cardTitle = x => {
  const n = p.champ?.name || ''
  const M = [[/^LANING AGAINST/, 'wmLaning'], [/^STRATEGY VS/, 'wmStrategy'], [/POWER SPIKES$/, 'wmSpikes'],
    [/^STRENGTHS/, 'wmStrengths'], [/^WEAKNESSES/, 'wmWeak']]
  const hit = M.find(([re]) => re.test(x.title))
  return hit ? t(hit[1]).replace('{n}', n) : x.title
}
const TONE = { positive: 'text-win', negative: 'text-loss' }
const skillIcon = computed(() => Object.fromEntries((p.champ?.wl?.skills || []).map(s => [s.key.toUpperCase(), s])))
const LVL = { 1: ['wrcLvl1', 'border-white/15 text-mist-200'], 2: ['wrcLvl2', 'border-gold-500/50 text-gold-300'], 3: ['wrcLvl3', 'border-loss/50 text-loss'] }
const KEYCLS = { Q: 'text-sky-400', W: 'text-violet-400', E: 'text-emerald-400', R: 'text-gold-300' }
</script>

<template>
  <section v-if="SRC.length" class="panel p-4 sm:p-5">
    <div class="mb-4 flex flex-wrap items-center justify-between gap-2">
      <h2 class="panel-title">{{ t('wrcTips') }}</h2>
      <div v-if="SRC.length > 1" class="flex gap-1 rounded-xl bg-ink-900/70 p-1">
        <button v-for="[k, name] in SRC" :key="k" @click="pick = k"
          class="rounded-lg px-3 py-1 text-xs font-semibold transition" :class="src === k ? 'bg-gold-500/15 text-gold-300' : 'text-mist-400 hover:text-mist-100'">{{ name }}</button>
      </div>
    </div>
    <p v-if="src === 'wrc'" class="-mt-2 mb-4 text-[0.6875rem] text-mist-400">
      <a :href="data.source + 'tips/'" target="_blank" rel="noopener" class="hover:text-gold-300">wildriftcore · {{ data.updated }} ↗</a>
    </p>
    <p v-else class="-mt-2 mb-4 text-[0.6875rem] text-mist-400">wr-meta · {{ laneName(lane) }}<template v-if="lang === 'vi' && !champ?.wmVi"> · {{ t('wmEnglish') }}</template></p>

    <div v-if="src === 'wm'" class="space-y-5 text-sm">
      <div v-if="(wm.combos || []).length">
        <div class="eyebrow mb-2">{{ t('wrcCombos') }}</div>
        <div class="space-y-3">
          <div v-for="(cb, i) in wm.combos" :key="i" class="rounded-xl border border-white/[0.06] bg-ink-800/60 p-3.5">
            <div class="flex flex-wrap items-center gap-2">
              <h3 class="font-display text-sm font-bold uppercase tracking-wide text-hex-300">{{ cb.name }}</h3>
              <span v-if="DIFF[cb.difficulty]" class="rounded-full border px-2 py-0.5 text-[0.625rem] font-semibold uppercase tracking-wide" :class="DIFF[cb.difficulty][1]">{{ t(DIFF[cb.difficulty][0]) }}</span>
            </div>
            <div class="mt-3 flex flex-wrap items-start gap-1.5">
              <template v-for="(st, j) in cb.steps" :key="j">
                <div class="flex w-12 flex-col items-center gap-1">
                  <span class="text-[0.625rem] text-mist-400">{{ j + 1 }}</span>
                  <WrIcon v-tip="skillTip(champ, st.key)" :src="st.icon" :name="st.key" :size="40" />
                  <span class="text-[0.6875rem] font-bold" :class="KEYCLS[st.key[0]] || 'text-mist-200'">{{ st.key }}</span>
                </div>
                <span v-if="j < cb.steps.length - 1" class="mt-7 text-hex-300/60">→</span>
              </template>
            </div>
            <div class="mt-3 space-y-2 border-t border-white/[0.06] pt-3 text-xs leading-relaxed text-mist-300">
              <WmText v-for="(x, k) in cb.text" :key="k" :text="x" />
            </div>
          </div>
        </div>
      </div>
      <div v-if="(wmLane.proscons || []).length" class="grid gap-3 sm:grid-cols-2">
        <div v-for="c in wmLane.proscons" :key="c.title" class="rounded-xl bg-ink-800/60 p-3.5">
          <div class="eyebrow mb-2" :class="TONE[c.tone]">{{ cardTitle(c) }}</div>
          <div class="space-y-2 text-xs leading-relaxed text-mist-300"><WmText v-for="(x, k) in c.text" :key="k" :text="x" /></div>
        </div>
      </div>
      <div v-for="c in wmLane.tips || []" :key="c.title" class="rounded-xl bg-ink-800/60 p-3.5">
        <div class="eyebrow mb-2 text-gold-300">{{ cardTitle(c) }}</div>
        <div class="space-y-2 text-xs leading-relaxed text-mist-300"><WmText v-for="(x, k) in c.text" :key="k" :text="x" /></div>
      </div>
    </div>

    <div v-else-if="src === 'wrc'" class="space-y-5 text-sm">
      <div v-if="data.tips.combos.length">
        <div class="eyebrow mb-2">{{ t('wrcCombos') }}</div>
        <div class="space-y-3">
          <div v-for="(cb, i) in data.tips.combos" :key="i" class="rounded-xl border border-white/[0.06] bg-ink-800/60 p-3.5">
            <template v-if="typeof cb === 'object'">
              <div class="flex flex-wrap items-center gap-2">
                <h3 class="font-display text-sm font-bold uppercase tracking-wide text-hex-300">{{ cb.title }}</h3>
                <span class="rounded-full border px-2 py-0.5 text-[0.625rem] font-semibold uppercase tracking-wide" :class="LVL[cb.lvl]?.[1]">{{ t(LVL[cb.lvl]?.[0] || 'wrcLvl1') }}</span>
              </div>
              <div class="mt-3 flex flex-wrap items-start gap-1.5">
                <template v-for="(st, j) in cb.steps" :key="j">
                  <div class="flex w-12 flex-col items-center gap-1">
                    <span class="text-[0.625rem] text-mist-400">{{ j + 1 }}</span>
                    <WrIcon v-if="skillIcon[st] || cb.spellIcons?.[st]" :src="skillIcon[st]?.icon || cb.spellIcons[st]" :name="skillIcon[st]?.name || st" :size="40" v-tip="skillTip(champ, st) || { title: st }" />
                    <span v-else class="grid h-10 w-10 place-items-center rounded-lg border border-white/10 bg-ink-900 text-base text-mist-300">{{ st === 'AA' ? '⚔' : st === 'Minion' ? '◆' : '•' }}</span>
                    <span class="text-[0.6875rem] font-bold" :class="KEYCLS[st] || 'text-mist-200'">{{ st === 'Minion' ? t('wrcMinion') : st }}</span>
                  </div>
                  <span v-if="j < cb.steps.length - 1" class="mt-7 text-hex-300/60">→</span>
                </template>
              </div>
              <p class="mt-3 border-t border-white/[0.06] pt-3 text-xs leading-relaxed text-mist-300">{{ cb.desc }}</p>
            </template>
            <p v-else class="text-xs text-mist-300">{{ cb }}</p>
          </div>
        </div>
      </div>
      <div v-for="[k, l, cls] in [['tips', 'wrcMech', 'text-gold-300'], ['mistakes', 'wrcMistakes', 'text-loss']]" :key="k">
        <div class="eyebrow mb-2">{{ t(l) }}</div>
        <ul class="space-y-2">
          <li v-for="(x, i) in data.tips[k]" :key="i" class="rounded-xl bg-ink-800/60 p-2.5 text-xs leading-relaxed text-mist-300"><b v-if="x.t" :class="cls">{{ x.t }}: </b>{{ x.d }}</li>
        </ul>
      </div>
      <div v-if="data.tips.interactions.length">
        <div class="eyebrow mb-2">{{ t('wrcInter') }}</div>
        <ul class="list-disc space-y-1 pl-5 text-xs leading-relaxed text-mist-300"><li v-for="(x, i) in data.tips.interactions" :key="i">{{ x }}</li></ul>
      </div>
      <div v-if="data.tips.faq.length">
        <div class="eyebrow mb-2">FAQ</div>
        <details v-for="f in data.tips.faq" :key="f.q" class="border-b border-white/[0.05] py-2 text-xs">
          <summary class="cursor-pointer font-medium text-mist-100">{{ f.q }}</summary>
          <p class="mt-1.5 leading-relaxed text-mist-300">{{ f.a }}</p>
        </details>
      </div>
    </div>
  </section>
</template>
