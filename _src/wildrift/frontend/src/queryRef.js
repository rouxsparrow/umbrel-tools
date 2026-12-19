// A piece of view state (a tab, "show all", a sort) kept in the URL query instead of the component, so it survives
// opening an item or a champion and coming back. The default value is left out of the URL.
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

export function queryRef(key, def) {
  const route = useRoute(), router = useRouter()
  return computed({
    get: () => {
      const v = route.query[key]
      if (v == null) return def
      return typeof def === 'number' ? Number(v) || 0 : typeof def === 'boolean' ? v === '1' : String(v)
    },
    set: v => {
      const out = v === def || v === '' || v == null ? undefined : typeof def === 'boolean' ? (v ? '1' : undefined) : String(v)
      router.replace({ query: { ...route.query, [key]: out } })
    },
  })
}
