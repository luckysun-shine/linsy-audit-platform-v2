<template>
  <div class="sync-mask" @mousedown.self="requestClose">
    <form
      ref="panel"
      class="sync-dialog"
      :class="size"
      role="dialog"
      aria-modal="true"
      :aria-label="title"
      novalidate
      @submit.prevent="$emit('submit')"
      @keydown.esc.stop="requestClose"
      @keydown.enter="guardEnter"
    >
      <header class="sync-dialog__head">
        <div>
          <h2>{{ title }}</h2>
          <p v-if="subtitle" class="sync-note">{{ subtitle }}</p>
        </div>
        <button class="sync-icon" type="button" aria-label="关闭" @click="requestClose">×</button>
      </header>
      <slot name="steps" />
      <div class="sync-dialog__body"><slot /></div>
      <p v-if="error" class="sync-alert is-danger sync-dialog__error" role="alert">{{ error }}</p>
      <footer class="sync-dialog__foot"><slot name="footer" /></footer>
    </form>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { ElMessageBox } from 'element-plus'

const props = withDefaults(defineProps<{
  title: string
  subtitle?: string
  error?: string
  dirty?: boolean
  busy?: boolean
  size?: 'small' | 'large'
}>(), { subtitle: '', error: '', dirty: false, busy: false, size: 'large' })

const emit = defineEmits<{ close: []; submit: [] }>()
const panel = ref<HTMLFormElement | null>(null)
let previous: HTMLElement | null = null

async function requestClose() {
  if (props.busy) return
  if (props.dirty) {
    try {
      await ElMessageBox.confirm('当前修改还没有保存，确定关闭吗？', '放弃修改', { confirmButtonText: '放弃修改', cancelButtonText: '继续编辑', type: 'warning' })
    } catch { return }
  }
  emit('close')
}

function guardEnter(event: KeyboardEvent) {
  const target = event.target as HTMLElement
  if (props.size === 'large' && target.tagName === 'INPUT' && !target.closest('.el-select, .el-autocomplete')) event.preventDefault()
}

onMounted(() => {
  previous = document.activeElement as HTMLElement | null
  document.body.style.overflow = 'hidden'
  const first = panel.value?.querySelector<HTMLElement>('[data-autofocus]') || panel.value?.querySelector<HTMLElement>('.sync-dialog__body input')
  first?.focus()
})
onBeforeUnmount(() => {
  document.body.style.overflow = ''
  previous?.focus?.()
})

defineExpose({ requestClose })
</script>
