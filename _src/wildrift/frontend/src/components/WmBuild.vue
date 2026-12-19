<script setup>
import { runeName } from '../store'
import { spellTip } from '../tip'
// wr-meta.com build for one lane: spells, start, boots (with T3 upgrades), core, example build with item
// alternatives, rune page with alternatives, and the guide's build tips (English).
import { computed, ref } from 'vue'
import { queryRef } from '../queryRef'
import { db, itemName } from '../store'
import { t } from '../i18n'
import { vTip } from '../tip'
import WrIcon from './WrIcon.vue'
import ItemRef from './ItemRef.vue'
import RuneBoard from './RuneBoard.vue'

const p = defineProps({ data: Object })
const runes = computed(() => {
  const r = p.data.runes || {}
  return [r.keystone, ...(r.paths || []).flatMap(x => x.runes)].filter(Boolean)
})
const runeAlts = computed(() => runes.value.filter(r => (r.alts || []).length))
const example = computed(() => (p.data.example || []).filter(x => !x.join))
const swaps = computed(() => example.value.filter(x => (x.alts || []).length))
const tips = computed(() => [...(p.data.itemTips || []), ...((p.data.runes || {}).tips || [])])
const showTips = queryRef('wmtips', false)
const JOIN = { '↔': 'wmOr', '→': 'wmUp', '+': null }
const itemTip = x => (x.tip || x.effect ? { title: itemName(x), icon: x.icon, sub: x.effect, text: x.tip } : null)
const runeTip = r => ({ title: runeName(r), icon: r.icon, sub: r.short, text: r.tip || r.desc })
</script>

<template>
  <div class="space-y-4">
    <div class="grid gap-4 xl:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]">
      <div class="rounded-2xl border border-white/[0.05] bg-ink-800/40 p-3.5">
        <div class="eyebrow mb-3">{{ t('runes') }}</div>
        <RuneBoard v-if="db.runeLayout" :runes="runes" />
        <div v-else class="flex flex-wrap gap-2">
          <WrIcon v-for="(r, i) in runes" :key="r.name" v-tip="runeTip(r)" :src="r.icon" :name="r.name" :size="i ? 30 : 40" round class="cursor-help" />
        </div>
        <div v-if="runeAlts.length" class="mt-4 space-y-1.5 border-t border-white/[0.06] pt-3">
          <div class="eyebrow mb-1">{{ t('wmAlts') }}</div>
          <div v-for="r in runeAlts" :key="r.name" class="flex flex-wrap items-center gap-1.5 text-xs text-mist-400">
            <WrIcon v-tip="runeTip(r)" :src="r.icon" :name="r.name" :size="26" round class="cursor-help" />
            <span>→</span>
            <WrIcon v-for="a in r.alts" :key="a.name" v-tip="runeTip(a)" :src="a.icon" :name="a.name" :size="26" round class="cursor-help" />
            <span class="text-mist-300">{{ r.alts.map(runeName).join(', ') }}</span>
          </div>
        </div>
      </div>

      <div class="grid content-start gap-3">
        <div v-if="(data.spells || []).length" class="rounded-2xl border border-white/[0.05] bg-ink-800/40 p-3.5">
          <div class="eyebrow mb-2.5">{{ t('spells') }}</div>
          <div class="flex gap-2">
            <WrIcon v-for="s in data.spells" :key="s.name" v-tip="spellTip(s, s.tip)" :src="s.icon" :name="s.name" :size="48" class="cursor-help" />
          </div>
        </div>
        <div class="grid grid-cols-2 gap-3">
          <div v-if="(data.start || []).length" class="rounded-2xl border border-white/[0.05] bg-ink-800/40 p-3.5">
            <div class="eyebrow mb-2.5">{{ t('start') }}</div>
            <div class="flex flex-wrap gap-1.5">
              <ItemRef v-for="(it, i) in data.start.filter(x => !x.join)" :key="i" v-tip="itemTip(it)" :notitle="!!itemTip(it)" :notip="!!itemTip(it)" :item="it" :size="48" />
            </div>
          </div>
          <div v-if="(data.core || []).length" class="rounded-2xl border border-white/[0.05] bg-ink-800/40 p-3.5">
            <div class="eyebrow mb-2.5">{{ t('core') }}</div>
            <div class="flex flex-wrap gap-1.5">
              <ItemRef v-for="(it, i) in data.core.filter(x => !x.join)" :key="i" v-tip="itemTip(it)" :notitle="!!itemTip(it)" :notip="!!itemTip(it)" :item="it" :size="48" />
            </div>
          </div>
        </div>
        <div v-if="(data.boots || []).length" class="rounded-2xl border border-white/[0.05] bg-ink-800/40 p-3.5">
          <div class="eyebrow mb-2.5">{{ t('boots') }}</div>
          <div class="flex flex-wrap items-center gap-1.5">
            <template v-for="(x, i) in data.boots" :key="i">
              <span v-if="x.join" class="px-0.5 text-[0.6875rem] text-mist-400">{{ JOIN[x.join] ? t(JOIN[x.join]) : x.join }}</span>
              <ItemRef v-else v-tip="itemTip(x)" :notitle="!!itemTip(x)" :notip="!!itemTip(x)" :item="x" :size="44" />
            </template>
          </div>
        </div>
        <div v-if="example.length" class="rounded-2xl border border-white/[0.05] bg-ink-800/40 p-3.5">
          <div class="eyebrow mb-2.5">{{ t('final') }}</div>
          <div class="grid grid-cols-6 gap-1.5">
            <div v-for="(it, i) in example" :key="i" class="relative">
              <ItemRef v-tip="itemTip(it)" :notitle="!!itemTip(it)" :notip="!!itemTip(it)" :item="it" fluid />
              <span v-if="(it.alts || []).length" class="pointer-events-none absolute -right-1 -top-1 rounded-full bg-cyan-500/90 px-1 text-[0.5625rem] font-bold leading-4 text-ink-950">⇄{{ it.alts.length }}</span>
            </div>
          </div>
          <div v-if="swaps.length" class="mt-3 space-y-2 border-t border-white/[0.06] pt-3">
            <div class="eyebrow">{{ t('wmAlts') }}</div>
            <div v-for="x in swaps" :key="x.name" class="flex flex-wrap items-center gap-1.5">
              <ItemRef :item="x" :size="30" />
              <span class="text-xs text-mist-400">→</span>
              <ItemRef v-for="a in x.alts" :key="a.name" v-tip="itemTip(a)" :notitle="!!itemTip(a)" :notip="!!itemTip(a)" :item="a" :size="30" />
            </div>
          </div>
        </div>
      </div>
    </div>

    <div v-if="tips.length" class="rounded-2xl border border-white/[0.05] bg-ink-800/30 p-3.5">
      <button type="button" @click="showTips = !showTips" class="flex w-full items-center justify-between text-left">
        <span class="eyebrow">{{ t('wmTips') }}</span>
        <span class="text-xs text-mist-400">{{ showTips ? '▲' : '▼' }}</span>
      </button>
      <div v-if="showTips" class="mt-2 space-y-2 text-sm leading-relaxed text-mist-300">
        <p v-for="(x, i) in tips" :key="i">{{ x }}</p>
      </div>
    </div>
  </div>
</template>
