<script setup>
import { itemName } from '../store'
import { vItemTip } from '../tip'
// An item icon that opens the item. `item` is {slug, name, icon}.
// Hovering it shows the item card (when to buy); `notip` when the caller shows its own tooltip instead.
import WrIcon from './WrIcon.vue'
defineProps({ notitle: Boolean, notip: Boolean, item: Object, size: { type: Number, default: 40 }, label: Boolean, fluid: Boolean })
</script>
<template>
  <RouterLink v-if="item && item.slug" v-item-tip="notip ? null : item" :to="`/items/${item.slug}`" class="group items-center gap-2" :class="fluid ? 'block' : 'inline-flex'"
    :title="notitle || !notip ? null : itemName(item)">
    <WrIcon :src="item.icon" :name="itemName(item)" :size="size" :fluid="fluid" class="transition group-hover:ring-gold-400/70" />
    <span v-if="label" class="text-sm text-mist-200 group-hover:text-gold-300">{{ itemName(item) }}</span>
  </RouterLink>
  <span v-else-if="item" class="items-center gap-2" :class="fluid ? 'block' : 'inline-flex'" :title="notitle ? null : itemName(item)">
    <WrIcon :src="item.icon" :name="itemName(item)" :size="size" :fluid="fluid" />
    <span v-if="label" class="text-sm text-mist-300">{{ itemName(item) }}</span>
  </span>
</template>
