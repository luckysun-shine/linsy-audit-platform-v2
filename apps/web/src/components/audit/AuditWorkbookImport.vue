<template>
  <section class="business-import">
    <input ref="fileInput" type="file" accept=".xlsx" @change="selectFile" />
    <div v-if="!batch" class="picker">
      <el-icon><UploadFilled /></el-icon>
      <h3>导入审计项目管理系统</h3>
      <p>模板与现用《审计项目管理系统》一致，含「项目、问题发现、整改任务」三张表。可先下载模板填写，也可直接上传现用台账；预检通过后确认入库。</p>
      <div class="picker-actions">
        <button type="button" :disabled="downloading" @click="downloadTemplate">{{ downloading ? '正在下载…' : '下载导入模板' }}</button>
        <button class="primary" type="button" :disabled="loading" @click="fileInput?.click()">{{ loading ? '正在上传并预检…' : '选择 .xlsx 文件' }}</button>
      </div>
      <small>单文件不超过 20 MB；预检失败不会写入业务表。确认入库按业务编码新增或覆盖更新，可直接重导现用台账。</small>
    </div>
    <template v-else>
      <header>
        <div>
          <span>IMPORT BATCH · {{ batch.id.slice(0, 8) }}</span>
          <h3>{{ batch.originalName }}</h3>
          <p>源文件与 {{ batch.totalCount }} 条预检明细已保存</p>
        </div>
        <em :class="batch.status">{{ statusLabel }}</em>
      </header>
      <div class="counts">
        <article><b>{{ batch.totalCount }}</b><span>读取明细</span></article>
        <article><b>{{ batch.validCount }}</b><span>校验通过</span></article>
        <article :class="{ bad: batch.errorCount }"><b>{{ batch.errorCount }}</b><span>错误行</span></article>
      </div>
      <div class="sheets">
        <article v-for="sheet in batch.summary.sheets || []" :key="sheet.code">
          <span>{{ sheet.label }}</span>
          <b>{{ sheet.sourceSheet || '未识别' }}</b>
          <small>{{ sheet.validCount }}/{{ sheet.totalCount }} 条通过 · {{ sheet.errorCount }} 项错误</small>
          <p v-if="sheet.missingHeaders?.length">缺少字段：{{ sheet.missingHeaders.join('、') }}</p>
        </article>
      </div>
      <section v-if="errors.length" class="errors">
        <b>需要修正的内容</b>
        <article v-for="(item, index) in errors" :key="index">
          <span>{{ item.row ? `第 ${item.row} 行` : '工作表' }} · {{ item.field }}</span>
          <p>{{ item.message }}</p>
        </article>
      </section>
      <section v-if="batch.status === 'committed'" class="success">
        已自动存储：项目 {{ batch.summary.saved?.projects || 0 }}、问题 {{ batch.summary.saved?.issues || 0 }}、整改任务 {{ batch.summary.saved?.rectifications || 0 }}
        <template v-if="batch.summary.updated">（新增 {{ totalCreated }} · 更新 {{ totalUpdated }}）</template>。
      </section>
      <footer>
        <button type="button" @click="reset">选择其他文件</button>
        <button v-if="batch.status === 'ready'" class="primary" type="button" :disabled="loading" @click="commit">{{ loading ? '正在写入…' : '确认入库并自动存储' }}</button>
        <button v-if="batch.status === 'committed'" class="danger" type="button" :disabled="loading" @click="rollback">回滚本批次</button>
      </footer>
    </template>
    <p v-if="error" class="failure">{{ error }}</p>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { UploadFilled } from '@element-plus/icons-vue'
import { auditRepository, type BusinessImportBatch } from '@/api/audit'
import { confirmAction } from '@/utils/feedback'

const emit = defineEmits<{ committed: [batch: BusinessImportBatch] }>()
const fileInput = ref<HTMLInputElement>()
const loading = ref(false)
const downloading = ref(false)
const error = ref('')
const batch = ref<BusinessImportBatch | null>(null)
const errors = computed(() => batch.value?.summary.errorSamples || [])
const statusLabel = computed(() => ({
  ready: '预检通过',
  preflight_failed: '需要修正',
  committed: '已入库',
  rolled_back: '已回滚',
} as Record<string, string>)[batch.value?.status || ''] || batch.value?.status)
const totalCreated = computed(() => Object.values(batch.value?.summary.created || {}).reduce((sum, value) => sum + Number(value || 0), 0))
const totalUpdated = computed(() => Object.values(batch.value?.summary.updated || {}).reduce((sum, value) => sum + Number(value || 0), 0))

function message(e: any) {
  return e?.response?.data?.message || e?.message || '导入处理失败'
}

async function downloadTemplate() {
  downloading.value = true
  error.value = ''
  try {
    const blob = await auditRepository.downloadWorkbookTemplate() as unknown as Blob
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = '审计项目管理系统导入模板.xlsx'
    link.click()
    URL.revokeObjectURL(url)
  } catch (e) {
    error.value = message(e)
  } finally {
    downloading.value = false
  }
}

async function selectFile(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0]
  if (!file) return
  loading.value = true
  error.value = ''
  try {
    batch.value = (await auditRepository.preflightPersistentWorkbook(file)).data
  } catch (e) {
    error.value = message(e)
  } finally {
    loading.value = false
  }
}

async function commit() {
  if (!batch.value) return
  loading.value = true
  error.value = ''
  try {
    batch.value = (await auditRepository.commitPersistentWorkbook(batch.value.id)).data
    emit('committed', batch.value)
    window.setTimeout(() => window.location.reload(), 650)
  } catch (e) {
    error.value = message(e)
  } finally {
    loading.value = false
  }
}

async function rollback() {
  if (!batch.value) return
  if (!await confirmAction({ title: '回滚本批次', message: '回滚会撤销本批次已写入的审计数据，且不能自动恢复。确认继续？', confirmText: '确认回滚' })) return
  loading.value = true
  error.value = ''
  try {
    batch.value = (await auditRepository.rollbackPersistentWorkbook(batch.value.id)).data
    emit('committed', batch.value)
    window.setTimeout(() => window.location.reload(), 650)
  } catch (e) {
    error.value = message(e)
  } finally {
    loading.value = false
  }
}

function reset() {
  batch.value = null
  error.value = ''
  if (fileInput.value) fileInput.value.value = ''
}
</script>

<style scoped>
.business-import{padding:22px}.business-import>input{display:none}
.picker{min-height:300px;display:grid;place-items:center;align-content:center;text-align:center}
.picker .el-icon{font-size:48px;color:var(--linsy-vitality-strong)}
.picker h3{margin:12px 0 5px}
.picker p{max-width:560px;margin:0;color:var(--color-text-secondary);line-height:1.7}
.picker-actions{display:flex;gap:10px;margin:18px 0 8px}
.picker small{color:var(--color-text-tertiary)}
header{display:flex;justify-content:space-between}
header span{color:var(--linsy-vitality-strong);font-size: 12px}
header h3{margin:5px 0}
header p{margin:0;color:var(--color-text-secondary)}
header em{height:max-content;padding:6px 9px;border-radius:8px;font-style:normal;background:#fff0dc}
header em.ready,header em.committed{color:#087d69;background:#ddf8f1}
.counts,.sheets{display:grid;grid-template-columns:repeat(3,1fr);gap:9px;margin-top:16px}
.counts article,.sheets article,.errors,.success{padding:13px;border:1px solid var(--color-border);border-radius:11px;background:white}
.counts b,.counts span,.sheets span,.sheets b,.sheets small{display:block}
.counts b{font-size:23px}
.counts span,.sheets span,.sheets small{color:var(--color-text-tertiary);font-size: 12px}
.counts .bad b{color:#c64d58}
.sheets b{margin:5px 0}
.sheets p{color:#b63843;font-size: 12px}
.errors{max-height:190px;overflow:auto;margin-top:12px}
.errors article{display:grid;grid-template-columns:150px 1fr;gap:8px;padding:8px 0;border-bottom:1px solid var(--color-border);font-size: 12px}
.errors p{margin:0}
.success{margin-top:12px;color:#087d69;background:#effcf8}
footer{display:flex;justify-content:flex-end;gap:8px;margin-top:14px}
button{padding:9px 14px;border:1px solid var(--color-border);border-radius:9px;background:white}
.primary{border-color:var(--linsy-immersive);color:white;background:var(--linsy-immersive)}
.danger{color:#b63843}
.failure{padding:10px;border-radius:8px;color:#b63843;background:#ffecef}
@media(max-width:700px){.counts,.sheets,.picker-actions{grid-template-columns:1fr;flex-direction:column}}
</style>
