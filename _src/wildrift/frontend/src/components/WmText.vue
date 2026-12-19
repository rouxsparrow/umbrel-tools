<script setup>
// A paragraph of wr-meta copy, with ability mentions like "(E) NEVERMOVE" highlighted.
import { computed } from 'vue'
const p = defineProps({ text: String })
const RE = /(\((?:PASSIVE|[PQWER]\d?)\)(?:\s+[A-Z0-9](?:[A-Z0-9'’!.&:-]*[A-Z0-9!])?(?![a-zà-ỹ]))+)/
const parts = computed(() => (p.text || '').split(RE).map((s, i) => ({ s, hit: i % 2 === 1 })))
</script>
<template>
  <p><template v-for="(x, i) in parts" :key="i"><b v-if="x.hit" class="font-semibold text-gold-300">{{ x.s }}</b><template v-else>{{ x.s }}</template></template></p>
</template>
