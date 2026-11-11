<template>
  <Teleport to="body">
    <Transition name="drawer">
      <div v-if="open" class="drawer-layer" @keydown.esc="$emit('close')">
        <button class="drawer-mask" aria-label="关闭记录面板" @click="$emit('close')"></button>
        <aside class="record-drawer" role="dialog" aria-modal="true" :aria-label="title">
          <header>
            <div><span>{{ eyebrow }}</span><h2>{{ title }}</h2><p>{{ description }}</p></div>
            <button type="button" aria-label="关闭" @click="$emit('close')"><el-icon><Close /></el-icon></button>
          </header>
          <div class="drawer-body">
            <section class="form-section">
              <div class="section-title"><h3>基本信息</h3><span>带 * 为必填项</span></div>
              <div class="form-grid">
                <label v-for="field in fields" :key="field.key" :class="{ wide: field.wide, locked: field.readonly }">
                  <span>{{ field.label }}<b v-if="field.required">*</b></span>
                  <textarea v-if="field.multiline" v-model="draft[field.key]" :placeholder="field.placeholder" :readonly="field.readonly" rows="4"></textarea>
                  <select v-else-if="field.options" v-model="draft[field.key]" :disabled="field.readonly"><option value="">请选择</option><option v-for="option in field.options" :key="option.value" :value="option.value">{{ option.label }}</option></select>
                  <input v-else v-model="draft[field.key]" :type="field.type || 'text'" :placeholder="field.placeholder" :readonly="field.readonly" />
                </label>
              </div>
            </section>
            <section class="form-section">
              <div class="section-title"><h3>协同与附件</h3><span>支持全过程留痕</span></div>
              <button class="upload-zone" type="button"><el-icon :size="24"><UploadFilled /></el-icon><strong>点击上传或拖拽文件至此</strong><span>支持 PDF、Word、Excel、图片，单个文件不超过 50MB</span></button>
              <div class="audit-hint"><el-icon><InfoFilled /></el-icon><span>创建、编辑、附件变更和状态流转均会写入操作日志。</span></div>
            </section>
          </div>
          <footer><button class="cancel" type="button" @click="$emit('close')">取消</button><button class="draft" type="button" @click="save('draft')">保存草稿</button><button class="submit" type="button" @click="save('submit')">{{ submitText }}</button></footer>
        </aside>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup lang="ts">
import { reactive, watch } from 'vue'
import { Close, InfoFilled, UploadFilled } from '@element-plus/icons-vue'
import type { LedgerOption, LedgerRow } from '@/types/ledger'

export interface DrawerField { key: string; label: string; type?: string; placeholder?: string; required?: boolean; wide?: boolean; multiline?: boolean; readonly?: boolean; options?: LedgerOption[] }
const props = withDefaults(defineProps<{ open: boolean; title: string; eyebrow?: string; description?: string; fields: DrawerField[]; record?: LedgerRow | null; submitText?: string }>(), {
  eyebrow: 'LEDGER RECORD', description: '完善记录信息并保存至业务台账', record: null, submitText: '保存记录'
})
const emit = defineEmits<{ close: []; save: [record: Record<string, unknown>, mode: 'draft' | 'submit'] }>()
const draft = reactive<Record<string, any>>({})
watch(() => [props.open, props.record] as const, () => {
  Object.keys(draft).forEach(key => delete draft[key])
  props.fields.forEach(field => { draft[field.key] = props.record?.[field.key] ?? '' })
}, { immediate: true, deep: true })
function save(mode: 'draft' | 'submit') { emit('save', { ...draft, id: props.record?.id }, mode) }
</script>

<style scoped>
.drawer-layer { position: fixed; inset: 0; z-index: 200; }.drawer-mask { position: absolute; inset: 0; width: 100%; border: 0; background: rgba(0,38,47,.3); backdrop-filter: blur(3px); }.record-drawer { position: absolute; inset: 0 0 0 auto; width: min(620px,100vw); display: flex; flex-direction: column; background: #f7faf9; box-shadow: -20px 0 60px rgba(0,50,62,.18); }.record-drawer > header { display: flex; align-items: flex-start; justify-content: space-between; padding: 24px 26px 20px; color: white; background: linear-gradient(135deg,var(--linsy-immersive-deep),var(--linsy-immersive)); }.record-drawer header span { color: var(--linsy-vitality); font-size:11px; font-weight: 800; letter-spacing: .16em; }.record-drawer h2 { margin: 6px 0; font-size: 22px; }.record-drawer header p { margin: 0; color: rgba(255,255,255,.65); font-size: 11px; }.record-drawer header button { width: 34px; height: 34px; display: grid; place-items: center; border: 1px solid rgba(255,255,255,.2); border-radius: 10px; color: white; background: rgba(255,255,255,.08); cursor: pointer; }.drawer-body { flex: 1; overflow-y: auto; padding: 20px; }.form-section { margin-bottom: 16px; padding: 20px; border: 1px solid var(--color-border); border-radius: var(--radius-md); background: white; }.section-title { display: flex; align-items: baseline; justify-content: space-between; margin-bottom: 17px; }.section-title h3 { margin: 0; font-size: 14px; }.section-title span { color: var(--color-text-tertiary); font-size:11px; }.form-grid { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 15px; }.form-grid label { min-width: 0; }.form-grid label.wide { grid-column: 1/-1; }.form-grid label > span { display: block; margin-bottom: 6px; color: var(--color-text-secondary); font-size:12px; font-weight: 600; }.form-grid label b { margin-left: 3px; color: var(--color-danger); }.form-grid input,.form-grid select,.form-grid textarea { width: 100%; padding: 10px 11px; border: 1px solid var(--color-border); border-radius: 9px; outline: 0; color: var(--color-text); font: inherit; font-size: 11px; background: #fbfdfc; }.form-grid input:focus,.form-grid select:focus,.form-grid textarea:focus { border-color: var(--linsy-vitality-strong); box-shadow: 0 0 0 3px rgba(58,239,208,.12); }.form-grid textarea { resize: vertical; }.upload-zone { width: 100%; display: grid; place-items: center; gap: 6px; padding: 24px; border: 1px dashed #b6ccca; border-radius: 12px; color: var(--linsy-immersive); background: var(--color-surface-soft); cursor: pointer; }.upload-zone strong { font-size: 11px; }.upload-zone span { color: var(--color-text-tertiary); font-size:11px; }.audit-hint { display: flex; align-items: center; gap: 7px; margin-top: 12px; padding: 10px; border-radius: 9px; color: var(--color-text-secondary); font-size:11px; background: var(--linsy-immersive-soft); }.record-drawer > footer { display: flex; justify-content: flex-end; gap: 8px; padding: 15px 20px; border-top: 1px solid var(--color-border); background: white; }.record-drawer footer button { min-width: 86px; padding: 9px 14px; border: 1px solid var(--color-border); border-radius: 9px; font-size: 11px; background: white; cursor: pointer; }.record-drawer footer .submit { border-color: var(--linsy-immersive); color: white; background: var(--linsy-immersive); }.record-drawer footer .draft { color: var(--linsy-immersive); border-color: #a9c8c4; }.drawer-enter-active,.drawer-leave-active { transition: opacity var(--motion); }.drawer-enter-active .record-drawer,.drawer-leave-active .record-drawer { transition: transform var(--motion); }.drawer-enter-from,.drawer-leave-to { opacity: 0; }.drawer-enter-from .record-drawer,.drawer-leave-to .record-drawer { transform: translateX(100%); }
.record-drawer header span { font-size: 11px; }.record-drawer h2 { font-size: 25px; }.record-drawer header p { font-size: 13px; }.section-title h3 { font-size: 17px; }.section-title span,.form-grid label > span { font-size: 13px; }.form-grid input,.form-grid select,.form-grid textarea { padding: 12px; font-size: 13px; }.upload-zone strong { font-size: 13px; }.upload-zone span,.audit-hint { font-size: 12px; }.record-drawer footer button { min-height: 40px; font-size: 13px; }
.form-grid label.locked input,.form-grid label.locked select,.form-grid label.locked textarea{color:var(--linsy-immersive);font-weight:700;background:var(--linsy-immersive-soft);cursor:not-allowed}
@media (max-width: 560px) { .record-drawer > header { padding: 20px; }.drawer-body { padding: 12px; }.form-section { padding: 16px; }.form-grid { grid-template-columns: 1fr; }.form-grid label.wide { grid-column: auto; }.record-drawer > footer { position: sticky; bottom: 0; }.record-drawer footer .draft { display: none; } }
</style>
