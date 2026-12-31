<template>
  <article v-if="!runId" class="ui-card sync-card">
    <header class="sync-head">
      <div><h2>运行记录</h2><p class="sync-note">保留最近 200 条。取消运行不会回滚已经写入的数据。</p></div>
      <button class="sync-btn" type="button" :disabled="loading" @click="load()">刷新</button>
    </header>
    <div class="sync-toolbar sync-filter">
      <input v-model="query" class="sync-input sync-search" type="search" placeholder="搜索名称" aria-label="搜索运行记录" @input="debounced" />
      <el-select v-model="status" class="sync-select-sm" aria-label="状态" @change="load()">
        <el-option value="all" label="全部状态" />
        <el-option v-for="item in statuses" :key="item" :value="item" :label="item" />
      </el-select>
      <el-select v-model="trigger" class="sync-select-sm" aria-label="触发方式" @change="load()">
        <el-option value="all" label="全部触发" />
        <el-option v-for="item in triggers" :key="item" :value="item" :label="item" />
      </el-select>
      <button v-if="query || status !== 'all' || trigger !== 'all'" class="sync-link" type="button" @click="reset">清除筛选</button>
      <span class="sync-note sync-count">{{ runs.length }} 条</span>
    </div>
    <div v-if="error" class="sync-alert is-danger"><span>{{ error }}</span><button class="sync-link" type="button" @click="load()">重试</button></div>
    <div v-if="runs.length" class="sync-table-wrap">
      <table class="sync-table">
        <thead><tr><th>时间</th><th>名称</th><th>类型</th><th>触发</th><th>业务日期</th><th>耗时</th><th>状态</th><th>停在</th></tr></thead>
        <tbody>
          <tr v-for="item in runs" :key="item.id" class="is-clickable" tabindex="0" @click="$emit('openRun', item.id)" @keydown.enter="$emit('openRun', item.id)">
            <td>{{ syncTime(item.started_at || item.created_at) }}</td>
            <td><strong>{{ item.name_snapshot }}</strong></td>
            <td>{{ item.source_type === 'pipeline' ? '流水线' : '抽取程序' }}</td>
            <td>{{ item.trigger_mode }}</td>
            <td>{{ item.biz_date || '—' }}</td>
            <td>{{ item.duration || '—' }}</td>
            <td><span class="ui-status" :class="syncStatusTone(item.status)">{{ item.status }}</span></td>
            <td>{{ item.failed_step }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p v-else-if="!error" class="sync-empty">{{ loading ? '正在加载运行记录…' : '没有符合条件的运行记录。' }}</p>
  </article>

  <article v-else class="ui-stack">
    <div class="sync-head">
      <div class="run-title">
        <button class="sync-btn" type="button" @click="$emit('openRun', 0)">← 返回列表</button>
        <h2>{{ current?.name_snapshot || '运行详情' }}</h2>
      </div>
      <div v-if="current" class="sync-actions">
        <button v-if="active" class="sync-btn danger" type="button" :disabled="busy || Boolean(current.cancel_requested)" @click="cancel">{{ current.cancel_requested ? '正在取消…' : '取消运行' }}</button>
        <button v-if="canResume" class="sync-btn primary" type="button" :disabled="busy" @click="rerun('failed')">从失败步骤重新执行</button>
        <button v-if="!active" class="sync-btn" :class="{ primary: !canResume && current.status !== '成功' }" type="button" :disabled="busy" @click="rerun('all')">{{ current.source_type === 'pipeline' ? '整链重新执行' : '重新执行' }}</button>
      </div>
    </div>
    <div v-if="error" class="sync-alert is-danger"><span>{{ error }}</span><button class="sync-link" type="button" @click="loadRun(runId)">重试</button></div>
    <p v-if="!current && !error" class="sync-empty">正在加载运行详情…</p>
    <template v-if="current">
      <section class="ui-card sync-card">
        <dl class="run-facts">
          <div><dt>状态</dt><dd><span class="ui-status" :class="syncStatusTone(current.status)">{{ current.status }}</span></dd></div>
          <div><dt>类型</dt><dd>{{ current.source_type === 'pipeline' ? '流水线' : '抽取程序' }}</dd></div>
          <div><dt>触发</dt><dd>{{ current.trigger_mode }}</dd></div>
          <div><dt>业务日期</dt><dd>{{ current.biz_date || '—' }}</dd></div>
          <div><dt>开始时间</dt><dd>{{ syncTime(current.started_at || current.created_at) }}</dd></div>
          <div><dt>耗时</dt><dd>{{ active ? '进行中' : current.duration || '—' }}</dd></div>
        </dl>
        <div v-if="current.progress" class="run-progress">
          <div class="run-progress__bar" role="progressbar" :aria-valuenow="current.progress.percent" aria-valuemin="0" aria-valuemax="100">
            <i :style="{ width: `${current.progress.percent}%` }" />
          </div>
          <p class="sync-note">{{ current.progress.percent }}% · {{ current.progress.message || (active ? '正在按步骤顺序执行' : current.status) }}</p>
        </div>
        <p v-if="current.error" class="sync-alert" :class="current.status === '失败' ? 'is-danger' : 'is-warn'">{{ current.error }}</p>
        <p v-else-if="active" class="sync-note">正在按步骤顺序执行，页面会自动刷新。</p>
      </section>
      <article v-for="step in current.steps || []" :key="step.seq" class="ui-card sync-card">
        <div class="run-meta">
          <b class="sync-seq">{{ step.seq }}</b>
          <strong>{{ step.name_snapshot }}</strong>
          <span class="sync-tag" :class="step.step_type">{{ stepLabel[step.step_type] || step.step_type }}</span>
          <span class="ui-status sync-count" :class="syncStatusTone(step.status)">{{ step.status }}</span>
        </div>
        <div v-if="step.detail?.tables?.length" class="sync-table-wrap">
          <table class="sync-table">
            <thead><tr><th>源表</th><th>目标表</th><th>方式</th><th>读取</th><th>写入</th><th>水位</th><th>状态</th></tr></thead>
            <tbody>
              <tr v-for="table in step.detail.tables" :key="String(table.source)">
                <td class="sync-mono">{{ table.source }}</td>
                <td class="sync-mono">{{ table.target }}</td>
                <td>{{ table.mode }}</td>
                <td>{{ table.read ?? '—' }}</td>
                <td>{{ table.written ?? '—' }}</td>
                <td>{{ table.watermark_from || table.watermark_to ? `${table.watermark_from || '—'} → ${table.watermark_to || '—'}` : '—' }}</td>
                <td><span class="ui-status" :class="syncStatusTone(String(table.status))">{{ table.status }}</span></td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-if="step.detail?.procedure" class="sync-note sync-mono">{{ step.detail.db }}.{{ step.detail.procedure }}({{ (step.detail.args || []).join(', ') }})</p>
        <pre v-if="step.error" class="run-error">{{ step.error }}</pre>
      </article>
    </template>
  </article>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { syncApi, syncError, syncStatusTone, syncTime, type SyncRun } from '@/api/sync'

const props = defineProps<{ runId: number }>()
const emit = defineEmits<{ openRun: [id: number] }>()
const statuses = ['排队中', '执行中', '成功', '失败', '未执行', '跳过', '已取消']
const triggers = ['手动', '定时', '补执行']
const stepLabel: Record<string, string> = { extract: '抽取', procedure: '存储过程', check: '检查' }
const runs = ref<SyncRun[]>([])
const current = ref<SyncRun | null>(null)
const error = ref('')
const loading = ref(false)
const busy = ref(false)
const query = ref('')
const status = ref('all')
const trigger = ref('all')
let timer = 0
let debounce = 0
let alive = true

const isActive = (value?: string) => value === '执行中' || value === '排队中'
const active = computed(() => isActive(current.value?.status))
const canResume = computed(() => current.value?.status === '失败' && current.value.source_type === 'pipeline' && Boolean(current.value.steps?.some(step => step.status === '失败')))

function schedule(fn: () => void) {
  window.clearTimeout(timer)
  if (alive) timer = window.setTimeout(fn, 1000)
}

async function load(silent = false) {
  window.clearTimeout(timer)
  if (!silent) loading.value = true
  error.value = ''
  try {
    const data = await syncApi.runs(status.value, trigger.value, query.value.trim())
    if (props.runId) return
    runs.value = data.runs
    if (runs.value.some(item => isActive(item.status))) schedule(() => load(true))
  } catch (err) { error.value = syncError(err, '运行记录暂时无法加载') }
  finally { loading.value = false }
}

function debounced() {
  window.clearTimeout(debounce)
  debounce = window.setTimeout(() => load(), 300)
}

function reset() {
  query.value = ''
  status.value = 'all'
  trigger.value = 'all'
  load()
}

async function loadRun(id: number) {
  window.clearTimeout(timer)
  error.value = ''
  try {
    const data = await syncApi.run(id)
    if (props.runId !== id) return
    current.value = data
    if (isActive(data.status)) schedule(() => loadRun(id))
  } catch (err) {
    if (props.runId === id) error.value = syncError(err, '运行详情暂时无法加载')
  }
}

async function cancel() {
  if (!current.value) return
  try { await ElMessageBox.confirm('取消后已经写入的数据不会回滚。', '取消运行', { confirmButtonText: '取消运行', cancelButtonText: '继续运行', type: 'warning' }) }
  catch { return }
  busy.value = true
  try {
    await syncApi.cancelRun(current.value.id)
    ElMessage.success('已请求取消，当前批次结束后停止')
    await loadRun(current.value.id)
  } catch (err) { ElMessage.error(syncError(err, '取消没有完成')) }
  finally { busy.value = false }
}

async function rerun(mode: string) {
  if (!current.value) return
  const text = mode === 'failed' ? '从失败步骤继续执行，之前成功的步骤不再重复。' : `将使用业务日期 ${current.value.biz_date || '昨天'} 重新执行。`
  try { await ElMessageBox.confirm(text, '重新执行', { confirmButtonText: '开始执行', cancelButtonText: '取消' }) }
  catch { return }
  busy.value = true
  try {
    const result = await syncApi.rerun(current.value.id, mode, current.value.biz_date)
    emit('openRun', result.id)
  } catch (err) { ElMessage.error(syncError(err, '没有重新执行')) }
  finally { busy.value = false }
}

watch(() => props.runId, id => {
  window.clearTimeout(timer)
  current.value = null
  if (id) loadRun(id)
  else load()
}, { immediate: true })

onBeforeUnmount(() => {
  alive = false
  window.clearTimeout(timer)
  window.clearTimeout(debounce)
})
</script>
