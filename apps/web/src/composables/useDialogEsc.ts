import { onMounted, onUnmounted, type Ref } from 'vue'

export function useDialogEsc(isOpen: Ref<boolean> | (() => boolean), close: () => void) {
  function opened() {
    return typeof isOpen === 'function' ? isOpen() : isOpen.value
  }

  function onKeydown(event: KeyboardEvent) {
    if (event.key !== 'Escape' || !opened()) return
    event.preventDefault()
    close()
  }

  onMounted(() => window.addEventListener('keydown', onKeydown))
  onUnmounted(() => window.removeEventListener('keydown', onKeydown))
}
