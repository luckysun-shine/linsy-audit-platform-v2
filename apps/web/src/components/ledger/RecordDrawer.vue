<template>
  <Teleport to="body">
    <Transition name="drawer">
      <div v-if="open" class="drawer-layer">
        <div class="drawer-mask" aria-hidden="true" @click="requestClose"></div>
        <aside
          class="record-drawer"
          role="dialog"
          aria-modal="true"
          :aria-label="title"
        >
          <header class="drawer-head">
            <div class="head-copy">
              <span class="head-eyebrow">{{ eyebrow }}</span>
              <h2>{{ title }}</h2>
              <p v-if="description">{{ description }}</p>
            </div>
            <button
              class="close-btn"
              type="button"
              aria-label="关闭抽屉"
              @click="requestClose"
            >
              <el-icon><Close /></el-icon>
            </button>
          </header>

          <div ref="bodyRef" class="drawer-body">
            <section class="form-section">
              <div class="section-head">
                <div>
                  <h3>基本信息</h3>
                  <p>带 <b class="req-star">*</b> 为提交必填项，保存草稿可暂不填全</p>
                </div>
                <span v-if="requiredCount" class="field-stat tabular-nums">
                  必填完成 {{ filledRequiredCount }}/{{ requiredCount }}
                </span>
              </div>

              <div class="form-grid">
                <div
                  v-for="field in fields"
                  :key="field.key"
                  class="field-item"
                  :data-field-key="field.key"
                  :class="{
                    wide: field.wide,
                    locked: field.readonly,
                    invalid: Boolean(fieldErrors[field.key]),
                  }"
                >
                  <span class="field-label">
                    {{ field.label }}
                    <b v-if="field.required" class="req-star">*</b>
                    <em v-if="field.readonly" class="readonly-tag">只读</em>
                  </span>

                  <el-input
                    v-if="field.multiline"
                    v-model="draft[field.key]"
                    type="textarea"
                    :rows="4"
                    :placeholder="field.placeholder || `请输入${field.label}`"
                    :readonly="field.readonly"
                    :disabled="field.readonly"
                    @input="clearError(field.key)"
                  />

                  <el-select
                    v-else-if="field.options"
                    v-model="draft[field.key]"
                    filterable
                    clearable
                    :disabled="field.readonly"
                    :placeholder="field.placeholder || `搜索或选择${field.label}`"
                    style="width: 100%"
                    @change="clearError(field.key)"
                  >
                    <el-option
                      v-for="option in field.options"
                      :key="option.value"
                      :label="option.label"
                      :value="option.value"
                    />
                  </el-select>

                  <el-date-picker
                    v-else-if="field.type === 'date' || field.type === 'month'"
                    v-model="draft[field.key]"
                    :type="field.type === 'month' ? 'month' : 'date'"
                    :value-format="field.type === 'month' ? 'YYYY-MM' : 'YYYY-MM-DD'"
                    :placeholder="field.placeholder || `请选择${field.label}`"
                    :disabled="field.readonly"
                    clearable
                    style="width: 100%"
                    @change="clearError(field.key)"
                  />

                  <el-input
                    v-else
                    v-model="draft[field.key]"
                    :type="field.type === 'number' ? 'number' : 'text'"
                    :placeholder="field.placeholder || `请输入${field.label}`"
                    :readonly="field.readonly"
                    :disabled="field.readonly"
                    :clearable="!field.readonly"
                    @input="clearError(field.key)"
                  />

                  <small v-if="fieldErrors[field.key]" class="field-error">
                    {{ fieldErrors[field.key] }}
                  </small>
                </div>
              </div>
            </section>

            <slot name="extra"></slot>

            <div class="audit-hint">
              <el-icon><InfoFilled /></el-icon>
              <span>本记录的新增、字段修改及状态变更均会自动写入审监操作日志，确保全过程可追溯。</span>
            </div>
          </div>

          <footer class="drawer-footer">
            <span class="dirty-state">
              <template v-if="isDirty">
                <i class="dirty-dot"></i>
                有未保存的修改
              </template>
              <template v-else>
                按 <kbd>Esc</kbd> 可快速关闭
              </template>
            </span>
            <div class="footer-actions">
              <button class="btn-cancel" type="button" :disabled="saving" @click="requestClose">取消</button>
              <button
                v-if="showDraft"
                class="btn-draft"
                type="button"
                :disabled="saving"
                @click="save('draft')"
              >
                {{ saving ? '正在保存…' : '保存草稿' }}
              </button>
              <button class="btn-submit" type="button" :disabled="saving" @click="save('submit')">
                {{ saving ? '正在保存…' : submitText }}
              </button>
            </div>
          </footer>
        </aside>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { Close, InfoFilled } from '@element-plus/icons-vue'
import { confirmAction } from '@/utils/feedback'
import type { LedgerOption, LedgerRow } from '@/types/ledger'

export interface DrawerField {
  key: string
  label: string
  type?: string
  placeholder?: string
  required?: boolean
  wide?: boolean
  multiline?: boolean
  readonly?: boolean
  options?: LedgerOption[]
}

const props = withDefaults(
  defineProps<{
    open: boolean
    title: string
    eyebrow?: string
    description?: string
    fields: DrawerField[]
    record?: LedgerRow | null
    submitText?: string
    showDraft?: boolean
    saving?: boolean
  }>(),
  {
    eyebrow: 'LEDGER RECORD',
    description: '完善记录信息并保存至业务台账',
    record: null,
    submitText: '保存记录',
    showDraft: true,
    saving: false,
  },
)

const emit = defineEmits<{
  close: []
  save: [record: Record<string, unknown>, mode: 'draft' | 'submit']
}>()

const bodyRef = ref<HTMLElement | null>(null)
const draft = reactive<Record<string, any>>({})
const initialSnapshot = ref('')
const fieldErrors = reactive<Record<string, string>>({})

function resetForm() {
  Object.keys(draft).forEach(key => delete draft[key])
  Object.keys(fieldErrors).forEach(key => delete fieldErrors[key])
  props.fields.forEach(field => {
    draft[field.key] = props.record?.[field.key] ?? ''
  })
  initialSnapshot.value = JSON.stringify(draft)
}

watch(
  () => [props.open, props.record] as const,
  ([isOpen]) => {
    if (isOpen) {
      resetForm()
    }
  },
  { immediate: true, deep: true },
)

const requiredFields = computed(() => props.fields.filter(f => f.required))
const requiredCount = computed(() => requiredFields.value.length)
const filledRequiredCount = computed(
  () => requiredFields.value.filter(f => String(draft[f.key] ?? '').trim() !== '').length,
)
const isDirty = computed(() => JSON.stringify(draft) !== initialSnapshot.value)

function clearError(key: string) {
  if (fieldErrors[key]) delete fieldErrors[key]
}

async function validateBeforeSubmit() {
  Object.keys(fieldErrors).forEach(key => delete fieldErrors[key])
  let firstInvalidKey = ''
  for (const field of props.fields) {
    if (!field.required) continue
    const val = draft[field.key]
    if (val === undefined || val === null || String(val).trim() === '') {
      fieldErrors[field.key] = field.options ? `请选择${field.label}` : `请填写${field.label}`
      if (!firstInvalidKey) firstInvalidKey = field.key
    }
  }
  if (firstInvalidKey) {
    await nextTick()
    const target = bodyRef.value?.querySelector(`[data-field-key="${firstInvalidKey}"]`)
    target?.scrollIntoView({ behavior: 'smooth', block: 'center' })
    return false
  }
  return true
}

async function save(mode: 'draft' | 'submit') {
  if (props.saving) return
  if (mode === 'submit') {
    const ok = await validateBeforeSubmit()
    if (!ok) return
  }
  emit('save', { ...draft, id: props.record?.id, version: props.record?.version }, mode)
}

async function requestClose() {
  if (props.saving) return
  if (isDirty.value && !await confirmAction({ title: '放弃未保存的修改', message: '当前修改还没有保存，关闭后将丢失。', confirmText: '放弃修改', cancelText: '继续编辑' })) return
  emit('close')
}

function handleKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape' && props.open) {
    void requestClose()
  }
}

watch(
  () => props.open,
  isOpen => {
    if (typeof document === 'undefined') return
    if (isOpen) {
      document.body.style.overflow = 'hidden'
      window.addEventListener('keydown', handleKeydown)
    } else {
      document.body.style.overflow = ''
      window.removeEventListener('keydown', handleKeydown)
    }
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  if (typeof document !== 'undefined') {
    document.body.style.overflow = ''
  }
  window.removeEventListener('keydown', handleKeydown)
})
</script>

<style scoped>
.drawer-layer {
  position: fixed;
  inset: 0;
  z-index: 200;
}

.drawer-mask {
  position: absolute;
  inset: 0;
  background: rgba(15, 38, 46, 0.36);
  backdrop-filter: blur(3px);
}

.record-drawer {
  position: absolute;
  inset: 0 0 0 auto;
  width: min(640px, 100vw);
  display: flex;
  flex-direction: column;
  border-top: 3px solid var(--linsy-immersive);
  background: var(--color-bg);
  box-shadow: -18px 0 48px rgba(15, 38, 46, 0.16);
}

/* ── Header ── */
.drawer-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 20px 24px 18px;
  border-bottom: 1px solid var(--color-border);
  background: var(--color-surface);
}

.head-copy {
  min-width: 0;
}

.head-eyebrow {
  display: inline-block;
  color: var(--linsy-accent-text);
  font-size: 12px;
  font-weight: var(--weight-semibold);
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

.drawer-head h2 {
  margin: 5px 0 4px;
  color: var(--color-text);
  font-size: 20px;
  font-weight: var(--weight-semibold);
  letter-spacing: -0.02em;
}

.drawer-head p {
  margin: 0;
  color: var(--color-text-secondary);
  font-size: 13px;
  line-height: 1.5;
}

.close-btn {
  width: 34px;
  height: 34px;
  flex-shrink: 0;
  display: grid;
  place-items: center;
  border: 1px solid var(--color-border);
  border-radius: 9px;
  color: var(--color-text-secondary);
  background: var(--color-surface-soft);
  cursor: pointer;
  transition: background-color var(--motion-fast), border-color var(--motion-fast), color var(--motion-fast);
}

.close-btn:hover {
  border-color: var(--linsy-immersive);
  color: var(--linsy-immersive);
  background: var(--linsy-immersive-soft);
}

/* ── Body ── */
.drawer-body {
  flex: 1;
  overflow-y: auto;
  padding: 20px 24px 24px;
}

.form-section {
  padding: 20px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  box-shadow: var(--shadow-subtle);
}

.section-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 18px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--color-border);
}

.section-head h3 {
  margin: 0;
  color: var(--color-text);
  font-size: 15px;
  font-weight: var(--weight-semibold);
}

.section-head p {
  margin: 3px 0 0;
  color: var(--color-text-tertiary);
  font-size: 12px;
}

.field-stat {
  flex-shrink: 0;
  padding: 3px 9px;
  border-radius: 999px;
  color: var(--linsy-immersive);
  font-size: 12px;
  font-weight: var(--weight-medium);
  background: var(--linsy-immersive-soft);
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.form-grid .field-item {
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.form-grid .field-item.wide {
  grid-column: 1 / -1;
}

.form-grid .field-item.invalid :deep(.el-input__wrapper),
.form-grid .field-item.invalid :deep(.el-select__wrapper),
.form-grid .field-item.invalid :deep(.el-textarea__inner) {
  box-shadow: 0 0 0 1px var(--color-danger) inset !important;
  background-color: #fffafb;
}

.form-grid .field-item.locked :deep(.el-input__wrapper),
.form-grid .field-item.locked :deep(.el-select__wrapper),
.form-grid .field-item.locked :deep(.el-textarea__inner) {
  background-color: var(--color-surface-soft);
}

.field-label {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-bottom: 6px;
  color: var(--color-text);
  font-size: 13px;
  font-weight: var(--weight-medium);
}

.req-star {
  color: var(--color-danger);
  font-weight: var(--weight-semibold);
}

.readonly-tag {
  margin-left: auto;
  padding: 1px 6px;
  border-radius: 5px;
  color: var(--color-text-tertiary);
  font-size: 12px;
  font-style: normal;
  font-weight: var(--weight-regular);
  background: var(--color-surface-muted);
}

.form-grid input,
.form-grid select,
.form-grid textarea {
  width: 100%;
  min-height: 38px;
  padding: 8px 11px;
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-sm);
  outline: 0;
  color: var(--color-text);
  font: inherit;
  font-size: 13px;
  background: var(--color-surface);
  transition: border-color var(--motion-fast), box-shadow var(--motion-fast), background-color var(--motion-fast);
}

.form-grid input::placeholder,
.form-grid textarea::placeholder {
  color: var(--color-text-tertiary);
}

.form-grid input:focus,
.form-grid select:focus,
.form-grid textarea:focus {
  border-color: var(--linsy-immersive);
  box-shadow: 0 0 0 3px rgba(0, 88, 109, 0.1);
}

.form-grid textarea {
  min-height: 92px;
  resize: vertical;
  line-height: 1.6;
}

.form-grid label.locked input,
.form-grid label.locked select,
.form-grid label.locked textarea {
  border-color: var(--color-border);
  color: var(--linsy-immersive);
  font-weight: var(--weight-medium);
  background: var(--color-surface-soft);
  cursor: not-allowed;
}

.form-grid label.invalid input,
.form-grid label.invalid select,
.form-grid label.invalid textarea {
  border-color: var(--color-danger);
  background: #fffafb;
}

.form-grid label.invalid input:focus,
.form-grid label.invalid select:focus,
.form-grid label.invalid textarea:focus {
  box-shadow: 0 0 0 3px rgba(212, 73, 83, 0.12);
}

.field-error {
  margin-top: 5px;
  color: var(--color-danger);
  font-size: 12px;
}

.audit-hint {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 14px;
  padding: 11px 14px;
  border: 1px solid rgba(0, 88, 109, 0.12);
  border-radius: var(--radius-sm);
  color: var(--color-text-secondary);
  font-size: 12px;
  line-height: 1.5;
  background: var(--linsy-immersive-soft);
}

.audit-hint .el-icon {
  color: var(--linsy-immersive);
  flex-shrink: 0;
}

/* ── Footer ── */
.drawer-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 24px;
  border-top: 1px solid var(--color-border);
  background: var(--color-surface);
}

.dirty-state {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--color-text-tertiary);
  font-size: 12px;
}

.dirty-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--color-warning);
}

.dirty-state kbd {
  padding: 1px 5px;
  border: 1px solid var(--color-border-strong);
  border-radius: 4px;
  font-family: var(--font-mono);
  font-size: 12px;
  background: var(--color-surface-soft);
}

.footer-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.footer-actions button {
  min-width: 84px;
  height: 36px;
  padding: 0 15px;
  border-radius: var(--radius-sm);
  font-size: 13px;
  font-weight: var(--weight-medium);
  cursor: pointer;
  transition: background-color var(--motion-fast), border-color var(--motion-fast), color var(--motion-fast);
}

.btn-cancel {
  border: 1px solid var(--color-border-strong);
  color: var(--color-text-secondary);
  background: var(--color-surface);
}

.btn-cancel:hover {
  border-color: var(--color-text-secondary);
  color: var(--color-text);
}

.btn-draft {
  border: 1px solid rgba(0, 88, 109, 0.28);
  color: var(--linsy-immersive);
  background: var(--linsy-immersive-soft);
}

.btn-draft:hover {
  border-color: var(--linsy-immersive);
  background: #dfeff1;
}

.btn-submit {
  border: 1px solid var(--linsy-immersive);
  color: #ffffff;
  background: var(--linsy-immersive);
  box-shadow: 0 4px 12px rgba(0, 88, 109, 0.16);
}

.btn-submit:hover {
  border-color: var(--linsy-immersive-hover);
  background: var(--linsy-immersive-hover);
}

/* ── Transition ── */
.drawer-enter-active,
.drawer-leave-active {
  transition: opacity 0.22s ease;
}

.drawer-enter-active .record-drawer,
.drawer-leave-active .record-drawer {
  transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1);
}

.drawer-enter-from,
.drawer-leave-to {
  opacity: 0;
}

.drawer-enter-from .record-drawer,
.drawer-leave-to .record-drawer {
  transform: translateX(100%);
}

@media (max-width: 560px) {
  .drawer-head {
    padding: 16px 18px;
  }

  .drawer-body {
    padding: 14px 16px;
  }

  .form-section {
    padding: 16px;
  }

  .form-grid {
    grid-template-columns: 1fr;
  }

  .form-grid label.wide {
    grid-column: auto;
  }

  .drawer-footer {
    padding: 12px 16px;
  }

  .dirty-state,
  .btn-draft {
    display: none;
  }
}
</style>
