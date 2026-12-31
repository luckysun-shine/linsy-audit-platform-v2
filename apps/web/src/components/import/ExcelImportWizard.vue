<template>
  <article
    class="import-wizard"
    :class="{ 'is-dragging': dragging, 'has-result': Boolean(batch) }"
    @dragover.prevent="onDragOver"
    @dragleave.prevent="onDragLeave"
    @drop.prevent="onDrop"
  >
    <input
      ref="fileInput"
      class="file-input"
      type="file"
      accept=".xlsx,.csv"
      @change="selectFile"
    />

    <div class="wizard-steps" aria-label="导入步骤">
      <span :class="{ done: Boolean(batch), active: !batch }"><i>1</i>下载模板并填写</span>
      <em class="step-line"></em>
      <span :class="{ done: batch?.status === 'committed', active: Boolean(batch) && batch?.status !== 'committed' }"><i>2</i>上传预检校验</span>
      <em class="step-line"></em>
      <span :class="{ done: batch?.status === 'committed' }"><i>3</i>确认入库生效</span>
    </div>

    <div v-if="!batch" class="picker">
      <div class="picker-icon">
        <el-icon :size="30"><UploadFilled /></el-icon>
      </div>
      <h2>{{ title || '导入业务明细' }}</h2>
      <p>{{ description || '请先下载导入模板，按表头填写后上传或拖拽至此处。系统会先识别表头并校验全部记录，预检不会写入业务数据。' }}</p>
      <div class="picker-actions">
        <button class="btn-secondary" type="button" :disabled="downloading" @click="downloadTemplate">
          <el-icon><Download /></el-icon>
          <span>{{ downloading ? '正在下载…' : '下载导入模板' }}</span>
        </button>
        <button class="btn-primary" type="button" :disabled="loading" @click="fileInput?.click()">
          <el-icon><Upload /></el-icon>
          <span>{{ loading ? '正在预检…' : '选择文件或拖拽至此' }}</span>
        </button>
      </div>
      <small>支持 .xlsx / .csv · 上限 20 MB · 最多 10,000 行 · 公式单元格需先粘贴为值</small>
    </div>

    <div v-else class="result">
      <header class="result-head">
        <div>
          <span class="result-eyebrow">IMPORT PREFLIGHT</span>
          <h2>{{ batch.originalName }}</h2>
          <p>{{ batch.sheetName }} · 表头第 {{ batch.headerRow }} 行</p>
        </div>
        <span class="status-badge" :class="batch.status">{{ statusLabel }}</span>
      </header>

      <div class="counts">
        <div class="count-card">
          <small>读取明细</small>
          <strong class="tabular-nums">{{ batch.totalCount }}</strong>
        </div>
        <div class="count-card valid">
          <small>校验通过</small>
          <strong class="tabular-nums">{{ batch.validCount }}</strong>
        </div>
        <div class="count-card" :class="{ invalid: batch.errorCount > 0 }">
          <small>错误明细</small>
          <strong class="tabular-nums">{{ batch.errorCount }}</strong>
        </div>
      </div>

      <p v-if="batch.failureMessage" class="failure">
        <el-icon><WarningFilled /></el-icon>
        <span>{{ batch.failureMessage }}</span>
      </p>

      <div v-if="errorSamples.length" class="errors">
        <div class="errors-head">
          <strong>需要修正的内容</strong>
          <small v-if="errorSamples.length > 5">展示前 5 项，批次详情保留完整定位</small>
        </div>
        <ul>
          <li v-for="(item, index) in errorSamples.slice(0, 5)" :key="index">
            <b class="tabular-nums">第 {{ item.row }} 行</b>
            <span>{{ item.column || item.field }}：{{ item.message }}</span>
          </li>
        </ul>
      </div>

      <footer class="result-footer">
        <p v-if="batch.status === 'ready' && !canCommit" class="hint">{{ commitHint }}</p>
        <div class="footer-btns">
          <button class="btn-secondary" type="button" :disabled="loading" @click="reset">重新选择</button>
          <button
            v-if="batch.status === 'ready'"
            class="btn-primary"
            type="button"
            :disabled="loading || !canCommit"
            @click="commit"
          >
            {{ loading ? '正在入库…' : commitLabel }}
          </button>
          <button
            v-if="batch.status === 'committed'"
            class="btn-danger"
            type="button"
            :disabled="loading"
            @click="rollback"
          >
            {{ loading ? '正在回滚…' : '回滚本批次' }}
          </button>
        </div>
      </footer>
    </div>
  </article>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { Download, Upload, UploadFilled, WarningFilled } from '@element-plus/icons-vue'
import { importRepository, type ImportBatch } from '@/api/imports'
import { confirmAction, notifyError, notifySuccess } from '@/utils/feedback'

const props = withDefaults(
  defineProps<{
    templateCode: string
    targetVersionId?: string
    context?: Record<string, unknown>
    title?: string
    description?: string
    commitText?: string
    requireTargetVersion?: boolean
    commitHint?: string
    templateFileName?: string
  }>(),
  {
    commitText: '确认入库',
    requireTargetVersion: false,
    commitHint: '请先补齐入库所需条件。',
  },
)

const emit = defineEmits<{
  completed: [batch: ImportBatch]
  rolledBack: [batch: ImportBatch]
}>()

const fileInput = ref<HTMLInputElement>()
const loading = ref(false)
const downloading = ref(false)
const dragging = ref(false)
const batch = ref<ImportBatch | null>(null)

const errorSamples = computed(() => batch.value?.summary?.errorSamples || [])
const canCommit = computed(() => !props.requireTargetVersion || Boolean(props.targetVersionId))
const commitLabel = computed(() => props.commitText)
const statusLabel = computed(
  () =>
    ({
      ready: '预检通过',
      preflight_failed: '预检未通过',
      committed: '已入库',
      rolled_back: '已回滚',
    })[batch.value?.status || ''] || batch.value?.status,
)

async function downloadTemplate() {
  downloading.value = true
  try {
    const blob = (await importRepository.downloadTemplate(
      props.templateCode,
      props.context || {},
    )) as unknown as Blob
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = props.templateFileName || `${props.templateCode}-导入模板.xlsx`
    link.click()
    URL.revokeObjectURL(url)
    notifySuccess('导入模板已下载')
  } catch (err: any) {
    notifyError(err?.message || '导入模板下载失败')
  } finally {
    downloading.value = false
  }
}

async function runPreflight(file: File) {
  if (!/\.(xlsx|csv)$/i.test(file.name)) {
    notifyError('仅支持上传 .xlsx 或 .csv 格式文件')
    return
  }
  loading.value = true
  try {
    const res = await importRepository.preflight(file, props.templateCode, {
      ...(props.context || {}),
      ...(props.targetVersionId ? { targetVersionId: props.targetVersionId } : {}),
    })
    batch.value = res.data
  } catch (err: any) {
    notifyError(err?.message || '文件预检失败，请检查模板格式')
  } finally {
    loading.value = false
  }
}

async function selectFile(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0]
  if (!file) return
  await runPreflight(file)
}

function onDragOver() {
  if (!batch.value && !loading.value) dragging.value = true
}

function onDragLeave() {
  dragging.value = false
}

async function onDrop(event: DragEvent) {
  dragging.value = false
  if (batch.value || loading.value) return
  const file = event.dataTransfer?.files?.[0]
  if (file) await runPreflight(file)
}

async function commit() {
  if (!batch.value) return
  loading.value = true
  try {
    batch.value = (await importRepository.commit(batch.value.id)).data
    notifySuccess('导入数据已成功入库')
    emit('completed', batch.value)
  } catch (err: any) {
    notifyError(err?.message || '数据入库失败，请稍后重试')
  } finally {
    loading.value = false
  }
}

async function rollback() {
  if (!batch.value) return
  if (!await confirmAction({ title: '回滚本批次', message: '回滚会撤销本批次已写入的数据，且不能自动恢复。确认继续？', confirmText: '确认回滚', type: 'warning' })) return
  loading.value = true
  try {
    batch.value = (await importRepository.rollback(batch.value.id)).data
    notifySuccess('已回滚本批次导入数据')
    emit('rolledBack', batch.value)
  } catch (err: any) {
    notifyError(err?.message || '批次回滚失败，请稍后重试')
  } finally {
    loading.value = false
  }
}

function reset() {
  batch.value = null
  if (fileInput.value) fileInput.value.value = ''
}
</script>

<style scoped>
.import-wizard {
  border: 1.5px dashed rgba(0, 88, 109, 0.24);
  border-radius: var(--radius-lg);
  background: linear-gradient(180deg, #ffffff 0%, #f6fbfa 100%);
  transition: border-color var(--motion-fast), background-color var(--motion-fast), box-shadow var(--motion-fast);
}

.import-wizard.is-dragging {
  border-color: var(--linsy-immersive);
  background: #edf8f6;
  box-shadow: 0 0 0 4px rgba(0, 88, 109, 0.08);
}

.import-wizard.has-result {
  border-style: solid;
  border-color: var(--color-border);
  background: var(--color-surface);
  box-shadow: var(--shadow-card);
}

.file-input {
  display: none;
}

.wizard-steps {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 14px 20px;
  border-bottom: 1px solid var(--color-border);
  font-size: 12px;
  color: var(--color-text-tertiary);
}

.wizard-steps span {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.wizard-steps i {
  width: 20px;
  height: 20px;
  display: grid;
  place-items: center;
  border-radius: 50%;
  color: var(--color-text-tertiary);
  font-size: 12px;
  font-style: normal;
  font-weight: var(--weight-semibold);
  background: var(--color-surface-muted);
}

.wizard-steps span.active {
  color: var(--linsy-immersive);
  font-weight: var(--weight-medium);
}

.wizard-steps span.active i {
  color: #ffffff;
  background: var(--linsy-immersive);
}

.wizard-steps span.done {
  color: var(--color-success);
}

.wizard-steps span.done i {
  color: #ffffff;
  background: var(--color-success);
}

.step-line {
  width: 28px;
  height: 1px;
  background: var(--color-border-strong);
}

.picker {
  min-height: 250px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 26px 24px;
  text-align: center;
}

.picker-icon {
  width: 56px;
  height: 56px;
  display: grid;
  place-items: center;
  border-radius: 16px;
  color: var(--linsy-immersive);
  background: var(--linsy-immersive-soft);
}

.picker h2 {
  margin: 14px 0 6px;
  color: var(--color-text);
  font-size: 18px;
  font-weight: var(--weight-semibold);
}

.picker p {
  max-width: 520px;
  margin: 0;
  color: var(--color-text-secondary);
  font-size: 13px;
  line-height: 1.65;
}

.picker-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 10px;
  margin: 18px 0 12px;
}

.picker small {
  color: var(--color-text-tertiary);
  font-size: 12px;
}

.btn-secondary,
.btn-primary,
.btn-danger {
  height: 36px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 0 15px;
  border-radius: var(--radius-sm);
  font-size: 13px;
  font-weight: var(--weight-medium);
  cursor: pointer;
  transition: background-color var(--motion-fast), border-color var(--motion-fast), color var(--motion-fast);
}

.btn-secondary {
  border: 1px solid var(--color-border-strong);
  color: var(--color-text);
  background: var(--color-surface);
}

.btn-secondary:hover:not(:disabled) {
  border-color: var(--linsy-immersive);
  color: var(--linsy-immersive);
}

.btn-primary {
  border: 1px solid var(--linsy-immersive);
  color: #ffffff;
  background: var(--linsy-immersive);
}

.btn-primary:hover:not(:disabled) {
  border-color: var(--linsy-immersive-hover);
  background: var(--linsy-immersive-hover);
}

.btn-danger {
  border: 1px solid rgba(212, 73, 83, 0.28);
  color: var(--color-danger);
  background: var(--color-danger-soft);
}

.btn-danger:hover:not(:disabled) {
  border-color: var(--color-danger);
}

button:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

/* ── Result View ── */
.result {
  padding: 20px 24px;
}

.result-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}

.result-eyebrow {
  display: inline-block;
  color: var(--linsy-accent-text);
  font-size: 12px;
  font-weight: var(--weight-semibold);
  letter-spacing: 0.12em;
}

.result-head h2 {
  margin: 4px 0 3px;
  color: var(--color-text);
  font-size: 17px;
  font-weight: var(--weight-semibold);
}

.result-head p {
  margin: 0;
  color: var(--color-text-secondary);
  font-size: 12px;
}

.status-badge {
  flex-shrink: 0;
  padding: 4px 10px;
  border-radius: 999px;
  color: var(--color-warning);
  font-size: 12px;
  font-weight: var(--weight-medium);
  background: var(--color-warning-soft);
}

.status-badge.ready,
.status-badge.committed {
  color: var(--color-success);
  background: var(--color-success-soft);
}

.status-badge.preflight_failed {
  color: var(--color-danger);
  background: var(--color-danger-soft);
}

.counts {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin: 18px 0;
}

.count-card {
  padding: 14px 16px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-surface-soft);
}

.count-card small {
  display: block;
  color: var(--color-text-secondary);
  font-size: 12px;
}

.count-card strong {
  display: block;
  margin-top: 6px;
  color: var(--color-text);
  font-family: var(--font-mono);
  font-size: 24px;
  font-weight: var(--weight-semibold);
}

.count-card.valid strong {
  color: var(--color-success);
}

.count-card.invalid strong {
  color: var(--color-danger);
}

.failure {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0 0 12px;
  padding: 10px 12px;
  border-radius: var(--radius-sm);
  color: var(--color-danger);
  font-size: 13px;
  background: var(--color-danger-soft);
}

.errors {
  margin-top: 12px;
  padding: 14px 16px;
  border: 1px solid rgba(212, 73, 83, 0.2);
  border-radius: var(--radius-sm);
  background: #fffafb;
}

.errors-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.errors-head strong {
  color: var(--color-danger);
  font-size: 13px;
}

.errors-head small {
  color: var(--color-text-tertiary);
  font-size: 12px;
}

.errors ul {
  margin: 0;
  padding: 0;
  list-style: none;
}

.errors li {
  display: grid;
  grid-template-columns: 74px 1fr;
  gap: 10px;
  padding: 6px 0;
  border-top: 1px solid rgba(212, 73, 83, 0.12);
  font-size: 12px;
}

.errors li b {
  color: var(--color-danger);
}

.errors li span {
  color: var(--color-text-secondary);
}

.result-footer {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 12px;
  margin-top: 18px;
  padding-top: 14px;
  border-top: 1px solid var(--color-border);
}

.hint {
  margin: 0 auto 0 0;
  color: var(--color-warning);
  font-size: 12px;
}

.footer-btns {
  display: flex;
  align-items: center;
  gap: 8px;
}

@media (max-width: 640px) {
  .wizard-steps {
    display: none;
  }

  .counts {
    grid-template-columns: 1fr;
  }
}
</style>
