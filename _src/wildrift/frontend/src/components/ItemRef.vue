<script setup>
// An item icon that opens the item. `ref` is {slug, name, icon}.
import WrIcon from './WrIcon.vue'
defineProps({ item: Object, size: { type: Number, default: 40 }, label: Boolean, fluid: Boolean })
</script>
<template>
  <RouterLink v-if="item && item.slug" :to="`/items/${item.slug}`" class="group items-center gap-2" :class="fluid ? 'block' : 'inline-flex'" :title="item.name">
    <WrIcon :src="item.icon" :name="item.name" :size="size" :fluid="fluid" class="transition group-hover:ring-gold-400/70" />
    <span v-if="label" class="text-sm text-mist-200 group-hover:text-gold-300">{{ item.name }}</span>
  </RouterLink>
  <span v-else-if="item" class="items-center gap-2" :class="fluid ? 'block' : 'inline-flex'" :title="item.name">
    <WrIcon :src="item.icon" :name="item.name" :size="size" :fluid="fluid" />
    <span v-if="label" class="text-sm text-mist-300">{{ item.name }}</span>
  </span>
</template>
