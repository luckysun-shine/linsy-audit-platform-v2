import { ref, watch, type Ref } from 'vue'

export function usePersistentSelection(storageKey: string, defaults: string[] = []): Ref<string[]> {
  let initial = [...defaults]

  try {
    const saved = window.localStorage.getItem(storageKey)
    if (saved) {
      const parsed = JSON.parse(saved)
      if (Array.isArray(parsed)) initial = parsed.filter((item): item is string => typeof item === 'string')
    }
  } catch {
    // Storage may be unavailable in a restricted browser. Keep the in-memory selection usable.
  }

  const selection = ref([...new Set(initial)])
  watch(selection, value => {
    try {
      window.localStorage.setItem(storageKey, JSON.stringify(value))
    } catch {
      // Ignore persistence errors; the current session still works normally.
    }
  }, { deep: true })

  return selection
}
