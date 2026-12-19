<script setup>
// The floating card behind v-tip (see tip.js). Kept inside the viewport horizontally.
import { computed, ref, watch, nextTick } from 'vue'
import { tip } from '../tip'
import { t } from '../i18n'
const vw = () => (typeof window !== 'undefined' ? window.innerWidth : 1200)
const W = computed(() => Math.min(tip.when ? 460 : 320, vw() - 16))
// item cards are tall: once rendered, measure and place them below or above the icon, inside the viewport
const box = ref(null)
const fix = ref(null)
watch(() => [tip.open, tip.title, tip.when], async () => {
  fix.value = null
  if (!tip.open || !tip.when) return
  await nextTick()
  const h = box.value?.offsetHeight || 0, vh = window.innerHeight, vw = window.innerWidth, w = W.value
  if (tip.bottom + 8 + h <= vh - 8) fix.value = { y: tip.bottom + 8 }
  else if (tip.top - 8 - h >= 8) fix.value = { y: tip.top - 8 - h }
  else {
    // no room above or below: beside the icon, vertically centred on it and kept on screen
    const y = Math.max(8, Math.min((tip.top + tip.bottom) / 2 - h / 2, vh - h - 8))
    const x = tip.r + 12 + w <= vw - 8 ? tip.r + 12 : Math.max(8, tip.l - 12 - w)
    fix.value = { y, x }
  }
})
const left = computed(() => Math.max(8, Math.min(tip.x - W.value / 2, vw() - W.value - 8)))
</script>

<template>
  <div v-if="tip.open" ref="box" class="pointer-events-none fixed z-50 rounded-2xl border border-gold-500/40 bg-ink-950/95 p-3.5 shadow-2xl shadow-black/60 backdrop-blur"
    :style="fix ? { left: (fix.x ?? left) + 'px', top: fix.y + 'px', width: W + 'px' } : { left: left + 'px', top: tip.y + 'px', width: W + 'px', transform: tip.below ? 'none' : 'translateY(-100%)', visibility: tip.when ? 'hidden' : 'visible' }">
    <div class="flex items-center gap-3">
      <img v-if="tip.icon" :src="tip.icon" alt="" class="h-11 w-11 shrink-0 rounded-full ring-1 ring-gold-500/50" />
      <div class="min-w-0">
        <div class="font-display text-base font-bold uppercase leading-tight tracking-wide text-mist-100">{{ tip.title }}</div>
        <div v-if="tip.sub" class="text-xs text-gold-300">{{ tip.sub }}</div>
      </div>
    </div>
    <div v-if="tip.when" class="mt-2.5 border-t border-white/[0.08] pt-2.5">
      <div class="eyebrow mb-1.5 text-gold-300">{{ t('when') }}</div>
      <p v-for="(x, i) in tip.when.summary" :key="i" class="text-[0.8125rem] leading-relaxed" :class="i ? 'mt-1.5 text-mist-300' : 'text-mist-100'">{{ x }}</p>
      <div v-if="tip.when.buy.length || tip.when.avoid.length" class="mt-2.5 grid gap-3" :class="tip.when.buy.length && tip.when.avoid.length && 'grid-cols-2'">
        <div v-if="tip.when.buy.length">
          <div class="mb-1 text-[0.6875rem] font-bold uppercase tracking-wider text-win">✔ {{ t('buy') }}</div>
          <ul class="space-y-1 text-xs leading-relaxed text-mist-200"><li v-for="x in tip.when.buy" :key="x" class="flex gap-1.5"><span class="text-win">•</span>{{ x }}</li></ul>
        </div>
        <div v-if="tip.when.avoid.length">
          <div class="mb-1 text-[0.6875rem] font-bold uppercase tracking-wider text-loss">✘ {{ t('avoid') }}</div>
          <ul class="space-y-1 text-xs leading-relaxed text-mist-200"><li v-for="x in tip.when.avoid" :key="x" class="flex gap-1.5"><span class="text-loss">•</span>{{ x }}</li></ul>
        </div>
      </div>
    </div>
    <p v-if="tip.text" class="mt-2.5 whitespace-pre-line border-t border-white/[0.08] pt-2.5 text-xs leading-relaxed text-mist-300">{{ tip.text }}</p>
  </div>
</template>
