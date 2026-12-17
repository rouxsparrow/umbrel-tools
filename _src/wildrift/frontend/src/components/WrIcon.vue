<script setup>
// Square icon for an item, rune, spell or champion. Falls back to the initials when there is no image.
defineProps({ src: String, name: String, size: { type: Number, default: 40 }, round: Boolean, ring: String })
</script>
<template>
  <img v-if="src" :src="src" :alt="name || ''" :title="name" loading="lazy" :width="size" :height="size"
       class="icon-tile" :class="[round ? 'rounded-full' : '', ring]" :style="{ width: size + 'px', height: size + 'px' }" />
  <span v-else :title="name" class="icon-tile inline-grid place-items-center text-[10px] font-semibold text-mist-400"
        :class="[round ? 'rounded-full' : '', ring]" :style="{ width: size + 'px', height: size + 'px' }">
    {{ (name || '?').split(/\s+/).map(w => w[0]).join('').slice(0, 2) }}
  </span>
</template>
