<script setup>
// wr-meta "Counter items": what to buy against this champion, grouped by why (magic resist, anti-heal...).
import { t } from '../i18n'
import { lang, itemName } from '../store'
import { vTip } from '../tip'
import ItemRef from './ItemRef.vue'
import WrIcon from './WrIcon.vue'

defineProps({ rows: Array, name: String })
const VI = { 'MAGIC RESIST': 'Kháng phép', ARMOR: 'Giáp', 'REDUCE HEALING': 'Giảm hồi máu',
  'CLEANSE OR BLOCK SPELLS': 'Giải / chặn hiệu ứng', 'GAIN A SHIELD': 'Tạo lá chắn', HEALTH: 'Máu',
  'MOVEMENT SPEED': 'Tốc độ di chuyển', TENACITY: 'Kháng hiệu ứng', 'ATTACK SPEED SLOW': 'Giảm tốc đánh' }
const title = x => (lang.value === 'en' ? x : VI[x] || x)
const tipOf = x => (x.tip ? { title: x.spell ? x.name : itemName(x), icon: x.icon, text: x.tip } : null)
</script>

<template>
  <section class="panel p-4 sm:p-5">
    <div class="mb-4 flex items-baseline justify-between gap-2">
      <h2 class="panel-title">{{ t('counterItemsTitle') }} {{ name }}</h2>
      <span class="text-[0.6875rem] text-mist-400">wr-meta</span>
    </div>
    <div class="space-y-3">
      <div v-for="r in rows" :key="r.title" class="grid gap-3 rounded-2xl border border-white/[0.05] bg-ink-800/40 p-3.5 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-center">
        <div class="min-w-0">
          <div class="font-display text-sm font-bold uppercase tracking-wide text-mist-100">{{ title(r.title) }}</div>
          <p v-if="r.why" class="mt-0.5 text-xs leading-relaxed text-mist-400">{{ r.why }}</p>
        </div>
        <div class="flex flex-wrap gap-1.5">
          <template v-for="x in r.items" :key="x.name">
            <ItemRef v-if="x.slug && !x.spell" v-tip="tipOf(x)" :notitle="!!x.tip" :item="x" :size="44" />
            <WrIcon v-else v-tip="tipOf(x) || { title: x.name, icon: x.icon }" :src="x.icon" :name="x.name" :size="44" class="cursor-help" />
          </template>
        </div>
      </div>
    </div>
  </section>
</template>
