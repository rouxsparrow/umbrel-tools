<script setup>
import { runeName } from '../store'
import { runeTip, vTip } from '../tip'
// wildriftcore named builds (Standard / Anti-tank / Safety ...) for one lane.
import { computed, ref } from 'vue'
import { queryRef } from '../queryRef'
import { t, laneName } from '../i18n'
import WrIcon from './WrIcon.vue'
import ItemRef from './ItemRef.vue'

const p = defineProps({ data: Object, lane: String })
const L = computed(() => p.data.lanes.find(x => x.lane === p.lane) || p.data.lanes[0])
const VAR = { standard: 'text-gold-300 border-gold-500/40', 'anti-tank': 'text-loss border-loss/40', safety: 'text-hex-300 border-hex-400/40', sustain: 'text-win border-win/40',
  bruiser: 'text-loss border-loss/40', 'vs-ad': 'text-hex-300 border-hex-400/40', 'vs-ap': 'text-hex-300 border-hex-400/40', utility: 'text-win border-win/40', poke: 'text-gold-300 border-gold-500/40', engage: 'text-loss border-loss/40' }
const vi = queryRef('wv', 0)
const variant = computed(() => L.value.variants[vi.value] || L.value.variants[0])
// translated label for the usual kinds; the page's own title when a lane has two of one kind
const label = (v) => {
  const dup = L.value.variants.filter(x => x.key === v.key).length > 1
  const k = 'wrc_' + v.key
  return !dup && t(k) !== k ? t(k) : (v.title || v.key)
}
</script>

<template>
  <!-- builds -->
  <div class="space-y-5">
    <p v-if="L.lane !== lane" class="text-xs text-mist-400">{{ t('wrcOtherLane') }} {{ laneName(L.lane) }}.</p>
    <div>
      <div class="mb-3 flex flex-wrap gap-2">
        <button v-for="(v, j) in L.variants" :key="j" @click="vi = j"
          class="rounded-xl border px-3 py-1.5 text-xs font-semibold uppercase tracking-wide transition"
          :class="[variant === v ? (VAR[v.key] || VAR.standard) + ' bg-white/[0.04]' : 'border-white/[0.06] text-mist-400 hover:text-mist-100']">{{ label(v) }}</button>
      </div>
      <div class="rounded-xl border border-white/[0.06] bg-ink-800/60 p-3.5">
        <div class="flex flex-wrap items-center gap-1.5">
          <template v-for="(it, i) in variant.refs" :key="i">
            <ItemRef :item="it" :size="44" /><span v-if="i < variant.refs.length - 1" class="text-mist-400/50">›</span>
          </template>
          <span v-if="variant.cost" class="ml-auto text-xs text-gold-300">{{ variant.cost.toLocaleString() }} {{ t('gold') }}</span>
        </div>
        <p class="mt-3 text-sm text-mist-300">{{ variant.desc }}</p>
        <div class="mt-3 flex flex-wrap items-center gap-2 text-xs">
          <span class="eyebrow">{{ t('wrcWhen') }}</span>
          <span v-for="w in variant.when" :key="w" class="rounded-full bg-white/[0.06] px-2 py-0.5 text-mist-200">{{ w }}</span>
        </div>
        <div v-if="variant.draftRefs?.length" class="mt-2 flex flex-wrap items-center gap-1.5 text-xs text-mist-400">
          {{ t('wrcDraft') }}
          <RouterLink v-for="d in variant.draftRefs" :key="d.name" :to="d.slug ? `/c/${d.slug}` : ''"><WrIcon :src="d.icon" :name="d.name" :size="22" round /></RouterLink>
          <span v-if="variant.note" class="ml-1">· {{ variant.note }}</span>
        </div>
      </div>
    </div>

    <div v-if="L.situational.length">
      <div class="eyebrow mb-2">{{ t('wrcSituational') }}</div>
      <div class="grid gap-2 sm:grid-cols-2">
        <div v-for="(s, i) in L.situational" :key="i" class="flex items-center gap-2.5 rounded-xl bg-ink-800/60 p-2">
          <ItemRef :item="s.ref" :size="34" />
          <div class="min-w-0 text-xs">
            <div class="font-semibold text-mist-100">{{ s.ref.name }}</div>
            <div class="text-mist-400">{{ s.when }}<span v-if="s.insteadRef"> · {{ t('wrcInstead') }} {{ s.insteadRef.name }}</span></div>
          </div>
        </div>
      </div>
    </div>

    <div v-if="L.vs.length">
      <div class="eyebrow mb-2">{{ t('wrcVs') }}</div>
      <div class="space-y-1.5">
        <div v-for="(x, i) in L.vs" :key="i" class="flex items-center gap-2.5 text-sm">
          <RouterLink :to="x.foeRef.slug ? `/c/${x.foeRef.slug}` : ''"><WrIcon :src="x.foeRef.icon" :name="x.foe" :size="28" round /></RouterLink>
          <span class="w-24 truncate font-medium text-mist-100">{{ x.foe }}</span>
          <span class="flex-1 truncate text-xs text-mist-400">{{ x.why }}</span>
          <ItemRef :item="x.ref" :size="28" />
        </div>
      </div>
    </div>

    <div class="grid gap-4 border-t border-white/[0.06] pt-4 sm:grid-cols-[1fr_auto]">
      <div>
        <div class="eyebrow mb-2">{{ t('runes') }}</div>
        <div class="space-y-1.5">
          <div v-for="(r, i) in data.runes" :key="r.name" class="flex items-start gap-2.5">
            <WrIcon v-tip="runeTip(r)" :src="r.icon" :name="r.name" :size="i ? 26 : 32" round class="cursor-help bg-transparent ring-0" />
            <div class="text-xs"><b class="text-mist-100">{{ runeName(r) }}</b> <span class="text-mist-400">— {{ r.why }}</span></div>
          </div>
        </div>
        <div v-if="data.sitRunes.length" class="mt-3 flex flex-wrap gap-2">
          <span v-for="(x, i) in data.sitRunes" :key="i" class="chip !cursor-default !py-1 text-xs">{{ x.ctx }}: {{ x.from }} → {{ x.to }}</span>
        </div>
      </div>
      <div v-if="data.skillPrio.length">
        <div class="eyebrow mb-2">{{ t('skillOrder') }}</div>
        <div class="flex items-center gap-1.5 font-display text-xl font-bold text-gold-300">
          <template v-for="(k, i) in data.skillPrio" :key="k">{{ k }}<span v-if="i < data.skillPrio.length - 1" class="text-mist-400/50">›</span></template>
        </div>
      </div>
    </div>
  </div>

</template>
