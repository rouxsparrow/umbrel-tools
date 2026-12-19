// "When to buy" for an item: summary + buy/avoid lists, from the wildriftcore page when there is one,
// else Claude's write-up. Used by the item page and by the item hover card.
import { lang, getJSON } from './store'
import { L } from './i18n'

export function whenOf(it) {
  const en = lang.value === 'en'
  const c = it.content || {}
  const wf = it.wrcFull?.[en ? 'en' : 'vi'] || null
  const summary = wf?.summary?.length ? wf.summary : [c.summary ? L(c.summary) : it.wrc?.summary || ''].filter(Boolean)
  const buy = wf?.buy || (en && c.buy_en ? c.buy_en : it.guide?.buy || [])
  const avoid = wf?.avoid || (en && c.avoid_en ? c.avoid_en : it.guide?.avoid || [])
  return { summary, buy, avoid }
}

const cache = new Map()
export function loadItem(slug) {
  if (!cache.has(slug)) cache.set(slug, getJSON(`/api/items/${slug}`).catch(() => { cache.delete(slug); return null }))
  return cache.get(slug)
}
