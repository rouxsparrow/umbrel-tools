<script setup>
// Ability preview video (Riot clips saved in videos/, never streamed from Riot) + ability descriptions + skill order.
import { computed, ref, watch } from 'vue'
import { t, skillName } from '../i18n'
import WrIcon from './WrIcon.vue'

const p = defineProps({ champ: Object })
const KEYS = ['passive', 'q', 'w', 'e', 'r']
const skills = computed(() => Object.fromEntries(((p.champ.wl || {}).skills || []).map(s => [s.key, s])))
const keys = computed(() => KEYS.filter(k => skills.value[k] || (p.champ.videos || {})[k]))
const cur = ref('q')
watch(() => p.champ.slug, () => { cur.value = keys.value.includes('q') ? 'q' : keys.value[0] }, { immediate: true })
const video = computed(() => { const v = (p.champ.videos || {})[cur.value]; return v?.local || null })
const skill = computed(() => skills.value[cur.value])
// Safari only autoplays when the element is muted before playback starts; Vue sets `muted` as a property
// after creation, so set it on mount and start playback ourselves.
const startVideo = el => {
  if (!el) return
  el.muted = true; el.defaultMuted = true; el.setAttribute('muted', ''); el.playsInline = true
  const go = () => el.play().catch(() => {})
  if (el.readyState >= 2) go(); else el.addEventListener('loadeddata', go, { once: true })
}
const desc = computed(() => (skill.value?.desc || '').replace(/^\[[^\]]+\](,\s*\[[^\]]+\])*\s*\n?/, ''))
const tags = computed(() => (skill.value?.desc || '').match(/^(\[[^\]]+\](,\s*)?)+/)?.[0].match(/[^[\],\s][^\]]*/g) || [])
const order = computed(() => (p.champ.wl || {}).skillOrder || {})
const maxOrder = computed(() => ['q', 'w', 'e'].filter(k => order.value[k]).sort((a, b) => {
  const last = k => Math.max(...order.value[k]); return last(a) - last(b)
}))
</script>

<template>
  <section class="panel overflow-hidden">
    <!-- video full width on top, skill picker, text and skill order underneath -->
    <div>
    <div v-if="video" class="relative isolate aspect-video bg-black">
      <video :key="video" :ref="startVideo" :src="video" autoplay loop muted playsinline preload="auto" controls class="h-full w-full object-cover" style="transform: translateZ(0)" />
      <div class="pointer-events-none absolute left-3 top-3 z-10 rounded-lg bg-ink-950/80 px-2.5 py-1 text-xs font-semibold text-mist-100">
        {{ skillName(cur) }} · {{ skill?.name }}
      </div>
    </div>
    <div class="p-4 sm:p-5">
      <h2 class="panel-title mb-3">{{ t('abilities') }}</h2>
      <div class="mb-4 flex gap-2">
        <button v-for="k in keys" :key="k" @click="cur = k" class="group relative" :title="skills[k]?.name">
          <WrIcon :src="skills[k]?.icon" :name="skills[k]?.name || k" :size="48"
            :class="cur === k ? 'ring-2 ring-gold-400 glow-gold' : 'opacity-70 grayscale-[30%] group-hover:opacity-100'" class="rounded-xl" />
          <span class="absolute -bottom-1 -right-1 rounded bg-ink-950 px-1 text-[0.625rem] font-bold text-mist-200 ring-1 ring-white/10">{{ k === 'passive' ? 'P' : k.toUpperCase() }}</span>
        </button>
      </div>
      <div v-if="skill">
        <div class="mb-1 flex flex-wrap items-center gap-2">
          <span class="font-semibold text-mist-100">{{ skill.name }}</span>
          <span v-for="x in tags" :key="x" class="rounded-full bg-white/[0.06] px-2 py-0.5 text-[0.625rem] uppercase tracking-wide text-mist-400">{{ x }}</span>
        </div>
        <p class="whitespace-pre-line text-sm leading-relaxed text-mist-300">{{ desc }}</p>
      </div>
    </div>
    </div>
    <div class="px-4 pb-4 sm:px-5 sm:pb-5">

      <div v-if="maxOrder.length" class="mt-1">
        <div class="mb-2 flex items-center justify-between">
          <h3 class="eyebrow">{{ t('skillOrder') }}</h3>
          <span class="text-xs text-mist-300">
            <template v-for="(k, i) in maxOrder" :key="k"><b class="text-gold-300">{{ k.toUpperCase() }}</b><span v-if="i < maxOrder.length - 1" class="px-1 text-mist-400">›</span></template>
          </span>
        </div>
        <div class="overflow-x-auto">
          <table class="w-full border-separate border-spacing-[3px] text-center text-[0.6875rem]">
            <tr v-for="k in ['q', 'w', 'e', 'r'].filter(k => order[k])" :key="k">
              <td class="w-6 font-bold text-mist-300">{{ k.toUpperCase() }}</td>
              <td v-for="lv in 15" :key="lv" class="h-6 min-w-6 rounded"
                :class="order[k].includes(lv) ? (k === 'r' ? 'bg-hex-500/80 font-bold text-ink-950' : 'bg-gold-500/85 font-bold text-ink-950') : 'bg-white/[0.04] text-transparent'">{{ lv }}</td>
            </tr>
          </table>
        </div>
      </div>
    </div>
  </section>
</template>
