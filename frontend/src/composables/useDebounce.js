import { ref, watch } from 'vue'

export function useDebounce(sourceRef, delayMs = 300, onDebounced) {
  const debounced = ref(sourceRef.value)
  let timer = null

  watch(sourceRef, (val) => {
    if (timer) clearTimeout(timer)
    timer = setTimeout(() => {
      debounced.value = val
      if (onDebounced) onDebounced(val)
    }, delayMs)
  })

  return debounced
}

