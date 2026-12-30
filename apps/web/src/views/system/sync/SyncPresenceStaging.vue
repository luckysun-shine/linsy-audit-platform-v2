<template>
  <div class="ui-stack">
    <div v-if="error" class="sync-alert is-danger">
      <span>{{ error }}</span><button class="sync-link" type="button" @click="load">重试</button>
    </div>

    <section class="sync-metrics">
      <article v-for="item in sources" :key="item.key" class="ui-card sync-metric staging-card" :class="{ active: source === item.key }" @click="select(item.key)">
        <small>{{ item.table }}</small>
        <strong>{{ item.rowCount.toLocaleString('zh-CN') }}</strong>
        <span class="sync-note">{{ item.label }} · {{ rangeText(item) }}</span>
        <span class="sync-note">{{ item.batchCount > 1 ? `仍有 ${item.batchCount} 个历史批号，可先清理重复` : (item.lastLoad ? `最近装载 ${item.lastLoad}` : '尚未装载') }}</span>
      </article>
    </section>

    <section class="sync-layout">
      <article class="ui-card sync-card">
        <header class="sync-head">
          <div>
            <h2>仓更新</h2>
            <p class="sync-note">请先把需要维护的底表都更新完，再在这里执行仓更新。整体更新会按当前底表重建贴源、刷新主数据、同步考勤，并按日重算轨迹。</p>
          </div>
        </header>
        <div class="sync-form">
          <div class="staging-cover">
            <span>轨迹结果 {{ warehouse?.dwsDays || 0 }} 天 · {{ (warehouse?.dwsRows || 0).toLocaleString('zh-CN') }} 人日</span>
            <span>{{ warehouseRange }}</span>
            <span>考勤 {{ attendanceRange }}</span>
          </div>
          <div class="sync-fields">
            <label class="sync-field">
              <span>开始日期</span>
              <input v-model="dateFrom" class="sync-input" type="date" :disabled="busy">
            </label>
            <label class="sync-field">
              <span>结束日期</span>
              <input v-model="dateTo" class="sync-input" type="date" :disabled="busy">
            </label>
          </div>
          <p class="sync-alert is-warn">上传或清理底表不会自动触发后续计算。全部底表更新完成后，再执行整体更新。日期跨度较大时会持续较长时间，可在右侧查看当前步骤和完成进度。</p>
          <div class="sync-actions">
            <button class="sync-btn primary" type="button" :disabled="busy" @click="runWarehouse('full')">整体更新</button>
            <button class="sync-btn" type="button" :disabled="busy" @click="runWarehouse('promote')">提升贴源</button>
            <button class="sync-btn" type="button" :disabled="busy" @click="runWarehouse('refresh_dims')">刷新主数据</button>
            <button class="sync-btn" type="button" :disabled="busy" @click="runWarehouse('sync_attendance')">同步考勤</button>
            <button class="sync-btn" type="button" :disabled="busy" @click="runWarehouse('build_days')">重算轨迹</button>
          </div>
        </div>
      </article>

      <article class="ui-card sync-card">
        <header class="sync-head">
          <h2>当前任务</h2>
          <span v-if="activeJob" class="ui-status" :class="jobTone(activeJob.status)">{{ statusText(activeJob.status) }}</span>
        </header>
        <div v-if="activeJob" class="staging-job">
          <p><strong>{{ activeJob.step || '处理中' }}</strong></p>
          <div v-if="showProgress" class="staging-progress" :aria-valuenow="progressValue" aria-valuemin="0" aria-valuemax="100" role="progressbar">
            <i :style="{ width: `${progressValue}%` }"></i>
          </div>
          <p class="sync-note">{{ jobSummary(activeJob) }}</p>
          <p v-if="activeJob.total" class="sync-note">{{ activeJob.current || 0 }} / {{ activeJob.total }} 天<span v-if="activeJob.currentDate"> · {{ activeJob.currentDate }}</span></p>
          <p v-if="activeJob.error" class="is-danger">{{ activeJob.error }}</p>
        </div>
        <p v-else class="sync-empty"><strong>还没有进行中的任务</strong>上传底表或执行仓更新后，这里会显示当前步骤和进度。</p>
      </article>
    </section>

    <section class="sync-layout">
      <article class="ui-card sync-card">
        <header class="sync-head">
          <div>
            <h2>上传底表</h2>
            <p class="sync-note">每次导入只更新这张底表快照，不会立刻提升贴源或重算轨迹。全部底表都更新完后，再到上方执行仓更新。</p>
          </div>
        </header>
        <form class="sync-form" @submit.prevent="submit">
          <div class="sync-fields">
            <label class="sync-field">
              <span>底表</span>
              <select v-model="source" class="sync-input" :disabled="busy">
                <option v-for="item in sources" :key="item.key" :value="item.key">{{ item.label }} · {{ item.table }}</option>
              </select>
            </label>
            <label class="sync-field">
              <span>更新方式</span>
              <div class="sync-seg fill">
                <button type="button" :class="{ active: mode === 'incremental' }" :disabled="busy" @click="mode = 'incremental'">增量更新</button>
                <button type="button" :class="{ active: mode === 'full' }" :disabled="busy" @click="mode = 'full'">全量更新</button>
              </div>
            </label>
            <label class="sync-field span-2">
              <span>文件</span>
              <input ref="fileInput" class="sync-input staging-file" type="file" :accept="accept" :disabled="busy" @change="onFile">
              <small class="sync-note">{{ current?.hint || '请选择底表后再上传' }}。员工设备记录 CSV 可能超过 80MB，请直接上传原文件。</small>
            </label>
          </div>
          <p class="sync-alert" :class="mode === 'full' ? 'is-warn' : ''">
            {{ mode === 'full'
              ? '全量更新会清空这张底表，再写入本次文件。贴源和轨迹会等你执行仓更新后再对齐。'
              : '增量更新按业务键覆盖相同记录，并追加新记录。适合按月或按日补数。' }}
          </p>
          <div class="sync-actions">
            <button class="sync-btn primary" type="submit" :disabled="busy || !file">{{ busy ? '正在处理…' : '开始导入' }}</button>
            <button class="sync-btn" type="button" :disabled="busy" @click="compact">清理历史重复</button>
            <button class="sync-btn" type="button" :disabled="loading" @click="load">刷新状态</button>
          </div>
        </form>
      </article>
    </section>

    <article class="ui-card sync-card">
      <header class="sync-head"><h2>最近任务</h2></header>
      <div v-if="jobs.length" class="sync-table-wrap">
        <table class="sync-table">
          <thead><tr><th>开始时间</th><th>类型</th><th>文件 / 动作</th><th>结果</th><th>状态</th></tr></thead>
          <tbody>
            <tr v-for="item in jobs" :key="item.id">
              <td>{{ item.startedAt || '—' }}</td>
              <td>{{ jobTypeText(item) }}</td>
              <td>{{ item.filename || item.step || item.id }}</td>
              <td>{{ jobSummary(item) }}</td>
              <td><span class="ui-status" :class="jobTone(item.status)">{{ statusText(item.status) }}</span></td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-else class="sync-empty"><strong>暂无任务记录</strong>完成一次上传或仓更新后，这里会保留最近任务。</p>
    </article>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { authApi } from '@/api/auth'
import { presenceApi, type PresenceStagingJob, type PresenceStagingSource, type PresenceWarehouseStatus } from '@/api/presence'
import { setToken } from '@/utils/auth'

const ACTION_LABEL: Record<string, string> = {
  full: '整体更新',
  promote: '提升贴源',
  refresh_dims: '刷新主数据',
  sync_attendance: '同步考勤',
  build_days: '重算轨迹',
}

const sources = ref<PresenceStagingSource[]>([])
const jobs = ref<PresenceStagingJob[]>([])
const warehouse = ref<PresenceWarehouseStatus | null>(null)
const source = ref('door')
const mode = ref<'full' | 'incremental'>('incremental')
const file = ref<File | null>(null)
const fileInput = ref<HTMLInputElement | null>(null)
const dateFrom = ref('')
const dateTo = ref('')
const loading = ref(false)
const submitting = ref(false)
const error = ref('')
const activeJob = ref<PresenceStagingJob | null>(null)
let timer: number | undefined
let pollTicks = 0

const current = computed(() => sources.value.find(item => item.key === source.value) || sources.value[0])
const accept = computed(() => (current.value?.accept || ['.xlsx', '.csv']).join(','))
const busy = computed(() => submitting.value || !!activeJob.value && activeJob.value.status === 'running')
const warehouseRange = computed(() => warehouse.value?.dwsFrom && warehouse.value?.dwsTo ? `${warehouse.value.dwsFrom} 至 ${warehouse.value.dwsTo}` : '尚未生成轨迹')
const attendanceRange = computed(() => warehouse.value?.attendanceFrom && warehouse.value?.attendanceTo ? `${warehouse.value.attendanceFrom} 至 ${warehouse.value.attendanceTo}` : '尚未同步')
const progressValue = computed(() => Math.max(0, Math.min(100, Number(activeJob.value?.percent || 0))))
const showProgress = computed(() => activeJob.value?.status === 'running' || (activeJob.value?.percent != null && activeJob.value.status === 'success'))

function rangeText(item: PresenceStagingSource) {
  if (item.dateFrom && item.dateTo) return `${item.dateFrom} 至 ${item.dateTo}`
  return item.rowCount ? '已有数据' : '暂无数据'
}

function statusText(status?: string) {
  if (status === 'running') return '执行中'
  if (status === 'success') return '成功'
  if (status === 'failed') return '失败'
  return status || '—'
}

function jobTone(status?: string) {
  if (status === 'success') return 'ui-status--success'
  if (status === 'running') return 'ui-status--warning'
  if (status === 'failed') return 'ui-status--danger'
  return ''
}

function jobTypeText(item: PresenceStagingJob) {
  if (item.type === 'warehouse_run' || ACTION_LABEL[item.action || item.mode || '']) return ACTION_LABEL[item.action || item.mode || ''] || '仓更新'
  if (item.mode === 'full') return '全量导入'
  if (item.mode === 'incremental') return '增量导入'
  return '清理重复'
}

function jobSummary(item: PresenceStagingJob) {
  if (item.error) return item.error
  if (item.tables) {
    const removed = Object.values(item.tables).reduce((sum, row) => sum + (row.removed || 0), 0)
    return `清理重复 ${removed.toLocaleString('zh-CN')} 行`
  }
  const parts = []
  if (item.dateFrom && item.dateTo) parts.push(`${item.dateFrom} 至 ${item.dateTo}`)
  if (item.inserted != null) parts.push(`写入 ${item.inserted.toLocaleString('zh-CN')} 行`)
  if (item.after != null) parts.push(`当前 ${item.after.toLocaleString('zh-CN')} 行`)
  if (item.rebuiltDays) parts.push(`重算 ${item.rebuiltDays} 天`)
  if (item.percent != null && item.status === 'running') parts.push(`${item.percent}%`)
  return parts.join(' · ') || item.step || '—'
}

function normalizeJob(item: PresenceStagingJob | null) {
  if (!item) return null
  if (item.total == null && item.rebuildTotal) return { ...item, total: item.rebuildTotal }
  return item
}

async function refreshTokenQuiet() {
  try {
    const { data } = await authApi.refresh()
    setToken(data.accessToken)
  } catch {
    // Keep polling; the next overview load can surface login expiry.
  }
}

async function refreshOverviewQuiet() {
  try {
    const response = await presenceApi.staging()
    sources.value = response.data.sources
    jobs.value = response.data.jobs
    warehouse.value = response.data.warehouse || warehouse.value
  } catch {
    // Job polling remains the source of truth while overview refresh is slow.
  }
}

function select(key: string) {
  source.value = key
  file.value = null
  if (fileInput.value) fileInput.value.value = ''
}

function onFile(event: Event) {
  const input = event.target as HTMLInputElement
  file.value = input.files?.[0] || null
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const response = await presenceApi.staging()
    sources.value = response.data.sources
    jobs.value = response.data.jobs.map(item => normalizeJob(item) as PresenceStagingJob)
    warehouse.value = response.data.warehouse || null
    if (!dateFrom.value && warehouse.value?.suggestedFrom) dateFrom.value = warehouse.value.suggestedFrom
    if (!dateTo.value && warehouse.value?.suggestedTo) dateTo.value = warehouse.value.suggestedTo
    if (!sources.value.some(item => item.key === source.value) && sources.value[0]) source.value = sources.value[0].key
    const running = response.data.jobs.find(item => item.status === 'running')
    activeJob.value = normalizeJob(running || (activeJob.value && activeJob.value.status === 'running' ? activeJob.value : response.data.jobs[0] || null))
    if (running) startPoll(running.id)
  } catch (err) {
    error.value = err instanceof Error ? err.message : '轨迹底表状态暂时无法读取'
  } finally {
    loading.value = false
  }
}

function startPoll(jobId: string) {
  stopPoll()
  pollTicks = 0
  timer = window.setInterval(async () => {
    pollTicks += 1
    try {
      if (pollTicks % 60 === 0) await refreshTokenQuiet()
      const response = await presenceApi.stagingJob(jobId)
      activeJob.value = normalizeJob(response.data)
      if (pollTicks % 5 === 0) await refreshOverviewQuiet()
      if (response.data.status !== 'running') {
        stopPoll()
        submitting.value = false
        await load()
        if (response.data.status === 'success') ElMessage.success(response.data.step || '任务完成')
        else if (response.data.status === 'failed') ElMessage.error(response.data.error || response.data.step || '任务失败')
      }
    } catch {
      await refreshTokenQuiet()
      await load()
      if (activeJob.value?.status === 'running' && activeJob.value.id) startPoll(activeJob.value.id)
      else {
        stopPoll()
        submitting.value = false
      }
    }
  }, 2000)
}

function stopPoll() {
  if (timer) window.clearInterval(timer)
  timer = undefined
}

async function submit() {
  if (!file.value || !current.value) return
  if (mode.value === 'full') {
    try {
      await ElMessageBox.confirm(`全量更新会清空 ${current.value.table}，再写入「${file.value.name}」。贴源和轨迹请在全部底表更新完成后，再到仓更新中执行。确定继续吗？`, '全量更新确认', {
        confirmButtonText: '开始全量更新',
        cancelButtonText: '取消',
        type: 'warning',
      })
    } catch {
      return
    }
  }
  submitting.value = true
  try {
    const response = await presenceApi.importStaging({ source: source.value, mode: mode.value, file: file.value })
    activeJob.value = { id: response.data.id, status: 'running', step: '已接收文件，开始导入', filename: file.value.name, mode: mode.value }
    startPoll(response.data.id)
    ElMessage.success('导入任务已开始')
  } catch {
    submitting.value = false
  }
}

async function compact() {
  try {
    await ElMessageBox.confirm('将按业务键去掉四张底表中的历史重复行，并统一为当前快照。这次只清理底表，贴源和轨迹请随后在仓更新中执行。确定清理吗？', '清理历史重复', {
      confirmButtonText: '开始清理',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }
  submitting.value = true
  try {
    const response = await presenceApi.compactStaging()
    activeJob.value = { id: response.data.id, status: 'running', step: '开始清理重复底表' }
    startPoll(response.data.id)
  } catch {
    submitting.value = false
  }
}

async function runWarehouse(action: string) {
  const needsDates = ['full', 'sync_attendance', 'build_days'].includes(action)
  if (needsDates && (!dateFrom.value || !dateTo.value)) {
    ElMessage.warning('请先选择开始日期和结束日期')
    return
  }
  const label = ACTION_LABEL[action] || '仓更新'
  const days = needsDates ? Math.round((Date.parse(dateTo.value) - Date.parse(dateFrom.value)) / 86400000) + 1 : 0
  const detail = action === 'full'
    ? `将按当前底表重建贴源，再刷新主数据、同步 ${dateFrom.value} 至 ${dateTo.value} 的考勤，并重算 ${days} 天轨迹。请确认底表已经全部更新完成。`
    : action === 'promote'
      ? '将按当前底表重建贴源表。请确认需要维护的底表已经全部更新完成。'
      : action === 'build_days'
        ? `将按当前贴源数据重算 ${dateFrom.value} 至 ${dateTo.value}，共 ${days} 天。如果刚更新过底表，请先提升贴源或执行整体更新。`
        : needsDates
          ? `将执行「${label}」，日期范围 ${dateFrom.value} 至 ${dateTo.value}，共 ${days} 天。`
          : `将执行「${label}」。`
  try {
    await ElMessageBox.confirm(`${detail}任务开始后可在右侧查看进度。确定继续吗？`, label, {
      confirmButtonText: `开始${label}`,
      cancelButtonText: '取消',
      type: action === 'full' || days > 31 ? 'warning' : 'info',
    })
  } catch {
    return
  }
  submitting.value = true
  try {
    const response = await presenceApi.runWarehouse({ action, dateFrom: dateFrom.value, dateTo: dateTo.value })
    activeJob.value = { id: response.data.id, status: 'running', type: 'warehouse_run', action, step: `开始${label}`, percent: 0, dateFrom: dateFrom.value, dateTo: dateTo.value }
    startPoll(response.data.id)
    ElMessage.success(`${label}已开始`)
  } catch {
    submitting.value = false
  }
}

onMounted(load)
onUnmounted(stopPoll)
</script>

<style scoped>
.staging-card { cursor: pointer; }
.staging-card.active { outline: 2px solid var(--linsy-immersive); }
.staging-file { padding: 6px 11px; }
.staging-job { display: grid; gap: 8px; }
.staging-job p { margin: 0; }
.staging-cover { display: flex; flex-wrap: wrap; gap: 8px 16px; color: var(--color-text-secondary); font-size: 12px; }
.staging-progress { height: 8px; overflow: hidden; border-radius: 999px; background: var(--color-surface-soft); }
.staging-progress i { display: block; height: 100%; background: var(--linsy-immersive); }
</style>
