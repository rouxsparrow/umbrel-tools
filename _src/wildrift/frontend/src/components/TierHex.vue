<script setup>
// wr-meta tier (S+ / S / A / B) as a hexagon badge.
const p = defineProps({ tier: String, size: { type: Number, default: 20 } })
const COLOR = { 'S+': '#fb7185', S: '#f5c451', A: '#38bdf8', B: '#4ade80' }
</script>
<template>
  <span class="inline-grid shrink-0 place-items-center" :style="{ width: size + 'px', height: size + 'px' }" :title="'Tier ' + tier">
    <svg viewBox="0 0 40 40" class="col-start-1 row-start-1 h-full w-full">
      <polygon points="20,2 36,11 36,29 20,38 4,29 4,11" fill="#0d1220" :stroke="COLOR[tier] || '#9aa3b5'" stroke-width="3.5" stroke-linejoin="round" />
    </svg>
    <span class="col-start-1 row-start-1 font-display font-bold leading-none" :style="{ color: COLOR[tier] || '#9aa3b5', fontSize: (tier === 'S+' ? size * 0.4 : size * 0.5) + 'px' }">{{ tier }}</span>
  </span>
</template>
