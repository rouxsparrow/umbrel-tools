<script setup>
// The whole rune page, wildlegends-style: every keystone in a row, then the primary and secondary trees.
// The chosen runes are lit, the rest dimmed; hover (or tap) any rune for its description.
import { computed } from 'vue'
import { db, norm } from '../store'
import { t } from '../i18n'
import { vTip } from '../tip'

const p = defineProps({ runes: { type: Array, default: () => [] } })

const byName = computed(() => Object.fromEntries(Object.values(db.runes || {}).map(r => [norm(r.name), r.slug])))
const chosen = computed(() => new Set(p.runes.map(r => r.slug || byName.value[norm(r.name)]).filter(Boolean)))
const L = computed(() => db.runeLayout)
const info = s => db.runes?.[s] || { name: s }
const tipOf = s => { const r = info(s); return { title: r.name, icon: r.icon, sub: r.short, text: r.desc } }

const trees = computed(() => {
  if (!L.value) return []
  const hits = L.value.trees.map(tr => ({ ...tr, n: tr.rows.flat().filter(s => chosen.value.has(s)).length })).filter(tr => tr.n)
  hits.sort((a, b) => b.n - a.n)
  return hits.slice(0, 2).map((tr, i) => ({ ...tr, role: i ? 'secondary' : 'primary' }))
})
</script>

<template>
  <div v-if="L" class="space-y-4">
    <div class="flex flex-wrap justify-center gap-1.5 sm:gap-2">
      <button v-for="s in L.keystones" :key="s" type="button" v-tip="tipOf(s)" class="rune" :class="chosen.has(s) ? 'rune-on rune-key' : 'rune-off'">
        <img v-if="info(s).icon" :src="info(s).icon" :alt="info(s).name" />
      </button>
    </div>
    <div class="grid gap-4 sm:grid-cols-2">
      <div v-for="tr in trees" :key="tr.id" class="rounded-xl border border-white/[0.05] bg-ink-900/40 p-3">
        <div class="mb-3 flex items-baseline justify-between">
          <span class="eyebrow" :class="tr.role === 'primary' ? 'text-gold-300' : 'text-cyan-300'">{{ tr.name }}</span>
          <span class="text-[0.625rem] uppercase tracking-wider text-mist-400">{{ t(tr.role === 'primary' ? 'runePrimary' : 'runeSecondary') }}</span>
        </div>
        <div class="space-y-2.5">
          <div v-for="(row, i) in tr.rows" :key="i" class="flex justify-around gap-1.5">
            <button v-for="s in row" :key="s" type="button" v-tip="tipOf(s)" class="rune rune-sm" :class="chosen.has(s) ? 'rune-on' : 'rune-off'">
              <img v-if="info(s).icon" :src="info(s).icon" :alt="info(s).name" />
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

