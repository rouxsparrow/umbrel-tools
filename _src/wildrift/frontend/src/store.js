import { reactive, ref, watch, computed } from 'vue'

export const lang = ref(localStorage.getItem('wr-lang') || 'vi')
watch(lang, v => localStorage.setItem('wr-lang', v))

export const pins = ref(JSON.parse(localStorage.getItem('wr-pins') || '[]'))
watch(pins, v => localStorage.setItem('wr-pins', JSON.stringify(v)), { deep: true })
export const togglePin = slug => {
  const i = pins.value.indexOf(slug)
  i >= 0 ? pins.value.splice(i, 1) : pins.value.unshift(slug)
}
// pinned items, and the newest patch whose changes to pinned things were marked seen (both per device)
export const itemPins = ref(JSON.parse(localStorage.getItem('wr-pin-items') || '[]'))
watch(itemPins, v => localStorage.setItem('wr-pin-items', JSON.stringify(v)), { deep: true })
export const toggleItemPin = slug => {
  const i = itemPins.value.indexOf(slug)
  i >= 0 ? itemPins.value.splice(i, 1) : itemPins.value.unshift(slug)
}
export const seenPatch = ref(localStorage.getItem('wr-seen-patch') || '')
watch(seenPatch, v => localStorage.setItem('wr-seen-patch', v))

// rank bracket of the official Tencent stats: 2 Master+, 3 Challenger, 4 Legendary (1 Diamond+ is crawled but not offered)
const savedBracket = localStorage.getItem('wr-bracket')
export const bracket = ref(['2', '3', '4'].includes(savedBracket) ? savedBracket : '2')
watch(bracket, v => localStorage.setItem('wr-bracket', v))

// a champion's Tencent stats in the chosen bracket: for `lane`, else its main lane, else its most played lane there
export function txOf(c, lane) {
  const B = c?.tx?.[bracket.value]
  if (!B) return null
  const l = lane || (B[c.main] ? c.main : Object.keys(B).sort((a, b) => B[b].pick - B[a].pick)[0])
  return B[l] ? { ...B[l], lane: l } : null
}

export const db = reactive({ ready: false, error: null, items: [], champions: [], runes: {}, spells: {}, meta: {} })
export const itemBy = computed(() => Object.fromEntries(db.items.map(i => [i.slug, i])))
export const champBy = computed(() => Object.fromEntries(db.champions.map(c => [c.slug, c])))
// an item's name in the chosen language: the Vietnamese one from the wildriftcore translation when there is one
// runes and summoner spells: the registry entry for any rune/spell object (by slug, icon file or name),
// and its name in the chosen language (seed/runes_vi.json)
const lookup = (by, r) => {
  if (!r) return {}
  if (r.slug && by[r.slug]) return by[r.slug]
  const stem = (r.icon || '').split('/').pop().replace(/\.\w+$/, '')
  if (stem && by[stem]) return by[stem]
  const n = norm(r.name || '')
  return Object.values(by).find(y => norm(y.name) === n) || {}
}
export const runeOf = r => lookup(db.runes || {}, r)
export const spellOf = s => lookup(db.spells || {}, s)
export const runeName = r => (lang.value === 'vi' && runeOf(r).nameVi) || r?.name || runeOf(r).name || ''
export const spellName = s => (lang.value === 'vi' && spellOf(s).nameVi) || s?.name || spellOf(s).name || ''
export const itemName = x => {
  const i = (x?.slug && itemBy.value[x.slug]) || x
  return (lang.value === 'vi' && i?.nameVi) || x?.name || i?.name || ''
}

export async function loadBootstrap() {
  try {
    const r = await fetch('/api/bootstrap')
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText)
    Object.assign(db, await r.json(), { ready: true, error: null })
  } catch (e) {
    db.error = String(e.message || e)
    setTimeout(loadBootstrap, 60_000) // first crawl still running: try again in a minute
  }
}

const cache = new Map()
export async function getJSON(url) {
  if (cache.has(url)) return cache.get(url)
  const r = await fetch(url)
  if (!r.ok) throw new Error(r.status === 404 ? 'not found' : r.statusText)
  const d = await r.json()
  cache.set(url, d)
  return d
}

export const norm = s => (s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd').replace(/[^a-z0-9]/g, '')
