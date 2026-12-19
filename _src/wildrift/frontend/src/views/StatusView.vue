<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { db, lang, loadBootstrap } from '../store'
import { t } from '../i18n'

const s = ref(null), msg = ref(''), log = ref(null), arc = ref(null)
const en = computed(() => lang.value === 'en')
async function load() {
  const prevRunning = s.value?.running?.job
  s.value = await (await fetch('/api/status')).json()
  arc.value = await (await fetch('/api/archive')).json()
  if (prevRunning && !s.value.running.job) loadBootstrap()
}
let timer
onMounted(() => { load(); timer = setInterval(load, 5000) })
onBeforeUnmount(() => clearInterval(timer))

async function run(job) {
  const r = await fetch(`/api/jobs/${job}`, { method: 'POST' })
  msg.value = (await r.json()).message
  load()
}
// put back the data as it was before an earlier crawl, then re-ingest
async function restore(a) {
  const when = fmt(a.at)
  if (!confirm(en.value ? `Restore the data saved ${when}? Current data is saved first, so this can be undone.`
    : `Khôi phục dữ liệu lưu lúc ${when}? Dữ liệu hiện tại sẽ được lưu lại trước, nên có thể hoàn tác.`)) return
  const r = await fetch(`/api/archive/${a.name}/restore`, { method: 'POST' })
  const j = await r.json()
  msg.value = j.message || j.detail
  load()
}
const JOB_NAME = { restore: ['Trước khi khôi phục', 'Before a restore'], test: ['Thử', 'Test'], manual: ['Lưu tay', 'Manual'] }
const arcJob = j => (JOB[j] ? JOB[j][en.value ? 1 : 0] : JOB_NAME[j]?.[en.value ? 1 : 0] || j)
async function showLog(id) { log.value = { id, text: await (await fetch(`/api/runs/${id}/log`)).text() } }
const fmt = v => (v ? new Date(typeof v === 'number' ? v * 1000 : v).toLocaleString() : '–')
const dur = r => (r.finished ? Math.round((new Date(r.finished) - new Date(r.started)) / 60000) + ' min' : '…')
const JOB = {
  nightly: ['Crawl hằng đêm', 'Nightly crawl', 'Build CN, guide + đối đầu wildlegends, China top, splash, video mới', 'CN builds, wildlegends guides + matchups, China top, splash, new videos'],
  items: ['Chỉ số trang bị', 'Item stats', 'Chạy tự động khi có patch mới', 'Runs by itself on a new patch'],
  china: ['Chỉ China top', 'China top only', 'Top người chơi Trung Quốc', 'Best players in China'],
  wrmeta: ['Hướng dẫn wr-meta', 'wr-meta guides', 'Tự chạy Chủ nhật 04:00 và khi có patch mới', 'Sundays 04:00 and on a new patch'],
  restore: ['Khôi phục dữ liệu', 'Restore data', 'Trả lại bản lưu rồi gộp lại', 'Saved copy put back, then merged'],
  ingest: ['Gộp lại dữ liệu', 'Re-ingest', 'Không tải gì, chỉ gộp lại', 'No downloads, merge only'],
}
const SRC = { 'rpn_items.json': 'riftpatchnotes · items', 'rpn_champions.json': 'riftpatchnotes · CN builds', 'wl_champions.json': 'wildlegends · guides', 'china_top.json': 'wildlegends · China top', 'wl_videos.json': 'Riot · ability videos', 'wrmeta.json': 'wr-meta · guides + tiers' }
const tone = st => ({ ok: 'bg-win/15 text-win', partial: 'bg-even/15 text-even', failed: 'bg-loss/15 text-loss', running: 'bg-hex-400/15 text-hex-300' }[st] || 'bg-white/10 text-mist-400')
</script>

<template>
  <section v-if="s" class="space-y-5">
    <div>
      <div class="eyebrow mb-1">Patch {{ db.meta.patch }} · {{ t('updated') }} {{ fmt(s.meta?.ingested) }}</div>
      <h1 class="font-display text-3xl font-bold uppercase tracking-wide text-mist-100 sm:text-4xl">{{ t('status') }}</h1>
    </div>

    <div class="grid gap-4 md:grid-cols-3">
      <div class="panel p-4">
        <div class="eyebrow mb-1">{{ en ? 'Next nightly crawl' : 'Lần crawl tới' }}</div>
        <div class="font-display text-2xl font-bold text-mist-100">{{ fmt(s.next.nightly) }}</div>
        <div class="text-xs text-mist-400">{{ s.tz }}</div>
      </div>
      <div class="panel p-4">
        <div class="eyebrow mb-1">{{ en ? 'Patch check (every 12 h)' : 'Kiểm tra patch (12 giờ/lần)' }}</div>
        <div class="font-display text-2xl font-bold text-mist-100">{{ s.patchCheck?.patch || s.itemsPatch || '–' }}</div>
        <div class="text-xs text-mist-400">{{ fmt(s.patchCheck?.at) }}<span v-if="s.patchCheck?.error" class="text-loss"> · {{ s.patchCheck.error }}</span></div>
      </div>
      <div class="panel p-4">
        <div class="eyebrow mb-1">{{ en ? 'Now' : 'Đang chạy' }}</div>
        <div class="font-display text-2xl font-bold" :class="s.running.job ? 'text-hex-300' : 'text-mist-400'">{{ s.running.job ? `${s.running.job} · ${s.running.step}` : (en ? 'Idle' : 'Không') }}</div>
      </div>
    </div>

    <div class="panel p-4 sm:p-5">
      <h2 class="panel-title mb-3">{{ en ? 'Run now' : 'Chạy ngay' }}</h2>
      <div class="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
        <button v-for="j in s.jobs" :key="j" @click="run(j)" :disabled="!!s.running.job"
          class="rounded-xl border border-white/[0.07] bg-ink-800/70 p-3 text-left transition hover:border-gold-500/40 disabled:opacity-40">
          <div class="font-semibold text-mist-100">{{ JOB[j]?.[en ? 1 : 0] || j }}</div>
          <div class="text-xs text-mist-400">{{ JOB[j]?.[en ? 3 : 2] }}</div>
        </button>
      </div>
      <p v-if="msg" class="mt-2 text-sm text-mist-300">{{ msg }}</p>
    </div>

    <div class="grid gap-5 lg:grid-cols-[1fr_340px]">
      <div class="panel p-4 sm:p-5">
        <h2 class="panel-title mb-3">{{ en ? 'Recent runs' : 'Các lần chạy gần đây' }}</h2>
        <p v-if="!s.runs.length" class="text-sm text-mist-400">{{ t('noData') }}</p>
        <div v-for="r in s.runs" :key="r.id" class="border-b border-white/[0.05] py-2.5 last:border-0">
          <div class="flex flex-wrap items-center gap-2 text-sm">
            <span class="rounded px-1.5 py-0.5 text-[0.6875rem] font-semibold uppercase" :class="tone(r.status)">{{ r.status }}</span>
            <b class="text-mist-100">{{ JOB[r.job]?.[en ? 1 : 0] || r.job }}</b>
            <span class="text-xs text-mist-400">{{ fmt(r.started) }} · {{ dur(r) }} · {{ r.trigger }}</span>
            <button @click="showLog(r.id)" class="ml-auto text-xs text-mist-400 underline hover:text-mist-100">log</button>
          </div>
          <pre v-if="r.summary" class="mt-1 whitespace-pre-wrap font-sans text-xs text-mist-400">{{ r.summary }}</pre>
        </div>
      </div>
      <div class="panel p-4 sm:p-5">
        <h2 class="panel-title mb-3">{{ en ? 'Data files' : 'Dữ liệu' }}</h2>
        <div v-for="(v, k) in s.files" :key="k" class="flex justify-between gap-2 border-b border-white/[0.05] py-2 text-sm last:border-0">
          <span class="text-mist-300">{{ SRC[k] || k }}</span><span class="text-right text-xs text-mist-400">{{ fmt(v) }}</span>
        </div>
        <div v-if="s.meta" class="mt-3 text-xs leading-relaxed text-mist-400">
          {{ s.meta.items }} items · {{ s.meta.champions }} champions · guides {{ s.meta.withGuide }} · China top {{ s.meta.withChina }} · videos {{ s.meta.withVideo }}
        </div>
      </div>
    </div>

    <div v-if="arc" class="grid gap-4 lg:grid-cols-2">
      <div class="panel p-4 sm:p-5">
        <h2 class="panel-title mb-1">{{ en ? 'Saved copies' : 'Bản lưu dữ liệu' }}</h2>
        <p class="mb-3 text-xs text-mist-400">{{ en ? `Data is saved before every crawl; the last ${arc.keep} are kept.` : `Dữ liệu được lưu trước mỗi lần crawl, giữ ${arc.keep} bản gần nhất.` }}</p>
        <p v-if="!arc.archives.length" class="text-sm text-mist-400">{{ en ? 'None yet: the first one is made before the next crawl.' : 'Chưa có: bản đầu tiên được lưu trước lần crawl tới.' }}</p>
        <div v-for="(a, i) in arc.archives" :key="a.name" class="flex items-center gap-3 border-b border-white/[0.05] py-2 text-sm last:border-0">
          <span class="min-w-0 flex-1">
            <span class="block text-mist-200">{{ fmt(a.at) }}</span>
            <span class="text-xs text-mist-400">{{ en ? 'before' : 'trước' }} · {{ arcJob(a.job) }} · {{ Math.round(a.size / 1024) }} KB</span>
          </span>
          <button class="chip" :disabled="!!s.running.job" :class="s.running.job && 'opacity-40'" @click="restore(a)">{{ en ? 'Restore' : 'Khôi phục' }}</button>
        </div>
      </div>
      <div class="panel p-4 sm:p-5">
        <h2 class="panel-title mb-1">{{ en ? 'Data check' : 'Kiểm tra dữ liệu' }}</h2>
        <p class="mb-3 text-xs text-mist-400">{{ en
          ? 'After each crawl: an entry that lost its content keeps the old copy; a file that lost over 20% is not used.'
          : 'Sau mỗi lần crawl: mục nào bị rỗng thì giữ bản cũ; file nào hụt hơn 20% thì không dùng file mới.' }}</p>
        <template v-if="arc.guard">
          <div class="mb-2 text-xs text-mist-400">{{ fmt(arc.guard.at) }} · {{ arcJob(arc.guard.job) }}</div>
          <p v-if="!arc.guard.notes.length" class="text-sm text-win">✔ {{ en ? 'Nothing unusual' : 'Không có gì bất thường' }}</p>
          <ul v-else class="space-y-1.5 text-sm text-even">
            <li v-for="n in arc.guard.notes" :key="n" class="break-words">⚠ {{ n }}</li>
          </ul>
        </template>
        <p v-else class="text-sm text-mist-400">{{ en ? 'Not run yet.' : 'Chưa chạy lần nào.' }}</p>
      </div>
    </div>

    <Transition name="fade">
      <div v-if="log" class="fixed inset-0 z-40 grid place-items-center bg-ink-950/75 p-3 backdrop-blur-sm" @mousedown.self="log = null">
        <div class="panel flex max-h-[90dvh] w-full max-w-4xl flex-col bg-ink-850 p-4">
          <div class="mb-2 flex justify-between"><h2 class="panel-title">log #{{ log.id }}</h2><button @click="log = null" class="chip">{{ t('close') }} ✕</button></div>
          <pre class="flex-1 overflow-auto rounded-xl bg-ink-950 p-3 text-[0.6875rem] leading-relaxed text-mist-300">{{ log.text }}</pre>
        </div>
      </div>
    </Transition>
  </section>
  <div v-else class="mt-24 text-center text-mist-400">{{ t('loading') }}</div>
</template>
