<script setup>
// Horizontal bar: value against max, colored by win rate when `wr` is set.
import { computed } from 'vue'
const p = defineProps({ value: Number, max: { type: Number, default: 100 }, wr: Number, color: String })
const w = computed(() => Math.max(2, Math.min(100, ((p.value || 0) / p.max) * 100)))
const bg = computed(() => p.color || (p.wr == null ? 'bg-hex-400' : p.wr >= 52 ? 'bg-win' : p.wr < 48.5 ? 'bg-loss' : 'bg-even'))
</script>
<template>
  <div class="h-1.5 w-full overflow-hidden rounded-full bg-white/[0.06]">
    <div class="h-full rounded-full transition-[width] duration-500" :class="bg" :style="{ width: w + '%' }" />
  </div>
</template>
