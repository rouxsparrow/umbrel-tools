// One floating tooltip for the whole app (runes, spells): v-tip="{ title, icon, sub, text }".
// Mouse: shows on hover. Touch: a tap shows it, a tap elsewhere or a scroll hides it.
import { reactive } from 'vue'

export const tip = reactive({ open: false, x: 0, y: 0, below: true, title: '', icon: null, sub: '', text: '' })

let current = null
function show(el) {
  const v = el._tip
  if (!v || !(v.title || v.text)) return
  const r = el.getBoundingClientRect()
  const below = r.bottom + 220 < window.innerHeight || r.top < 240
  Object.assign(tip, { open: true, x: r.left + r.width / 2, y: below ? r.bottom + 8 : r.top - 8, below,
    title: v.title || '', icon: v.icon || null, sub: v.sub || '', text: v.text || '' })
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
  const x = (r.slug && db.runes?.[r.slug]) || Object.values(db.runes || {}).find(y => y.name === r.name) || {}
  return { title: x.name || r.name, icon: x.icon || r.icon, sub: x.short || r.short, text: x.desc || r.desc }
}
