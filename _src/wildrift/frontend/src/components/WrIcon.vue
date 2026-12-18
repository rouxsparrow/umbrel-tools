<script setup>
// Square icon for an item, rune, spell or champion. Falls back to the initials when there is no image.
const p = defineProps({ src: String, name: String, size: { type: Number, default: 40 }, round: Boolean, ring: String, fluid: Boolean })
// fluid: fill the parent's width (square), for icon rows laid out on a grid
const box = () => (p.fluid ? { width: '100%', height: 'auto', aspectRatio: '1' } : { width: p.size + 'px', height: p.size + 'px' })
</script>
<template>
  <img v-if="src" :src="src" :alt="name || ''" :title="name" loading="lazy" :width="size" :height="size"
       class="icon-tile" :class="[round ? 'rounded-full' : '', ring]" :style="box()" />
  <span v-else :title="name" class="icon-tile inline-grid place-items-center text-[0.625rem] font-semibold text-mist-400"
        :class="[round ? 'rounded-full' : '', ring]" :style="box()">
    {{ (name || '?').split(/\s+/).map(w => w[0]).join('').slice(0, 2) }}
  </span>
</template>
