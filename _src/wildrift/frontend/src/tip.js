import { runeOf, spellOf, runeName, spellName } from './store'
// One floating tooltip for the whole app (runes, spells): v-tip="{ title, icon, sub, text }".
// Mouse: shows on hover. Touch: a tap shows it, a tap elsewhere or a scroll hides it.
import { reactive } from 'vue'

export const tip = reactive({ open: false, x: 0, y: 0, below: true, title: '', icon: null, sub: '', text: '', when: null, top: 0, bottom: 0, l: 0, r: 0 })

let current = null
function show(el) {
  const v = el._tip
  if (!v || !(v.title || v.text)) return
  const r = el.getBoundingClientRect()
  const below = r.bottom + 220 < window.innerHeight || r.top < 240
  Object.assign(tip, { open: true, x: r.left + r.width / 2, y: below ? r.bottom + 8 : r.top - 8, below,
    title: v.title || '', icon: v.icon || null, sub: v.sub || '', text: v.text || '', when: null })
  current = el
}
export function hideTip() {
  tip.open = false
  current = null
}
if (typeof window !== 'undefined') {
  window.addEventListener('scroll', hideTip, { passive: true, capture: true })
  window.addEventListener('pointerdown', e => { if (current && !current.contains(e.target)) hideTip() })
}

export const vTip = {
  mounted(el, b) {
    el._tip = b.value
    el._enter = e => { if (e.pointerType !== 'touch') show(el) }
    el._leave = e => { if (e.pointerType !== 'touch') hideTip() }
    el._tap = e => { if (e.pointerType === 'touch') { current === el ? hideTip() : show(el) } }
    el.addEventListener('pointerenter', el._enter)
    el.addEventListener('pointerleave', el._leave)
    el.addEventListener('pointerup', el._tap)
  },
  updated(el, b) { el._tip = b.value },
  beforeUnmount(el) {
    el.removeEventListener('pointerenter', el._enter)
    el.removeEventListener('pointerleave', el._leave)
    el.removeEventListener('pointerup', el._tap)
    if (current === el) hideTip()
  },
}

// tooltip content for a rune reference ({slug, name, icon}), filled from the rune registry
import { db } from './store'
export function runeTip(r) {
  const x = runeOf(r), vi = lang.value === 'vi'
  return { title: runeName(r), icon: x.icon || r.icon, sub: (vi && x.shortVi) || x.short || r.short,
    text: (vi && x.descVi) || x.desc || r.desc }
}
// a summoner spell; `note` is a guide's own line about it (wr-meta), shown instead of the generic text
export function spellTip(s, note) {
  const x = spellOf(s), vi = lang.value === 'vi'
  return { title: spellName(s), icon: x.icon || s.icon, text: note || (vi && x.descVi) || s.desc || x.desc }
}

// Item hover card with "when to buy" (mouse only: on touch the tap opens the item page).
// v-item-tip="{slug, name, icon}"; the item's page data is fetched once on first hover.
import { whenOf, loadItem } from './itemWhen'
import { itemName, lang } from './store'
async function showItem(el) {
  const v = el._item
  if (!v?.slug) return
  current = el
  const doc = await loadItem(v.slug)
  if (current !== el || !doc) return
  let w = whenOf(doc)
  // no "when to buy" for this item: a plain card with its name, cost and the wr-meta tip if there is one
  if (!w.summary.length && !w.buy.length && !w.avoid.length) w = null
  const plain = w ? '' : (doc.wmTip?.[lang.value === 'en' ? 'en' : 'vi'] || '')
  const r = el.getBoundingClientRect()
  const below = r.bottom + 340 < window.innerHeight || r.top < 360
  Object.assign(tip, { open: true, x: r.left + r.width / 2, y: below ? r.bottom + 8 : r.top - 8, below,
    title: itemName(doc), icon: doc.icon || v.icon || null, sub: doc.cost ? `${doc.cost}g` : '', text: plain, when: w, top: r.top, bottom: r.bottom, l: r.left, r: r.right })
}
export const vItemTip = {
  mounted(el, b) {
    el._item = b.value
    el._ienter = e => { if (e.pointerType !== 'touch') showItem(el) }
    el._ileave = e => { if (e.pointerType !== 'touch') hideTip() }
    el.addEventListener('pointerenter', el._ienter)
    el.addEventListener('pointerleave', el._ileave)
  },
  updated(el, b) { el._item = b.value },
  beforeUnmount(el) {
    el.removeEventListener('pointerenter', el._ienter)
    el.removeEventListener('pointerleave', el._ileave)
    if (current === el) hideTip()
  },
}

// tooltip content for one of a champion's abilities: key "Q", "E2", "(R)", "P"/"PASSIVE"; null when unknown (AA, spells...)
const SK_LABEL = { passive: ['Nội tại', 'Passive'] }
export function skillTip(champ, key) {
  const k = String(key || '').toUpperCase().replace(/[()\s]/g, '')
  const id = k.startsWith('P') ? 'passive' : 'QWER'.includes(k[0]) && k ? k[0].toLowerCase() : null
  const sk = id && (champ?.wl?.skills || []).find(x => x.key === id)
  if (!sk) return null
  const vi = lang.value !== 'en'
  const raw = (vi && sk.descVi) || sk.desc || ''
  return { title: sk.name, icon: sk.icon, sub: SK_LABEL[id]?.[vi ? 0 : 1] || id.toUpperCase(),
    text: raw.replace(/^\[[^\]]+\](,\s*\[[^\]]+\])*\s*\n?/, '') }
}
