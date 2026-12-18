<script setup>
// wildriftcore "Mechanics & tips": combo cards with ability icons, tips, mistakes, interactions, FAQ.
import { computed } from 'vue'
import { t } from '../i18n'
import WrIcon from './WrIcon.vue'

const p = defineProps({ data: Object, champ: Object })
const skillIcon = computed(() => Object.fromEntries((p.champ?.wl?.skills || []).map(s => [s.key.toUpperCase(), s])))
const LVL = { 1: ['wrcLvl1', 'border-white/15 text-mist-200'], 2: ['wrcLvl2', 'border-gold-500/50 text-gold-300'], 3: ['wrcLvl3', 'border-loss/50 text-loss'] }
const KEYCLS = { Q: 'text-sky-400', W: 'text-violet-400', E: 'text-emerald-400', R: 'text-gold-300' }
</script>

<template>
  <section class="panel p-4 sm:p-5">
    <div class="mb-4 flex items-baseline justify-between gap-2">
      <h2 class="panel-title">{{ t('wrcTips') }}</h2>
      <a :href="data.source + 'tips/'" target="_blank" rel="noopener" class="text-[0.6875rem] text-mist-400 hover:text-gold-300">wildriftcore · {{ data.updated }} ↗</a>
    </div>
    <div class="space-y-5 text-sm">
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
                    <WrIcon v-if="skillIcon[st] || cb.spellIcons?.[st]" :src="skillIcon[st]?.icon || cb.spellIcons[st]" :name="skillIcon[st]?.name || st" :size="40" :title="skillIcon[st]?.name || st" />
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
