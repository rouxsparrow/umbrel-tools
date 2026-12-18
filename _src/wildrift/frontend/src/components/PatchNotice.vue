<script setup>
// Shown on every page when the newest patch changed a champion or an item pinned on this device, until "Seen".
import { computed } from 'vue'
import { db, pins, itemPins, seenPatch, champBy, itemBy, itemName } from '../store'
import { t } from '../i18n'
import WrIcon from './WrIcon.vue'
import PatchBadge from './PatchBadge.vue'

const lp = computed(() => db.meta?.latestPatch)
const hits = computed(() => {
  const p = lp.value
  if (!p || seenPatch.value === p.version) return []
  const champs = pins.value.filter(s => p.champions[s] && champBy.value[s])
    .map(s => ({ key: 'c' + s, to: `/c/${s}`, name: champBy.value[s].name, icon: champBy.value[s].icon, type: p.champions[s], round: true }))
  const items = itemPins.value.filter(s => p.items[s] && itemBy.value[s])
    .map(s => ({ key: 'i' + s, to: `/items/${s}`, name: itemName(itemBy.value[s]), icon: itemBy.value[s].icon, type: p.items[s] }))
  return [...champs, ...items]
})
const day = d => (d ? d.split('-').reverse().slice(0, 2).join('/') : '')
</script>

<template>
  <section v-if="hits.length" class="mb-5 rounded-2xl border border-gold-500/30 bg-gold-500/[0.06] p-3 sm:p-4">
    <div class="flex flex-wrap items-center gap-x-3 gap-y-1">
      <div class="font-display text-sm font-bold uppercase tracking-[0.12em] text-gold-300">{{ t('patchNotice') }} {{ lp.version }}</div>
      <span class="text-xs text-mist-400">{{ day(lp.date) }} · {{ t('patchNoticeSub') }}</span>
      <div class="ml-auto flex items-center gap-2">
        <a :href="lp.url" target="_blank" class="text-xs text-mist-300 underline hover:text-mist-100">{{ t('patchNotes') }}</a>
        <button @click="seenPatch = lp.version" class="chip">{{ t('seen') }}</button>
      </div>
    </div>
    <div class="mt-3 flex flex-wrap gap-2">
      <RouterLink v-for="h in hits" :key="h.key" :to="h.to"
        class="flex items-center gap-2 rounded-xl bg-ink-800/70 py-1 pl-1 pr-2.5 transition hover:bg-ink-700/70">
        <WrIcon :src="h.icon" :name="h.name" :size="30" :round="h.round" />
        <span class="text-sm font-medium text-mist-100">{{ h.name }}</span>
        <PatchBadge :type="h.type" small />
      </RouterLink>
    </div>
  </section>
</template>
