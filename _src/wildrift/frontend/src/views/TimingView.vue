<script setup>
// Objective timing reference (times from the in-game Rift Guide, as listed on wr-meta's Timing Map) + a match clock:
// start it at the loading screen (or type the game time), it counts down to the next event. Not live match state.
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { lang } from '../store'
import { t } from '../i18n'
import { vTip } from '../tip'

const L = (vi, en) => (lang.value === 'en' ? en : vi)
// kind: obj (neutral objective), buff, map (map change), danger. at: map marker ids (illustrative positions)
const EVENTS = [
  { s: 0, phase: 'early', kind: 'map', vi: 'Bắt đầu trận', en: 'Game start', dvi: 'Lính và quái rừng bắt đầu xuất hiện theo lịch.', den: 'Minions and jungle camps start on their schedule.', at: ['fountain'] },
  { s: 360, phase: 'early', kind: 'buff', vi: 'Nâng cấp bùa lần 1', en: 'First buff upgrade', dvi: 'Bùa Đỏ và Bùa Xanh mạnh hơn.', den: 'Red and Blue buffs get stronger.', at: ['buff1', 'buff2'] },
  { s: 360, phase: 'early', kind: 'obj', vi: 'Sứ Giả Khe Nứt', en: 'Rift Herald', dvi: 'Xuất hiện ở hang phía trên sông.', den: 'Spawns in the top river pit.', at: ['top'] },
  { s: 360, phase: 'early', kind: 'obj', vi: 'Rồng Nguyên Tố', en: 'Elemental Dragon', dvi: 'Con rồng đầu tiên ở hang phía dưới sông.', den: 'First dragon in the bottom river pit.', at: ['bot'] },
  { s: 365, phase: 'early', kind: 'obj', vi: 'Mục tiêu chiến lược', en: 'Strategic objective', dvi: 'Mốc mục tiêu chiến lược trong Rift Guide.', den: 'Strategic objective marker in the Rift Guide.', at: ['strat'] },
  { s: 450, phase: 'mid', kind: 'map', vi: 'Cổng Phép', en: 'Enchanted Gates', dvi: 'Bản đồ thay đổi: cổng phép mở.', den: 'Map change: the enchanted gates open.', at: ['gateT', 'gateB'] },
  { s: 660, phase: 'mid', kind: 'obj', vi: 'Baron Nashor', en: 'Baron Nashor', dvi: 'Thay Sứ Giả ở hang phía trên sông.', den: 'Replaces the Herald in the top river pit.', at: ['top'] },
  { s: 660, phase: 'mid', kind: 'buff', vi: 'Nâng cấp bùa lần 2', en: 'Second buff upgrade', dvi: 'Bùa Đỏ và Bùa Xanh nâng cấp lần nữa.', den: 'Red and Blue buffs upgrade again.', at: ['buff1', 'buff2'] },
  { s: 675, phase: 'mid', kind: 'danger', vi: 'Lính xe', en: 'Siege minions', dvi: 'Đợt lính có thêm lính xe, áp lực đẩy đường tăng.', den: 'Waves add siege minions: more lane pressure.', at: ['laneT', 'laneM', 'laneB'] },
  { s: 900, phase: 'late', kind: 'map', vi: 'Khiên Nhà Chính', en: 'Nexus shield', dvi: 'Mốc khiên nhà chính trong Rift Guide.', den: 'Nexus shield marker in the Rift Guide.', at: ['nexus'] },
  { s: 1140, phase: 'late', kind: 'obj', vi: 'Rồng Ngàn Tuổi', en: 'Elder Dragon', dvi: 'Ở hang rồng phía dưới sông.', den: 'In the bottom river dragon pit.', at: ['bot'] },
  { s: 1500, phase: 'end', kind: 'danger', vi: 'Trụ bốc cháy', en: 'Turrets burning', dvi: 'Trụ bắt đầu cháy, cuối trận dễ phá hơn.', den: 'Turrets start burning: easier to take late.', at: ['turrets'] },
]
const PHASES = [['early', 'Đầu trận', 'Early'], ['mid', 'Giữa trận', 'Mid'], ['late', 'Cuối trận', 'Late'], ['end', 'Kết thúc', 'End']]
const KIND = { obj: ['#f5c451', 'Mục tiêu', 'Objective'], buff: ['#38bdf8', 'Bùa', 'Buff'], map: ['#4ade80', 'Bản đồ', 'Map change'], danger: ['#fb7185', 'Nguy hiểm', 'Danger'] }
// marker positions in % of the map art (from wr-meta's Timing Map)
const SPOTS = { fountain: [10.75, 86.4], nexus: [20.21, 75.49], buff1: [32.51, 41.93], buff2: [51.68, 66.47], top: [38.6, 27.87], bot: [62.31, 58.29],
  strat: [57.9, 35], gateT: [33.29, 33.32], gateB: [65.03, 70.04], laneT: [27.33, 17.59], laneM: [50.65, 41.51], laneB: [80.18, 73.39], turrets: [27.72, 67.1] }
const MAP = '/icons/wrmeta/timing-map.webp' // saved by the wr-meta crawler, not bundled
const mmss = s => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(Math.floor(s % 60)).padStart(2, '0')}`

const phase = ref('early')
const pick = ref(null)
const shown = computed(() => EVENTS.filter(e => e.phase === phase.value))
const lit = computed(() => new Set((pick.value ? [pick.value] : shown.value).flatMap(e => e.at.map(a => a + e.kind))))
const markers = computed(() => {
  const m = new Map()
  for (const e of EVENTS) for (const a of e.at) {
    const k = a + e.kind
    if (!m.has(k)) m.set(k, { k, a, kind: e.kind, xy: SPOTS[a], events: [] })
    m.get(k).events.push(e)
  }
  return [...m.values()]
})

// match clock, kept across reloads
const start = ref(Number(localStorage.getItem('wr-clock')) || null)
const now = ref(Date.now())
let timer = setInterval(() => { now.value = Date.now() }, 500)
onBeforeUnmount(() => clearInterval(timer))
watch(start, v => (v ? localStorage.setItem('wr-clock', v) : localStorage.removeItem('wr-clock')))
const elapsed = computed(() => (start.value ? Math.max(0, (now.value - start.value) / 1000) : 0))
const nextEvents = computed(() => {
  if (!start.value) return []
  const n = EVENTS.find(e => e.s > elapsed.value)
  return n ? EVENTS.filter(e => e.s === n.s) : []
})
const shift = d => { if (start.value) start.value -= d * 1000 }
const setTime = ref('')
function applyTime() {
  const m = setTime.value.trim().match(/^(\d{1,2})[:.]?(\d{2})$/)
  if (!m) return
  start.value = Date.now() - (Number(m[1]) * 60 + Number(m[2])) * 1000
  setTime.value = ''
}
watch(elapsed, s => { // follow the clock: show the phase of the next event
  const n = nextEvents.value[0]
  if (n && !pick.value) phase.value = n.phase
})
</script>

<template>
  <section>
    <div class="mb-5">
      <div class="eyebrow mb-1">{{ L('Mốc giờ mục tiêu', 'Objective timers') }}</div>
      <h1 class="font-display text-3xl font-bold uppercase tracking-wide text-mist-100 sm:text-4xl">Timing map</h1>
      <p class="mt-1 max-w-3xl text-xs leading-relaxed text-mist-400">{{ L(
        'Mốc giờ theo Rift Guide trong game (wr-meta tổng hợp, tháng 10/2026). Đây là giờ tham khảo, không theo dõi trận đang chơi; vị trí trên bản đồ chỉ minh hoạ.',
        'Times from the in-game Rift Guide (compiled by wr-meta, October 2026). Reference values, not your live match; map positions are illustrative.') }}</p>
    </div>

    <!-- match clock -->
    <div class="panel mb-5 flex flex-wrap items-center gap-4 p-4">
      <div>
        <div class="eyebrow mb-0.5">{{ L('Đồng hồ trận', 'Match clock') }}</div>
        <div class="font-display text-4xl font-bold tabular-nums text-mist-100">{{ mmss(elapsed) }}</div>
      </div>
      <div class="flex flex-wrap items-center gap-1.5">
        <button v-if="!start" class="chip chip-on" @click="start = Date.now()">▶ {{ L('Bắt đầu', 'Start') }}</button>
        <template v-else>
          <button class="chip" @click="shift(-10)">−10s</button>
          <button class="chip" @click="shift(10)">+10s</button>
          <button class="chip" @click="start = null">■ {{ L('Dừng', 'Stop') }}</button>
        </template>
        <form class="flex items-center gap-1.5" @submit.prevent="applyTime">
          <input v-model="setTime" inputmode="numeric" :placeholder="L('Giờ trận, vd 05:30', 'Game time, e.g. 05:30')"
            class="w-40 rounded-lg border border-white/10 bg-ink-900/70 px-2.5 py-1 text-sm text-mist-100 placeholder:text-mist-400/70 focus:border-gold-400/60 focus:outline-none" />
          <button class="chip" type="submit">{{ L('Đặt', 'Set') }}</button>
        </form>
      </div>
      <div v-if="nextEvents.length" class="ml-auto text-right">
        <div class="eyebrow mb-0.5">{{ L('Tiếp theo', 'Next') }} · {{ mmss(nextEvents[0].s) }}</div>
        <div class="font-display text-2xl font-bold tabular-nums" :class="nextEvents[0].s - elapsed <= 30 ? 'text-loss' : 'text-gold-300'">−{{ mmss(nextEvents[0].s - elapsed) }}</div>
        <div class="text-sm text-mist-200">{{ nextEvents.map(e => L(e.vi, e.en)).join(' · ') }}</div>
      </div>
      <div v-else-if="start" class="ml-auto text-sm text-mist-400">{{ L('Đã qua mọi mốc giờ.', 'All events have passed.') }}</div>
    </div>

    <div class="grid gap-5 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
      <!-- timeline -->
      <div class="panel p-4 sm:p-5">
        <div class="mb-4 flex flex-wrap gap-1.5">
          <button v-for="[k, vi, en] in PHASES" :key="k" class="chip" :class="phase === k && 'chip-on'" @click="phase = k; pick = null">{{ L(vi, en) }}</button>
        </div>
        <div class="space-y-2">
          <button v-for="e in shown" :key="e.en" @click="pick = pick === e ? null : e"
            class="flex w-full items-start gap-3 rounded-xl border p-3 text-left transition"
            :class="[pick === e ? 'border-gold-500/50 bg-gold-500/[0.06]' : 'border-white/[0.05] bg-ink-800/40 hover:bg-ink-800/70',
              start && e.s <= elapsed && 'opacity-50']">
            <span class="w-14 shrink-0 font-display text-lg font-bold tabular-nums text-mist-100">{{ mmss(e.s) }}</span>
            <span class="mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full" :style="{ background: KIND[e.kind][0] }"></span>
            <span class="min-w-0">
              <span class="block font-semibold text-mist-100">{{ L(e.vi, e.en) }}</span>
              <span class="block text-xs leading-relaxed text-mist-400">{{ L(e.dvi, e.den) }}</span>
            </span>
          </button>
        </div>
        <div class="mt-4 flex flex-wrap gap-3 text-[0.6875rem] text-mist-400">
          <span v-for="(v, k) in KIND" :key="k" class="flex items-center gap-1.5"><span class="h-2 w-2 rounded-full" :style="{ background: v[0] }"></span>{{ L(v[1], v[2]) }}</span>
        </div>
      </div>

      <!-- schematic map -->
      <div class="panel p-4 sm:p-5">
        <div class="relative mx-auto w-full overflow-hidden rounded-xl" style="aspect-ratio: 1190 / 739">
          <img :src="MAP" alt="" class="absolute inset-0 h-full w-full object-cover" />
          <button v-for="m in markers" :key="m.k" type="button" v-tip="m.events.map(e => `${mmss(e.s)} · ${L(e.vi, e.en)}`).join('\n')"
            class="absolute -translate-x-1/2 -translate-y-1/2 rounded-full border-[3px] border-ink-950/90 shadow-[0_0_0_2px_rgba(255,255,255,0.25)] transition-all"
            :class="lit.has(m.k) ? 'h-6 w-6 sm:h-7 sm:w-7' : 'h-3.5 w-3.5 opacity-40'"
            :style="{ left: m.xy[0] + '%', top: m.xy[1] + '%', background: KIND[m.kind][0] }"
            @click="pick = m.events.find(e => e.phase === phase) || m.events[0]; phase = pick.phase"></button>
        </div>
        <p class="mt-3 text-center text-[0.6875rem] text-mist-400">{{ L('Chọn một mốc để làm nổi vị trí. Rê chuột lên điểm để xem giờ.', 'Pick an event to highlight its places. Hover a marker for its times.') }}</p>
      </div>
    </div>
  </section>
</template>
