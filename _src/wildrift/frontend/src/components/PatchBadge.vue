<script setup>
// Buff / Nerf / Change / New pill for a patch change.
import { computed } from 'vue'
import { t } from '../i18n'

const props = defineProps({ type: String, small: Boolean })
const k = computed(() => (/buff/i.test(props.type) ? 'buff' : /nerf/i.test(props.type) ? 'nerf' : /new/i.test(props.type) ? 'new' : 'change'))
const tone = { buff: 'bg-win/15 text-win', nerf: 'bg-loss/15 text-loss', new: 'bg-gold-500/15 text-gold-300', change: 'bg-hex-400/15 text-hex-300' }
const mark = { buff: '▲', nerf: '▼', new: '✦', change: '◆' }
</script>

<template>
  <span class="inline-flex shrink-0 items-center gap-0.5 rounded font-semibold uppercase leading-none"
    :class="[tone[k], small ? 'px-1 py-0.5 text-[0.5625rem]' : 'px-1.5 py-1 text-[0.625rem]']">{{ mark[k] }} {{ t('patch_' + k) }}</span>
</template>
