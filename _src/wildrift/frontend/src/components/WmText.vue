<script setup>
// A paragraph of wr-meta copy, with ability mentions like "(E) NEVERMOVE" highlighted.
// On a champion page (provide('skillChamp')) a mention shows that ability's description on hover / tap.
import { computed, inject } from 'vue'
import { skillTip, vTip } from '../tip'
const p = defineProps({ text: String })
const champ = inject('skillChamp', null)
const RE = /(\((?:PASSIVE|[PQWER]\d?)\)(?:\s+[A-Z0-9](?:[A-Z0-9'’!.&:-]*[A-Z0-9!])?(?![a-zà-ỹ]))+)/
const parts = computed(() => (p.text || '').split(RE).map((s, i) => {
  if (i % 2 === 0) return { s }
  return { s, hit: true, tip: champ?.value ? skillTip(champ.value, s.match(/\(([^)]+)\)/)?.[1]) : null }
}))
</script>
<template>
  <p><template v-for="(x, i) in parts" :key="i"><b v-if="x.hit && x.tip" v-tip="x.tip" class="cursor-help font-semibold text-gold-300 underline decoration-gold-500/40 decoration-dotted underline-offset-2">{{ x.s }}</b><b v-else-if="x.hit" class="font-semibold text-gold-300">{{ x.s }}</b><template v-else>{{ x.s }}</template></template></p>
</template>
