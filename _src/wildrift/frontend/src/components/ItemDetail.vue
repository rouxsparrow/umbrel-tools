<script setup>
// Everything about one item: when to buy, strategy, stats, passives, recipe, who builds it, FAQ, patch history.
import { computed, ref } from 'vue'
import { queryRef } from '../queryRef'
import { db, lang, itemBy, champBy, itemName, itemPins, toggleItemPin } from '../store'
import PatchBadge from './PatchBadge.vue'
import PatchHistory from './PatchHistory.vue'
import { t, L, laneName, timeName, wrClass, pct, statName } from '../i18n'
import WrIcon from './WrIcon.vue'
import ItemRef from './ItemRef.vue'
import WrBar from './WrBar.vue'
import { whenOf } from '../itemWhen'

const p = defineProps({ item: Object })
const it = computed(() => p.item)
const en = computed(() => lang.value === 'en')
const c = computed(() => it.value.content || {})
// the full wildriftcore page when there is one (seed/wrc_items.json), else Claude's write-up (seed/item_content.json)
const wf = computed(() => it.value.wrcFull?.[en.value ? 'en' : 'vi'] || null)
const when = computed(() => whenOf(it.value))
const summary = computed(() => when.value.summary)
const buy = computed(() => when.value.buy)
const avoid = computed(() => when.value.avoid)
const mistakes = computed(() => wf.value?.mistakes || (c.value.mistakes ? L(c.value.mistakes) : []))
const contexts = computed(() => wf.value?.contexts
  || (c.value.contexts || []).map(x => ({ title: en.value ? x.title_en : x.title_vi, text: en.value ? x.text_en : x.text_vi })))
const faq = computed(() => (wf.value?.faq?.length ? wf.value.faq
  : (c.value.faq || []).map(f => ({ q: en.value ? f.q_en : f.q_vi, a: en.value ? f.a_en : f.a_vi }))))
const meta = computed(() => {
  const m = wf.value?.meta || {}
  return [['metaPower', m.power], ['metaCue', m.cue], ['metaWant', m.want], ['signature', wf.value?.signature]].filter(x => x[1])
})
const refOf = s => { const x = itemBy.value[s.slug || s]; return x ? { slug: x.slug, name: x.name, icon: x.icon } : { slug: null, name: s.name || s } }
const users = computed(() => it.value.users || [])
const showAllUsers = queryRef('users', false)
const usersShown = computed(() => (showAllUsers.value ? users.value : users.value.slice(0, 8)))
const maxPick = computed(() => Math.max(1, ...users.value.map(u => u.pick)))
const related = computed(() => {
  const own = (it.value.related || []).filter(r => r.relation !== 'Builds from').map(r => r.slug)
  return [...new Set([...own, ...(wf.value?.relItems || [])])].filter(s => s !== it.value.slug).map(s => ({ slug: s }))
})
</script>

<template>
  <div class="space-y-5">
    <header class="flex items-start gap-4">
      <WrIcon :src="it.icon" :name="it.name" :size="72" class="rounded-2xl ring-2 ring-gold-500/50" />
      <div class="min-w-0 flex-1">
        <div class="flex items-start gap-2">
          <h2 class="min-w-0 flex-1 font-display text-3xl font-bold uppercase leading-tight tracking-wide text-white">{{ itemName(it) }}</h2>
          <button @click="toggleItemPin(it.slug)" class="chip shrink-0" :class="itemPins.includes(it.slug) && 'chip-on'">★ <span class="hidden sm:inline">{{ itemPins.includes(it.slug) ? t('unpin') : t('pin') }}</span></button>
        </div>
        <div v-if="itemName(it) !== it.name" class="text-sm text-mist-300">{{ it.name }}</div>
        <div class="mt-1 flex flex-wrap items-center gap-2 text-sm">
          <span v-if="it.cost" class="font-semibold text-gold-300">{{ it.cost }} {{ t('gold') }}</span>
          <PatchBadge v-if="db.meta.latestPatch?.items[it.slug]" :type="db.meta.latestPatch.items[it.slug]" />
          <span v-if="it.time" class="rounded-full bg-hex-400/15 px-2 py-0.5 text-xs text-hex-300">{{ timeName(it.time) }}</span>
          <span v-if="it.role" class="rounded-full bg-white/[0.06] px-2 py-0.5 text-xs text-mist-300">{{ it.role.toLowerCase() }}</span>
          <span v-for="tg in it.tags" :key="tg" class="rounded-full bg-white/[0.04] px-2 py-0.5 text-xs text-mist-400">{{ tg }}</span>
        </div>
        <div v-if="meta.length" class="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs">
          <span v-for="[k, v] in meta" :key="k"><span class="text-mist-400">{{ t(k) }}:</span> <b class="font-semibold text-mist-100">{{ v }}</b></span>
        </div>
      </div>
    </header>

    <section v-if="summary.length || buy.length" class="rounded-2xl border border-gold-500/20 bg-gold-500/[0.04] p-4">
      <h3 class="panel-title mb-2 text-gold-300">{{ t('when') }}</h3>
      <p v-for="(x, i) in summary" :key="i" class="text-[0.9375rem] leading-relaxed" :class="i ? 'mt-2 text-mist-300' : 'text-mist-100'">{{ x }}</p>
      <div v-if="buy.length || avoid.length" class="mt-4 grid gap-4 sm:grid-cols-2">
        <div v-if="buy.length">
          <div class="eyebrow mb-1.5 text-win">✔ {{ t('buy') }}</div>
          <ul class="space-y-1.5 text-sm text-mist-200"><li v-for="x in buy" :key="x" class="flex gap-2"><span class="text-win">•</span>{{ x }}</li></ul>
        </div>
        <div v-if="avoid.length">
          <div class="eyebrow mb-1.5 text-loss">✘ {{ t('avoid') }}</div>
          <ul class="space-y-1.5 text-sm text-mist-200"><li v-for="x in avoid" :key="x" class="flex gap-2"><span class="text-loss">•</span>{{ x }}</li></ul>
        </div>
      </div>
    </section>

    <section v-if="it.wmTip" class="rounded-2xl border border-white/[0.06] bg-ink-800/40 p-4">
      <div class="mb-2 flex items-baseline justify-between gap-2">
        <h3 class="panel-title">{{ t('wmItemTip') }}</h3>
        <span class="text-[0.6875rem] text-mist-400">wr-meta</span>
      </div>
      <p class="text-sm leading-relaxed text-mist-300">{{ it.wmTip[en ? 'en' : 'vi'] }}</p>
    </section>

    <section v-if="c.strategy && !wf">
      <h3 class="panel-title mb-2">{{ t('strategy') }}</h3>
      <p class="text-sm leading-relaxed text-mist-300">{{ L(c.strategy) }}</p>
    </section>

    <section v-if="wf?.compare?.length">
      <h3 class="panel-title mb-2">{{ t('compare') }}</h3>
      <div class="space-y-2">
        <div v-for="x in wf.compare" :key="x.vs" class="rounded-xl bg-ink-800/60 p-3 text-sm">
          <div class="mb-1.5 flex items-center gap-2">
            <WrIcon :src="it.icon" :name="it.name" :size="26" />
            <span class="text-xs font-semibold uppercase tracking-wider text-mist-400">vs</span>
            <ItemRef :item="refOf(x.vs)" :size="26" label class="font-semibold" />
          </div>
          <p class="leading-relaxed text-mist-300">{{ x.text }}</p>
        </div>
      </div>
    </section>

    <section v-if="wf?.examples?.length">
      <h3 class="panel-title mb-2">{{ t('examples') }}</h3>
      <div class="grid gap-2 sm:grid-cols-2">
        <RouterLink v-for="x in wf.examples" :key="x.name" :to="x.champ ? `/c/${x.champ}` : ''" class="flex gap-3 rounded-xl bg-ink-800/60 p-3 text-sm hover:bg-white/[0.05]">
          <WrIcon :src="champBy[x.champ]?.icon" :name="x.name" :size="36" round class="shrink-0" />
          <div><div class="font-semibold text-mist-100">{{ x.name }}</div><div class="leading-relaxed text-mist-300">{{ x.text }}</div></div>
        </RouterLink>
      </div>
    </section>

    <div class="grid gap-5 sm:grid-cols-2">
      <section v-if="Object.keys(it.stats || {}).length">
        <h3 class="panel-title mb-2">{{ t('stats') }}</h3>
        <dl class="divide-y divide-white/[0.05] rounded-xl bg-ink-800/60 px-3">
          <div v-for="(v, k) in it.stats" :key="k" class="flex justify-between py-2 text-sm"><dt class="text-mist-400">{{ k }}</dt><dd class="font-semibold text-mist-100">{{ v }}</dd></div>
        </dl>
      </section>
      <section v-if="(it.recipe || []).length || (it.buildsInto || []).length">
        <h3 class="panel-title mb-2">{{ t('recipe') }}</h3>
        <div class="flex flex-wrap gap-2"><ItemRef v-for="r in it.recipe" :key="r.slug" :item="refOf(r)" :size="36" label class="rounded-lg bg-ink-800/60 py-1 pl-1 pr-2.5" /></div>
        <template v-if="(it.buildsInto || []).length">
          <h3 class="eyebrow mb-2 mt-4">{{ t('buildsInto') }}</h3>
          <div class="flex flex-wrap gap-1.5"><ItemRef v-for="s in it.buildsInto" :key="s" :item="refOf(s)" :size="36" /></div>
        </template>
      </section>
    </div>

    <section v-if="(it.passives || []).length">
      <h3 class="panel-title mb-2">{{ t('passives') }}</h3>
      <div class="space-y-2">
        <div v-for="ps in it.passives" :key="ps.label" class="rounded-xl bg-ink-800/60 p-3 text-sm">
          <div class="mb-0.5 font-semibold text-hex-300">{{ ps.label }}</div>
          <div class="leading-relaxed text-mist-300">{{ ps.text }}</div>
        </div>
      </div>
    </section>

    <section v-if="users.length">
      <h3 class="panel-title mb-2">{{ t('usedBy') }} <span class="text-mist-400">({{ users.length }})</span></h3>
      <div class="grid gap-x-5 gap-y-2 sm:grid-cols-2">
        <RouterLink v-for="u in usersShown" :key="u.champ + u.role" :to="`/c/${u.champ}?lane=${u.role}`" class="flex items-center gap-3 rounded-lg px-1 py-1 hover:bg-white/[0.03]">
          <WrIcon :src="champBy[u.champ]?.icon" :name="champBy[u.champ]?.name" :size="34" round />
          <div class="min-w-0 flex-1">
            <div class="flex items-baseline justify-between gap-2 text-sm">
              <span class="truncate"><b class="font-medium text-mist-100">{{ champBy[u.champ]?.name }}</b> <span class="text-xs text-mist-400">{{ laneName(u.role) }}{{ u.kind === 'boots' ? ' · ' + t('boots').toLowerCase() : '' }}</span></span>
              <span class="shrink-0 text-xs"><b class="text-mist-100">{{ pct(u.pick) }}</b> · <span :class="wrClass(u.wr)">{{ pct(u.wr) }}</span></span>
            </div>
            <WrBar :value="u.pick" :max="maxPick" :wr="u.wr" />
          </div>
        </RouterLink>
      </div>
      <button v-if="users.length > 8" @click="showAllUsers = !showAllUsers" class="mt-2 text-sm text-mist-400 hover:text-mist-100">{{ showAllUsers ? t('showLess') : `+ ${users.length - 8}` }}</button>
      <p class="mt-2 text-[0.6875rem] text-mist-400">{{ en ? '% of games with this item in the first 3 items (or these boots), CN Diamond+.' : '% trận có món này trong 3 món đầu (hoặc chọn giày này), Kim Cương+ server Trung Quốc.' }}</p>
    </section>

    <section v-if="contexts.length">
      <h3 class="panel-title mb-2">{{ t('contexts') }}</h3>
      <div class="grid gap-2 sm:grid-cols-2">
        <div v-for="x in contexts" :key="x.title" class="rounded-xl bg-ink-800/60 p-3 text-sm">
          <div class="mb-1 font-semibold text-mist-100">{{ x.title }}</div>
          <div class="leading-relaxed text-mist-300">{{ x.text }}</div>
        </div>
      </div>
    </section>

    <section v-if="mistakes.length">
      <h3 class="panel-title mb-2">{{ t('mistakes') }}</h3>
      <ul class="space-y-1.5 text-sm text-mist-300"><li v-for="x in mistakes" :key="x" class="flex gap-2"><span class="text-even">!</span>{{ x }}</li></ul>
    </section>

    <section v-if="faq.length">
      <h3 class="panel-title mb-2">{{ t('faq') }}</h3>
      <details v-for="f in faq" :key="f.q" class="group border-b border-white/[0.06] py-2.5 text-sm">
        <summary class="cursor-pointer list-none font-medium text-mist-100 marker:hidden"><span class="mr-2 inline-block text-mist-400 transition group-open:rotate-90">›</span>{{ f.q }}</summary>
        <p class="mt-2 pl-5 leading-relaxed text-mist-300">{{ f.a }}</p>
      </details>
    </section>

    <section v-if="related.length">
      <h3 class="panel-title mb-2">{{ t('related') }}</h3>
      <div class="flex flex-wrap gap-2"><ItemRef v-for="r in related" :key="r.slug" :item="refOf(r)" :size="32" label class="rounded-lg bg-ink-800/60 py-1 pl-1 pr-2.5" /></div>
    </section>

    <details v-if="(it.history || []).length" class="group rounded-xl bg-ink-800/40 p-3">
      <summary class="cursor-pointer list-none font-display text-sm font-bold uppercase tracking-[0.14em] text-mist-200">
        <span class="mr-1 inline-block transition group-open:rotate-90">›</span> {{ t('history') }} ({{ it.history.length }})
      </summary>
      <p v-if="it.status" class="mt-2 text-xs text-mist-400">{{ it.status }}</p>
      <PatchHistory :entries="it.history" :show="99" class="mt-3" />
    </details>

    <p class="text-[0.6875rem] leading-relaxed text-mist-400">
      {{ t('sources') }}:
      <a v-if="it.rpnUrl" :href="it.rpnUrl" target="_blank" class="underline hover:text-mist-200">riftpatchnotes</a>
      <template v-if="it.wrc?.url"> · <a :href="it.wrc.url" target="_blank" class="underline hover:text-mist-200">wildriftcore</a></template>
      <template v-if="wf"> · {{ en ? 'when to buy, comparisons, champion examples, contexts, mistakes and FAQ from wildriftcore' : 'nên/tránh mua, so sánh, tướng tiêu biểu, bối cảnh, lỗi thường gặp và FAQ lấy từ wildriftcore' }}</template>
      <template v-else-if="it.content || it.guide"> · {{ en ? 'buy/avoid, strategy, contexts, mistakes and FAQ written by Claude from current stats and build data' : 'nên/tránh mua, chiến thuật, bối cảnh, lỗi thường gặp và FAQ do Claude viết dựa trên chỉ số và dữ liệu build hiện tại' }}</template>
    </p>
  </div>
</template>
