<script setup>
// Patch-by-patch changes of a champion or an item, newest first: Riot's note and the changed lines.
import { computed, ref } from 'vue'
import { t } from '../i18n'
import PatchBadge from './PatchBadge.vue'

const props = defineProps({ entries: { type: Array, default: () => [] }, show: { type: Number, default: 3 } })
const all = ref(false)
const list = computed(() => (all.value ? props.entries : props.entries.slice(0, props.show)))
</script>

<template>
  <div>
    <div v-for="h in list" :key="h.version + h.date" class="mt-3 border-l-2 border-white/10 pl-3 first:mt-0">
      <div class="flex flex-wrap items-center gap-2 text-sm">
        <b class="text-mist-100">{{ h.version }}</b><span class="text-xs text-mist-400">{{ h.date }}</span>
        <PatchBadge :type="h.type" />
      </div>
      <p v-if="h.note" class="mt-1 text-xs italic leading-relaxed text-mist-400">{{ h.note }}</p>
      <div v-for="s in h.sections" :key="s.title" class="mt-1 text-xs text-mist-300">
        <span class="text-mist-400">{{ s.title }}:</span>
        <ul class="ml-3 list-disc"><li v-for="l in s.lines" :key="l">{{ l }}</li></ul>
      </div>
    </div>
    <button v-if="entries.length > show" @click="all = !all" class="mt-3 text-xs font-semibold text-gold-300 hover:text-gold-200">
      {{ all ? t('showLess') : t('showAll') + ' (' + entries.length + ')' }}</button>
  </div>
</template>
