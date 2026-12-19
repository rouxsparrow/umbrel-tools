<script setup>
// The champion list is the wr-meta tier list: S+/S/A/B rows per lane, for the rank bracket picked.
import { computed, ref, watch } from 'vue'
import { queryRef } from '../queryRef'
import { db, pins } from '../store'
import { t, LANES, laneName } from '../i18n'
import WrIcon from '../components/WrIcon.vue'
import BracketPicker from '../components/BracketPicker.vue'
import TierView from './TierView.vue'

const lane = ref(sessionStorage.getItem('wr-lane') || '')
const q = queryRef('q', '')
watch(lane, l => sessionStorage.setItem('wr-lane', l))
const pinned = computed(() => pins.value.map(s => db.champions.find(c => c.slug === s)).filter(Boolean))
</script>

<template>
  <section>
    <div class="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <div class="eyebrow mb-1">Patch {{ db.meta.patch }} · {{ db.meta.champions }} {{ t('champions').toLowerCase() }}</div>
        <h1 class="font-display text-3xl font-bold uppercase tracking-wide text-mist-100 sm:text-4xl">{{ t('champions') }}</h1>
      </div>
      <BracketPicker />
    </div>

    <div v-if="pinned.length" class="mb-6">
      <div class="eyebrow mb-2">★ {{ t('pinned') }}</div>
      <div class="flex gap-3 overflow-x-auto pb-1">
        <RouterLink v-for="c in pinned" :key="c.slug" :to="`/c/${c.slug}`"
          class="group flex shrink-0 flex-col items-center gap-1.5 rounded-xl px-2 py-1.5 hover:bg-white/[0.04]">
          <WrIcon :src="c.icon" :name="c.name" :size="56" round ring="ring-2 ring-gold-500/50 group-hover:ring-gold-400" />
          <span class="text-xs font-medium text-mist-200">{{ c.name }}</span>
        </RouterLink>
      </div>
    </div>

    <div class="mb-4 flex flex-wrap items-center gap-2">
      <button class="chip" :class="!lane && 'chip-on'" @click="lane = ''">{{ t('all') }}</button>
      <button v-for="l in LANES" :key="l" class="chip" :class="lane === l && 'chip-on'" @click="lane = lane === l ? '' : l">{{ laneName(l) }}</button>
      <input v-model="q" :placeholder="t('name') + '…'" class="ml-auto h-9 w-full rounded-full border border-white/[0.08] bg-ink-800 px-4 text-sm text-mist-100 outline-none placeholder:text-mist-400 focus:border-gold-500/50 sm:w-56" />
    </div>

    <TierView embedded :lane-prop="lane" :query="q" />
  </section>
</template>
