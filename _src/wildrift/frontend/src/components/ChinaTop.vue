<script setup>
import { runeTip, spellTip, vTip } from '../tip'
// Top players of this champion on the Chinese ranking (wildlegends scanner): items, runes, spells.
import { computed, ref } from 'vue'
import { queryRef } from '../queryRef'
import { t, wrClass, pct } from '../i18n'
import WrIcon from './WrIcon.vue'
import ItemRef from './ItemRef.vue'

const p = defineProps({ group: Object })
const all = queryRef('ctall', false)
const rows = computed(() => (all.value ? p.group.players : p.group.players.slice(0, 8)))
const read = computed(() => (p.group.read ? new Date(p.group.read).toLocaleString() : ''))
</script>

<template>
  <section class="panel p-4 sm:p-5">
    <div class="mb-4 flex flex-wrap items-end justify-between gap-2">
      <div>
        <h2 class="panel-title flex items-center gap-2"><span class="inline-block h-2 w-2 rounded-full bg-loss shadow-[0_0_10px] shadow-loss"></span>{{ t('chinaTop') }}</h2>
        <p class="mt-1 text-xs text-mist-400">{{ t('chinaTopSub') }}</p>
      </div>
      <span class="text-[0.6875rem] text-mist-400">{{ read }}</span>
    </div>
    <div class="space-y-2">
      <div v-for="(pl, i) in rows" :key="pl.rank + pl.name"
        class="grid grid-cols-[1.75rem_1fr] items-center gap-x-3 gap-y-2 rounded-xl border border-white/[0.05] bg-ink-800/60 p-2.5 sm:grid-cols-[2rem_minmax(8rem,1fr)_auto_auto]">
        <div class="text-center leading-none" :title="t('cnRankTip')">
          <div class="font-display text-lg font-bold" :class="i < 3 ? 'gold-text' : 'text-mist-400'">{{ i + 1 }}</div>
          <div v-if="pl.rank" class="mt-0.5 text-[0.5625rem] text-mist-400">#{{ pl.rank }}</div>
        </div>
        <div class="min-w-0">
          <div class="truncate text-sm font-semibold text-mist-100">{{ pl.name }}</div>
          <div class="flex gap-2 text-[0.6875rem] text-mist-400">
            <span :class="wrClass(pl.wr)" class="font-semibold">{{ pct(pl.wr) }}</span>
            <span v-if="pl.points">{{ pl.points.toLocaleString() }} {{ t('points').toLowerCase() }}</span>
            <span v-if="pl.games">{{ pl.games.toLocaleString() }} {{ t('games') }}</span>
          </div>
        </div>
        <div class="order-last col-start-2 flex items-center gap-1 sm:col-start-auto sm:justify-self-end">
          <WrIcon v-for="s in pl.spells" :key="s.name" v-tip="spellTip(s)" :src="s.icon" :name="s.name" :size="22" class="rounded-md" />
          <span class="mx-1 h-5 w-px bg-white/10"></span>
          <WrIcon v-for="(r, i) in pl.runes" :key="r.name" v-tip="runeTip(r)" :src="r.icon" :name="r.name" :size="i ? 18 : 24" round class="cursor-help bg-transparent ring-0" />
        </div>
        <div class="col-start-2 flex flex-wrap gap-1.5 sm:col-start-auto sm:justify-end">
          <ItemRef v-for="(it, i) in pl.items" :key="i" :item="it" :size="32" />
        </div>
      </div>
    </div>
    <button v-if="group.players.length > 8" @click="all = !all" class="mt-3 w-full rounded-lg py-2 text-sm text-mist-400 hover:bg-white/[0.04] hover:text-mist-100">
      {{ all ? t('showLess') : `${t('showMore')} (${group.players.length - 8})` }}
    </button>
    <p class="mt-3 text-[0.6875rem] text-mist-400">wildlegends.net · scanner China top {{ group.players.length }}</p>
  </section>
</template>
