<script setup>
// Ability preview video (Riot clips saved in videos/, never streamed from Riot) + ability descriptions + skill order.
import { computed, ref, watch } from 'vue'
import { t, skillName, laneName } from '../i18n'
import { lang } from '../store'
import WrIcon from './WrIcon.vue'
import WmText from './WmText.vue'

const p = defineProps({ champ: Object, lane: String })
const KEYS = ['passive', 'q', 'w', 'e', 'r']
const skills = computed(() => Object.fromEntries(((p.champ.wl || {}).skills || []).map(s => [s.key, s])))
const keys = computed(() => KEYS.filter(k => skills.value[k] || (p.champ.videos || {})[k]))
const cur = ref('q')
watch(() => p.champ.slug, () => { cur.value = keys.value.includes('q') ? 'q' : keys.value[0] }, { immediate: true })
const video = computed(() => { const v = (p.champ.videos || {})[cur.value]; return v?.local || null })
const skill = computed(() => skills.value[cur.value])
const wmTips = computed(() => p.champ.wm?.abilities?.[cur.value]?.tips || [])
// Safari only autoplays when the element is muted before playback starts; Vue sets `muted` as a property
// after creation, so set it on mount and start playback ourselves.
const startVideo = el => {
  if (!el) return
  el.muted = true; el.defaultMuted = true; el.setAttribute('muted', ''); el.playsInline = true
  const go = () => el.play().catch(() => {})
  if (el.readyState >= 2) go(); else el.addEventListener('loadeddata', go, { once: true })
}
const rawDesc = computed(() => (lang.value === 'vi' && skill.value?.descVi) || skill.value?.desc || '')
const desc = computed(() => rawDesc.value.replace(/^\[[^\]]+\](,\s*\[[^\]]+\])*\s*\n?/, ''))
const TAG_VI = { magic: 'Phép', physical: 'Vật lý', true: 'Chuẩn', passive: 'Nội tại', control: 'Khống chế', 'crowd control': 'Khống chế', cc: 'Khống chế',
  mobility: 'Cơ động', dash: 'Lướt', empower: 'Cường hóa', empowerment: 'Cường hóa', slow: 'Làm chậm', buff: 'Tăng sức mạnh', heal: 'Hồi máu',
  restore: 'Hồi phục', debuff: 'Hiệu ứng xấu', 'negative effect': 'Hiệu ứng xấu', block: 'Chặn', 'area of effect damage': 'Sát thương diện rộng',
  'ally amplification': 'Hỗ trợ đồng minh', 'global ally aid': 'Hỗ trợ toàn bản đồ', vision: 'Tầm nhìn', invulnerability: 'Bất khả xâm phạm',
  immortality: 'Bất tử', resistances: 'Kháng', 'físico': 'Vật lý', 'avanço': 'Lướt' }
const tags = computed(() => ((skill.value?.desc || '').match(/^(\[[^\]]+\](,\s*)?)+/)?.[0].match(/[^[\],\s][^\]]*/g) || [])
  .map(x => (lang.value === 'vi' && TAG_VI[x.toLowerCase()]) || x))
// skill order: wr-meta's for the lane shown, else the wildlegends guide's (its own lane)
const wmOrder = computed(() => p.champ.wm?.lanes?.[p.lane]?.skillOrder || null)
const order = computed(() => wmOrder.value || (p.champ.wl || {}).skillOrder || {})
const orderSrc = computed(() => wmOrder.value ? `wr-meta · ${laneName(p.lane)}`
  : p.champ.wl?.role ? `wildlegends · ${laneName(p.champ.wl.role)}` : '')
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
      <div v-if="wmTips.length" class="mt-4 border-t border-white/[0.06] pt-3">
        <h3 class="eyebrow mb-2 text-emerald-300">{{ t('abilityTips') }} <span class="ml-1 normal-case tracking-normal text-mist-400">· wr-meta</span></h3>
        <div class="space-y-2 text-sm leading-relaxed text-mist-300"><WmText v-for="(x, i) in wmTips" :key="i" :text="x" /></div>
      </div>
    </div>
    </div>
    <div class="px-4 pb-4 sm:px-5 sm:pb-5">

      <div v-if="maxOrder.length" class="mt-1">
        <div class="mb-2 flex items-center justify-between">
          <h3 class="eyebrow">{{ t('skillOrder') }} <span v-if="orderSrc" class="ml-1 normal-case tracking-normal text-mist-400">· {{ orderSrc }}</span></h3>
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
