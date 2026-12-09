<template>
  <div class="ip-lookup-page">
    <el-card shadow="never" class="main-card">
      <template #header>
        <div class="card-header">
          <span class="title">IP 地址归属地查询</span>
          <span class="subtitle">优先阿里云 IP 查询，API 失败或未配置时自动使用离线库兜底；结果自动缓存</span>
        </div>
      </template>

      <el-alert
        type="info"
        :closable="false"
        show-icon
        class="hint-alert"
        title="支持 .xlsx / .csv 导入 IP 列，批量解析国家、省、市、运营商。优先调用阿里云 API，本系统不设调用额度限制；缓存命中不计入 API 调用次数。"
      />

      <div v-if="serviceInfo" class="quota-bar">
        <el-tag :type="serviceInfo.alicloud_configured ? 'success' : 'danger'" effect="plain">
          阿里云 API：{{ serviceInfo.alicloud_configured ? '已配置' : '未配置' }}
        </el-tag>
        <el-tag :type="serviceInfo.offline_available ? 'success' : 'warning'" effect="plain">
          离线兜底：{{ serviceInfo.offline_available ? '已就绪' : '未部署' }}
        </el-tag>
        <el-tag type="info" effect="plain">
          IP 缓存：{{ serviceInfo.cache_count ?? 0 }} 条
        </el-tag>
        <el-button
          type="warning"
          plain
          size="small"
          :loading="clearingCache"
          :disabled="!serviceInfo.cache_count || taskRunning"
          @click="handleClearCache"
        >
          清理缓存
        </el-button>
        <el-button
          type="primary"
          plain
          size="small"
          :loading="diagnosing"
          :disabled="taskRunning"
          @click="handleDiagnose"
        >
          API 诊断
        </el-button>
      </div>
      <el-alert
        v-if="diagnoseResult"
        :type="diagnoseResult.api_ok ? 'success' : 'error'"
        :closable="true"
        show-icon
        class="hint-alert diagnose-alert"
        @close="diagnoseResult = null"
      >
        <template #title>{{ diagnoseResult.api_message }}</template>
        <div class="diagnose-detail">
          <span>网关：{{ diagnoseResult.host }}</span>
          <span v-if="diagnoseResult.dns_ip">DNS：{{ diagnoseResult.dns_ip }}</span>
          <span>TCP：{{ diagnoseResult.tcp_ok ? '通' : '不通' }}</span>
          <span>API：{{ diagnoseResult.api_ok ? '成功' : '失败' }}</span>
          <span v-if="diagnoseResult.sample">
            样例：{{ diagnoseResult.sample.province }} {{ diagnoseResult.sample.city }} {{ diagnoseResult.sample.isp }}
          </span>
        </div>
      </el-alert>

      <el-form label-width="120px" class="section-form">
        <el-form-item label="表头所在行">
          <el-input-number v-model="headerRow" :min="0" :max="50" controls-position="right" />
          <span class="form-tip">从 0 开始，默认第 1 行为表头</span>
        </el-form-item>
      </el-form>

      <el-upload
        ref="uploadRef"
        drag
        :limit="1"
        :auto-upload="false"
        accept=".xlsx,.csv"
        :on-change="onFileChange"
        :on-remove="onFileRemove"
        :file-list="uploadList"
      >
        <el-icon class="upload-icon"><UploadFilled /></el-icon>
        <div class="el-upload__text">将 Excel / CSV 拖到此处，或点击选择</div>
        <template #tip>
          <div class="el-upload__tip">单文件不超过 20MB，最多 50,000 行</div>
        </template>
      </el-upload>

      <div v-if="inspectResult" class="inspect-block">
        <el-form label-width="120px" class="section-form tight-top">
          <el-form-item label="数据工作表" v-if="inspectResult.format === 'xlsx'">
            <el-select v-model="selectedSheet" style="width: 280px" @change="onSheetChange">
              <el-option
                v-for="s in inspectResult.sheets"
                :key="s.name"
                :label="`${s.name}（${s.rowCount} 行）`"
                :value="s.name"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="IP 列">
            <el-select v-model="ipColumn" style="width: 280px" placeholder="选择 IP 列">
              <el-option v-for="c in currentColumns" :key="c" :label="c" :value="c" />
            </el-select>
          </el-form-item>
        </el-form>
      </div>

      <div class="actions-row">
        <el-button type="primary" :loading="inspecting" :disabled="!rawFile" @click="runInspect">
          解析文件
        </el-button>
        <el-button type="warning" :loading="previewing" :disabled="!canPreview" @click="runPreview">
          预检
        </el-button>
        <el-button type="success" :loading="querying || polling" :disabled="!canQuery" @click="runQuery">
          开始查询
        </el-button>
        <el-button v-if="taskId && taskCompleted" type="primary" plain @click="downloadReport">
          下载结果 Excel
        </el-button>
      </div>

      <div v-if="previewResult" class="preview-block">
        <div class="block-title">预检结果</div>
        <el-descriptions :column="3" border size="small">
          <el-descriptions-item label="总行数">{{ previewResult.total_rows }}</el-descriptions-item>
          <el-descriptions-item label="唯一公网 IP">{{ previewResult.unique_ips }}</el-descriptions-item>
          <el-descriptions-item label="无效 IP">{{ previewResult.invalid_count }}</el-descriptions-item>
          <el-descriptions-item label="内网 IP">{{ previewResult.private_count }}</el-descriptions-item>
          <el-descriptions-item label="缓存命中">{{ previewResult.cache_hit_count }}</el-descriptions-item>
          <el-descriptions-item label="预计 API 调用">{{ previewResult.need_api_calls }} 次</el-descriptions-item>
          <el-descriptions-item label="阿里云 API">
            {{ previewResult.alicloud_configured ? '已配置' : '未配置（仅离线兜底）' }}
          </el-descriptions-item>
          <el-descriptions-item label="可否执行">
            {{ previewResult.can_process ? '是' : '否（需配置阿里云或离线库）' }}
          </el-descriptions-item>
        </el-descriptions>
        <el-alert
          v-if="!previewResult.can_process"
          type="warning"
          :closable="false"
          show-icon
          class="warn-alert"
          title="未配置阿里云 API 且离线库未部署，无法查询公网 IP 归属地。"
        />
      </div>

      <div v-if="taskRunning || taskCompleted" class="progress-section">
        <div class="block-title">任务进度</div>

        <el-steps :active="activeStep" finish-status="success" align-center class="task-steps">
          <el-step title="解析文件" description="读取表格" />
          <el-step title="查询 IP" description="缓存 / 阿里云 / 离线兜底" />
          <el-step title="映射行" description="写入各行结果" />
          <el-step title="生成 Excel" description="导出报告" />
        </el-steps>

        <div class="progress-meta">
          <el-tag :type="phaseTagType" effect="plain">{{ progressInfo.phase_label || '处理中' }}</el-tag>
          <span class="progress-message">{{ progressInfo.message || '正在处理…' }}</span>
        </div>

        <el-progress
          :percentage="progressPercent"
          :status="progressStatus"
          :stroke-width="18"
          striped
          :striped-flow="taskRunning"
        />

        <div v-if="progressInfo.total_rows" class="progress-counts">
          <span v-if="progressInfo.total_unique_ips">
            唯一 IP：{{ progressInfo.processed_unique_ips || 0 }} / {{ progressInfo.total_unique_ips }}
          </span>
          <span v-if="progressInfo.total_rows">
            数据行：{{ progressInfo.processed_rows || 0 }} / {{ progressInfo.total_rows }}
          </span>
          <span>API 调用：{{ progressInfo.api_calls_done || 0 }} 次</span>
        </div>

        <div v-if="liveStatsTags.length" class="stats-block live-stats">
          <el-tag
            v-for="item in liveStatsTags"
            :key="item.label"
            class="stat-tag"
            :type="item.type"
            effect="plain"
          >
            {{ item.label }}：{{ item.value }}
          </el-tag>
        </div>

        <div v-if="recentItems.length && taskRunning" class="recent-block">
          <div class="block-title sub">最近查询（实时）</div>
          <el-table :data="recentItems" border size="small" max-height="220" stripe>
            <el-table-column prop="ip" label="IP" width="140" />
            <el-table-column prop="province" label="省" width="120" show-overflow-tooltip />
            <el-table-column prop="city" label="市" width="120" show-overflow-tooltip />
            <el-table-column prop="source_label" label="来源" width="90" />
            <el-table-column prop="status_label" label="状态" min-width="100" />
          </el-table>
        </div>
      </div>

      <div v-if="stats && taskCompleted" class="stats-block">
        <el-tag v-for="item in statsTags" :key="item.label" class="stat-tag" :type="item.type">
          {{ item.label }}：{{ item.value }}
        </el-tag>
      </div>

      <div v-if="resultRows.length" class="result-block">
        <div class="block-title">结果预览（前 100 条）</div>
        <el-table :data="resultRows" border size="small" max-height="420" stripe>
          <el-table-column prop="row_index" label="行号" width="70" />
          <el-table-column prop="ip_normalized" label="IP" width="140" />
          <el-table-column prop="country" label="国家" width="100" />
          <el-table-column prop="province" label="省" width="120" show-overflow-tooltip />
          <el-table-column prop="city" label="市" width="120" show-overflow-tooltip />
          <el-table-column prop="isp" label="运营商" width="100" show-overflow-tooltip />
          <el-table-column prop="source_label" label="来源" width="90" />
          <el-table-column prop="status_label" label="状态" width="110" />
        </el-table>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { UploadFilled } from '@element-plus/icons-vue'
import {
  getIpLookupQuota,
  clearIpLookupCache,
  diagnoseIpLookupApi,
  inspectIpFile,
  previewIpLookup,
  runIpLookup,
  getIpLookupTaskStatus,
  downloadIpLookupReport
} from '@/api/ip-lookup'

const headerRow = ref(0)
const rawFile = ref(null)
const uploadList = ref([])
const inspectResult = ref(null)
const selectedSheet = ref('')
const ipColumn = ref('')
const previewResult = ref(null)
const inspecting = ref(false)
const previewing = ref(false)
const querying = ref(false)
const polling = ref(false)
const taskRunning = ref(false)
const taskId = ref('')
const taskCompleted = ref(false)
const progressInfo = ref({})
const recentItems = ref([])
const stats = ref(null)
const resultRows = ref([])
const serviceInfo = ref(null)
const clearingCache = ref(false)
const diagnosing = ref(false)
const diagnoseResult = ref(null)
let pollTimer = null

const currentSheet = computed(() => {
  if (!inspectResult.value?.sheets?.length) return null
  return inspectResult.value.sheets.find((s) => s.name === selectedSheet.value)
    || inspectResult.value.sheets[0]
})

const currentColumns = computed(() => currentSheet.value?.columns || [])

const canPreview = computed(() => !!rawFile.value && !!ipColumn.value)
const canQuery = computed(() => canPreview.value && !taskRunning.value)

const PHASE_STEP_MAP = {
  queued: 0,
  starting: 0,
  loading: 0,
  lookup_ips: 1,
  map_rows: 2,
  generate_excel: 3,
  done: 4,
  failed: -1
}

const activeStep = computed(() => {
  const phase = progressInfo.value.phase
  if (taskCompleted.value) return 4
  return PHASE_STEP_MAP[phase] ?? 0
})

const phaseTagType = computed(() => {
  if (taskCompleted.value) return 'success'
  if (progressInfo.value.phase === 'failed') return 'danger'
  return 'primary'
})

const progressPercent = computed(() => {
  if (taskCompleted.value) return 100
  return progressInfo.value.percent || 0
})

const progressStatus = computed(() => {
  if (progressInfo.value.phase === 'failed') return 'exception'
  if (taskCompleted.value) return 'success'
  return undefined
})

const liveStatsTags = computed(() => {
  const s = progressInfo.value.live_stats
  if (!s) return []
  return [
    { label: '离线兜底', value: s.offline || 0, type: 'success' },
    { label: '阿里云', value: s.alicloud || 0, type: 'primary' },
    { label: '缓存', value: s.cached || 0, type: 'info' },
    { label: '内网', value: s.private || 0, type: 'warning' },
    { label: '无效', value: s.invalid || 0, type: 'info' },
    { label: '无信息', value: s.not_found || 0, type: 'warning' },
    { label: '失败', value: s.failed || 0, type: 'danger' }
  ].filter((item) => item.value > 0)
})

const statsTags = computed(() => {
  if (!stats.value) return []
  const s = stats.value
  return [
    { label: '离线兜底', value: s.offline || 0, type: 'success' },
    { label: '阿里云', value: s.alicloud || 0, type: 'primary' },
    { label: '缓存', value: s.cached || 0, type: 'info' },
    { label: '内网', value: s.private || 0, type: 'warning' },
    { label: '无效', value: s.invalid || 0, type: 'info' },
    { label: '无信息', value: s.not_found || 0, type: 'warning' },
    { label: 'API 调用', value: s.api_calls_used || 0, type: 'danger' }
  ]
})

function resetTaskState() {
  taskId.value = ''
  taskCompleted.value = false
  taskRunning.value = false
  progressInfo.value = {}
  recentItems.value = []
  stats.value = null
  resultRows.value = []
}

function applyProgressFromTask(data) {
  if (data.progress) {
    progressInfo.value = { ...data.progress }
    if (data.progress.recent_items?.length) {
      recentItems.value = data.progress.recent_items
    }
    if (data.progress.live_stats) {
      // live_stats shown via progressInfo
    }
  }
}

function applyTaskResult(data) {
  stats.value = data.stats || null
  resultRows.value = data.preview_rows || []
  taskId.value = data.task_id
  taskCompleted.value = ['completed', 'partial'].includes(data.status)
  taskRunning.value = false
  if (data.progress) {
    progressInfo.value = { ...data.progress, percent: 100, phase_label: '已完成' }
  } else {
    progressInfo.value = {
      phase: 'done',
      phase_label: '已完成',
      percent: 100,
      message: '查询完成，可下载 Excel'
    }
  }
  if (taskId.value) {
    localStorage.setItem('ip_lookup_task_id', taskId.value)
  }
}

async function pollTask(id) {
  polling.value = true
  taskRunning.value = true
  progressInfo.value = {
    phase: 'queued',
    phase_label: '排队中',
    percent: 0,
    message: '任务已提交，等待执行…'
  }

  const poll = async () => {
    try {
      const data = await getIpLookupTaskStatus(id)
      taskId.value = data.task_id || id
      applyProgressFromTask(data)

      if (['completed', 'partial', 'failed'].includes(data.status)) {
        stopPolling()
        if (data.status === 'failed') {
          taskRunning.value = false
          progressInfo.value = {
            ...(data.progress || {}),
            phase: 'failed',
            phase_label: '失败',
            message: data.error || '任务失败'
          }
          ElMessage.error(data.error || '任务失败')
        } else {
          applyTaskResult(data)
          ElMessage.success('查询完成，可下载 Excel')
          await loadQuota()
        }
      }
    } catch (e) {
      stopPolling()
      ElMessage.error(e.message || '轮询失败')
    }
  }

  await poll()
  pollTimer = setInterval(poll, 800)
}

function stopPolling() {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
  polling.value = false
  querying.value = false
}

async function runQuery() {
  if (!inspectResult.value) {
    ElMessage.warning('请先解析文件')
    return
  }
  stopPolling()
  resetTaskState()
  querying.value = true
  taskRunning.value = true
  progressInfo.value = {
    phase: 'queued',
    phase_label: '提交任务',
    percent: 0,
    message: '正在提交查询任务…'
  }

  try {
    const data = await runIpLookup(buildFormData())
    taskId.value = data.task_id
    localStorage.setItem('ip_lookup_task_id', data.task_id)
    await pollTask(data.task_id)
  } catch (e) {
    taskRunning.value = false
    querying.value = false
    ElMessage.error(e.message || '查询失败')
  }
}

function buildFormData() {
  if (!rawFile.value) {
    throw new Error('请先上传文件')
  }
  if (!ipColumn.value) {
    throw new Error('请先解析文件并选择 IP 列')
  }
  const fd = new FormData()
  fd.append('file', rawFile.value, rawFile.value.name || 'upload.xlsx')
  fd.append('headerRow', String(headerRow.value))
  fd.append('ipColumn', ipColumn.value)
  if (selectedSheet.value && inspectResult.value?.format === 'xlsx') {
    fd.append('sheetName', selectedSheet.value)
  }
  fd.append('keepOriginalColumns', 'true')
  return fd
}


async function loadQuota() {
  try {
    serviceInfo.value = await getIpLookupQuota()
  } catch (e) {
    console.warn(e)
  }
}

async function handleDiagnose() {
  diagnosing.value = true
  diagnoseResult.value = null
  try {
    const data = await diagnoseIpLookupApi('115.63.4.104')
    diagnoseResult.value = data
    if (data.api_ok) {
      ElMessage.success('阿里云 IP API 连通正常')
    } else {
      ElMessage.error(data.api_message || '阿里云 IP API 诊断失败')
    }
  } catch (e) {
    ElMessage.error(e.message || '诊断请求失败')
  } finally {
    diagnosing.value = false
  }
}

async function handleClearCache() {
  const count = serviceInfo.value?.cache_count ?? 0
  if (!count) {
    ElMessage.info('当前没有可清理的 IP 缓存')
    return
  }
  try {
    await ElMessageBox.confirm(
      `将清除 Redis 中 ${count} 条 IP 归属地查询缓存，下次查询会重新调用阿里云 API 或离线库。是否继续？`,
      '清理缓存',
      { type: 'warning', confirmButtonText: '清理', cancelButtonText: '取消' }
    )
  } catch {
    return
  }
  clearingCache.value = true
  try {
    const data = await clearIpLookupCache()
    ElMessage.success(`已清理 ${data.deleted_count ?? 0} 条缓存`)
    previewResult.value = null
    await loadQuota()
  } catch (e) {
    ElMessage.error(e.message || '清理缓存失败')
  } finally {
    clearingCache.value = false
  }
}

function onFileChange(file) {
  rawFile.value = file.raw
  uploadList.value = [file]
  inspectResult.value = null
  previewResult.value = null
  resetTaskState()
  ipColumn.value = ''
  selectedSheet.value = ''
  // 上传后自动解析
  runInspect()
}

function onFileRemove() {
  rawFile.value = null
  uploadList.value = []
  inspectResult.value = null
  previewResult.value = null
}

function onSheetChange() {
  const sheet = currentSheet.value
  if (sheet?.suggestedIpColumn) {
    ipColumn.value = sheet.suggestedIpColumn
  } else if (sheet?.columns?.length) {
    ipColumn.value = sheet.columns[0]
  }
  previewResult.value = null
}

async function runInspect() {
  if (!rawFile.value) return
  inspecting.value = true
  try {
    const fd = new FormData()
    fd.append('file', rawFile.value)
    fd.append('headerRow', String(headerRow.value))
    const data = await inspectIpFile(fd)
    inspectResult.value = data
    const first = data.sheets?.[0]
    selectedSheet.value = first?.name || ''
    ipColumn.value = first?.suggestedIpColumn || first?.columns?.[0] || ''
    ElMessage.success('文件解析成功')
  } catch (e) {
    ElMessage.error(e.message || '解析失败')
  } finally {
    inspecting.value = false
  }
}

async function runPreview() {
  if (!inspectResult.value) {
    ElMessage.warning('请先解析文件')
    return
  }
  previewing.value = true
  try {
    previewResult.value = await previewIpLookup(buildFormData())
    await loadQuota()
    ElMessage.success('预检完成')
  } catch (e) {
    ElMessage.error(e.message || '预检失败')
  } finally {
    previewing.value = false
  }
}

async function downloadReport() {
  if (!taskId.value) return
  try {
    await downloadIpLookupReport(taskId.value)
    ElMessage.success('下载已开始')
  } catch (e) {
    ElMessage.error(e.message || '下载失败')
  }
}

onMounted(() => {
  loadQuota()
  const saved = localStorage.getItem('ip_lookup_task_id')
  if (saved) {
    getIpLookupTaskStatus(saved).then((data) => {
      if (['completed', 'partial'].includes(data.status)) {
        applyTaskResult(data)
      } else if (data.status === 'processing') {
        pollTask(saved)
      }
    }).catch(() => {
      localStorage.removeItem('ip_lookup_task_id')
    })
  }
})

watch(headerRow, () => {
  previewResult.value = null
  if (rawFile.value) {
    runInspect()
  }
})

onUnmounted(() => {
  stopPolling()
})
</script>

<style scoped>
.ip-lookup-page {
  padding: 16px;
}
.main-card {
  max-width: 1100px;
  margin: 0 auto;
}
.card-header {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.title {
  font-size: 18px;
  font-weight: 600;
}
.subtitle {
  font-size: 13px;
  color: #6b7280;
}
.hint-alert {
  margin-bottom: 16px;
}
.quota-bar {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 16px;
}
.diagnose-alert {
  margin-bottom: 16px;
}
.diagnose-detail {
  display: flex;
  gap: 16px;
  flex-wrap: wrap;
  margin-top: 4px;
  font-size: 13px;
}
.section-form {
  margin-bottom: 8px;
}
.form-tip {
  margin-left: 12px;
  font-size: 12px;
  color: #9ca3af;
}
.upload-icon {
  font-size: 48px;
  color: #9ca3af;
}
.actions-row {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin: 16px 0;
}
.inspect-block,
.preview-block,
.result-block {
  margin-top: 16px;
}
.block-title {
  font-weight: 600;
  margin-bottom: 8px;
}
.warn-alert {
  margin-top: 12px;
}
.stats-block {
  margin: 12px 0;
}
.stat-tag {
  margin: 0 8px 8px 0;
}
.progress-section {
  margin: 20px 0;
  padding: 16px;
  background: #f9fafb;
  border-radius: 8px;
  border: 1px solid #e5e7eb;
}
.task-steps {
  margin-bottom: 20px;
}
.progress-meta {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}
.progress-message {
  font-size: 14px;
  color: #374151;
}
.progress-counts {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  margin-top: 12px;
  font-size: 13px;
  color: #6b7280;
}
.live-stats {
  margin-top: 12px;
}
.recent-block .sub {
  font-size: 13px;
  margin-top: 12px;
}
</style>
