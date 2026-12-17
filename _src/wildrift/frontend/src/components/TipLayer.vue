<script setup>
// The floating card behind v-tip (see tip.js). Kept inside the viewport horizontally.
import { computed } from 'vue'
import { tip } from '../tip'
const W = 320
const left = computed(() => Math.max(8, Math.min(tip.x - W / 2, (typeof window !== 'undefined' ? window.innerWidth : 1200) - W - 8)))
</script>

<template>
  <div v-if="tip.open" class="pointer-events-none fixed z-50 rounded-2xl border border-gold-500/40 bg-ink-950/95 p-3.5 shadow-2xl shadow-black/60 backdrop-blur"
    :style="{ left: left + 'px', top: tip.y + 'px', width: W + 'px', transform: tip.below ? 'none' : 'translateY(-100%)' }">
    <div class="flex items-center gap-3">
      <img v-if="tip.icon" :src="tip.icon" alt="" class="h-11 w-11 shrink-0 rounded-full ring-1 ring-gold-500/50" />
      <div class="min-w-0">
        <div class="font-display text-base font-bold uppercase leading-tight tracking-wide text-mist-100">{{ tip.title }}</div>
        <div v-if="tip.sub" class="text-xs text-gold-300">{{ tip.sub }}</div>
      </div>
    </div>
    <p v-if="tip.text" class="mt-2.5 whitespace-pre-line border-t border-white/[0.08] pt-2.5 text-xs leading-relaxed text-mist-300">{{ tip.text }}</p>
  </div>
</template>
