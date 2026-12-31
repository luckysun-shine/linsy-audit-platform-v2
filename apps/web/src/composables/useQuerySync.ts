import { watch, type WatchSource } from 'vue'
import { useRoute, useRouter, type LocationQueryRaw } from 'vue-router'

export function queryText(value: unknown) {
  if (typeof value === 'string') return value
  if (Array.isArray(value) && typeof value[0] === 'string') return value[0]
  return ''
}

function serializeQuery(query: Record<string, unknown>) {
  return Object.keys(query)
    .sort()
    .map(key => `${key}=${queryText(query[key])}`)
    .join('&')
}

type QueryBinding = {
  get: () => string | number | boolean | null | undefined
  set: (value: string) => void
  empty?: string | number | boolean | null
}

export function useQuerySync(bindings: Record<string, QueryBinding>) {
  const route = useRoute()
  const router = useRouter()
  let applying = false

  function encoded(binding: QueryBinding) {
    const value = binding.get()
    if (value === undefined || value === null || value === '' || value === false) return ''
    if (binding.empty !== undefined && String(value) === String(binding.empty)) return ''
    return String(value)
  }

  function readFromRoute() {
    applying = true
    Object.entries(bindings).forEach(([key, binding]) => {
      const next = queryText(route.query[key])
      if (encoded(binding) !== next) binding.set(next)
    })
    applying = false
  }

  function writeToRoute() {
    if (applying) return
    const next: LocationQueryRaw = { ...route.query }
    Object.entries(bindings).forEach(([key, binding]) => {
      const value = encoded(binding)
      if (value) next[key] = value
      else delete next[key]
    })
    if (serializeQuery(next) === serializeQuery(route.query)) return
    void router.replace({ query: next })
  }

  watch(() => route.fullPath, readFromRoute, { immediate: true })
  watch(
    Object.values(bindings).map(binding => (() => encoded(binding)) as WatchSource),
    writeToRoute,
  )

  return { readFromRoute, writeToRoute }
}
