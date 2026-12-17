// Turn enemy champion traits into threat metrics, then into item suggestions (rules in seed/situational.json).

const has = (t, k) => t.cls === k || t.alt === k
const isTank = t => t.cls === 'Tank' || t.r?.tough === 3
const isBurst = t => has(t, 'Assassin') || /burst/i.test(t.sub || '')

export function threats(enemies) {
  const T = enemies.map(e => ({ e, t: e.traits || { r: {}, heal: [], shield: [], cc: [] } }))
  const w = t => t.r?.dmg || 2
  const total = T.reduce((s, x) => s + w(x.t), 0) || 1
  const apShare = T.filter(x => x.t.dmg === 'ap').reduce((s, x) => s + w(x.t), 0) / total
  const pick = f => T.filter(x => f(x.t)).map(x => x.e)
  const healV = t => (t.heal.length >= 2 ? 1 : t.heal.length ? 0.5 : 0)
  const shieldV = t => (t.shield.length >= 2 || (t.shield.length && has(t, 'Support')) ? 1 : t.shield.length ? 0.5 : 0)
  const avgTough = T.reduce((s, x) => s + (x.t.r?.tough || 2), 0) / (T.length || 1)
  const tanks = pick(isTank)
  return {
    n: T.length,
    ap: apShare, ad: 1 - apShare,
    heal: T.reduce((s, x) => s + healV(x.t), 0),
    shield: T.reduce((s, x) => s + shieldV(x.t), 0),
    cc: T.reduce((s, x) => s + x.t.cc.length, 0),
    tanks: tanks.length,
    burst: pick(isBurst).length,
    autos: pick(t => has(t, 'Marksman')).length,
    mobile: pick(t => t.r?.mob === 3).length,
    squishy: !tanks.length && avgTough <= 1.5 ? 1 : 0,
    who: {
      ap: pick(t => t.dmg === 'ap'), ad: pick(t => t.dmg === 'ad'),
      heal: pick(t => healV(t) > 0), shield: pick(t => shieldV(t) > 0), cc: pick(t => t.cc.length > 0),
      tanks, burst: pick(isBurst), autos: pick(t => has(t, 'Marksman')), mobile: pick(t => t.r?.mob === 3),
      squishy: tanks.length ? [] : enemies,
    },
  }
}

export function buildClass(champ, lane) {
  const b = champ?.bclass?.[lane]
  if (b) return b
  const t = champ?.traits || {}
  if (t.cls === 'Marksman') return 'ad'
  if (t.cls === 'Mage') return 'ap'
  if (t.cls === 'Tank') return 'tank'
  if (t.cls === 'Support') return 'support'
  return t.dmg || 'ad'
}

// tank supports (Leona, Alistar…) also get the tank items
export function suggest(rules, th, bclass, alsoTank = false) {
  return rules
    .map(r => {
      const v = th[r.metric] ?? 0
      const min = th.n <= 2 ? r.min[0] : r.min[1]
      const items = [...new Set([...(r.items[bclass] || []), ...(alsoTank ? r.items.tank || [] : [])])].slice(0, 4)
      return { ...r, value: v, strength: v / min, on: th.n > 0 && v >= min, items }
    })
    .filter(r => r.on && r.items.length)
    .sort((a, b) => b.strength - a.strength)
}
