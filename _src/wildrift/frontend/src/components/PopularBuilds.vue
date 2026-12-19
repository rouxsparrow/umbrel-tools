<script setup>
// Most used builds and item usage among the China top players seen over the last nights (ingest.popular_builds).
import { computed, ref } from 'vue'
import { queryRef } from '../queryRef'
import { t, wrClass, pct } from '../i18n'
import ItemRef from './ItemRef.vue'
import WrBar from './WrBar.vue'

const p = defineProps({ data: Object })
const tab = queryRef('pop', 'builds')
const fmt = d => (d ? d.slice(8, 10) + '/' + d.slice(5, 7) : '')
const note = computed(() => {
  const d = p.data
  const span = d.since === d.until ? fmt(d.until) : `${fmt(d.since)}–${fmt(d.until)}, ${t('popNights').replace('{n}', d.nights)}`
  return t('popNote').replace('{n}', d.players).replace('{d}', span)
})
const maxShare = computed(() => Math.max(...p.data.builds.map(b => b.share), 1))
const items = computed(() => p.data.items.filter(x => x.players >= 2 || x.slot.some(Boolean)).slice(0, 14))
</script>

<template>
  <section class="panel p-4 sm:p-5">
    <div class="mb-4 flex flex-wrap items-center justify-between gap-2">
      <h2 class="panel-title">{{ t('popTitle') }}</h2>
      <div class="flex gap-1 rounded-xl bg-ink-900/70 p-1">
        <button v-for="k in ['builds', 'items']" :key="k" @click="tab = k"
          class="rounded-lg px-3 py-1 text-xs font-semibold transition" :class="tab === k ? 'bg-gold-500/15 text-gold-300' : 'text-mist-400 hover:text-mist-100'">
          {{ t(k === 'builds' ? 'popBuilds' : 'popItems') }}</button>
      </div>
    </div>
    <p class="-mt-2 mb-4 text-[0.6875rem] text-mist-400">{{ note }}</p>

    <div v-if="tab === 'builds'" class="space-y-2">
      <div v-for="(b, i) in data.builds" :key="i" class="rounded-xl border border-white/[0.05] bg-ink-800/60 p-2.5" :class="i === 0 && 'border-gold-500/30'">
        <div class="flex items-center gap-1.5">
          <template v-for="(it, j) in b.items" :key="j">
            <ItemRef :item="it" :size="38" /><span v-if="j < b.items.length - 1" class="text-mist-400/40">›</span>
          </template>
          <div class="ml-auto text-right text-xs">
            <div class="font-semibold text-mist-100">{{ pct(b.share, 0) }} <span class="font-normal text-mist-400">· {{ b.players }} {{ t('popPlayers') }}</span></div>
            <div><span :class="wrClass(b.wr)" class="font-semibold">{{ pct(b.wr) }}</span> <span class="text-mist-400">· {{ b.games.toLocaleString() }} {{ t('games') }}</span></div>
          </div>
        </div>
        <WrBar class="mt-2" :value="b.share" :max="maxShare" :wr="b.wr" />
      </div>
      <div v-if="data.boots.length" class="pt-3">
        <div class="eyebrow mb-2">{{ t('popBoots') }}</div>
        <div class="flex flex-wrap gap-2">
          <div v-for="b in data.boots" :key="b.item.name" class="flex items-center gap-2 rounded-xl border border-white/[0.05] bg-ink-800/60 py-1.5 pl-1.5 pr-3">
            <ItemRef :item="b.item" :size="30" />
            <span class="text-xs"><b class="text-mist-100">{{ pct(b.share, 0) }}</b> <span :class="wrClass(b.wr)">{{ pct(b.wr) }}</span></span>
          </div>
        </div>
      </div>
    </div>

    <div v-else class="overflow-x-auto">
      <table class="w-full min-w-[420px] text-xs">
        <thead class="text-left text-[0.625rem] uppercase tracking-wider text-mist-400">
          <tr>
            <th class="pb-2 font-semibold">{{ t('popItems') }}</th>
            <th class="pb-2 font-semibold">{{ t('popUsage') }}</th>
            <th class="pb-2 text-right font-semibold">{{ t('wrShort') }}</th>
            <th class="pb-2 pl-3 text-center font-semibold">{{ t('popSlot') }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="x in items" :key="x.item.name" class="border-t border-white/[0.04]">
            <td class="py-1.5 pr-2"><ItemRef :item="x.item" :size="30" label /></td>
            <td class="w-32 py-1.5 pr-2">
              <div class="font-semibold text-mist-100">{{ pct(x.share, 0) }}</div>
              <div class="mt-1 h-1.5 overflow-hidden rounded-full bg-white/[0.06]"><div class="h-full rounded-full bg-gold-500/70" :style="{ width: x.share + '%' }"></div></div>
            </td>
            <td class="py-1.5 text-right font-semibold" :class="wrClass(x.wr)">{{ pct(x.wr) }}</td>
            <td class="py-1.5 pl-3">
              <div class="flex justify-center gap-1">
                <span v-for="(n, i) in x.slot" :key="i" class="grid h-6 w-8 place-items-center rounded-md font-semibold"
                  :class="n ? 'bg-gold-500/15 text-gold-300' : 'bg-white/[0.03] text-mist-400/40'">{{ n || '–' }}</span>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
