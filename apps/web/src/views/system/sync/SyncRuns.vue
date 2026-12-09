<template>
  <article v-if="!current" class="ui-card sync-card">
    <header class="sync-head">
      <div><h2>运行记录</h2><p class="sync-note">保留最近 200 条。取消运行不会回滚已经写入的数据。</p></div>
    </header>
    <div class="sync-toolbar">
      <el-input v-model="query" clearable placeholder="搜索名称" style="width: 240px" @keyup.enter="load" />
      <el-select v-model="status" filterable style="width: 140px" @change="load">
        <el-option value="all" label="全部状态" />
        <el-option value="排队中" label="排队中" />
        <el-option value="执行中" label="执行中" />
        <el-option value="成功" label="成功" />
        <el-option value="失败" label="失败" />
        <el-option value="未执行" label="未执行" />
        <el-option value="已取消" label="已取消" />
      </el-select>
      <el-select v-model="trigger" filterable style="width: 130px" @change="load">
        <el-option value="all" label="全部触发" />
        <el-option value="手动" label="手动" />
        <el-option value="定时" label="定时" />
      </el-select>
      <button class="sync-btn" type="button" @click="load">查询</button>
    </div>
    <p v-if="error" class="sync-result">{{ error }}</p>
    <table v-if="runs.length" class="sync-table">
      <thead><tr><th>时间</th><th>名称</th><th>触发</th><th>业务日期</th><th>耗时</th><th>状态</th><th>停在</th></tr></thead>
      <tbody>
        <tr v-for="item in runs" :key="item.id" @click="$emit('openRun', item.id)">
          <td>{{ (item.started_at || item.created_at || '').slice(5, 16) }}</td>
          <td>{{ item.name_snapshot }}</td>
          <td>{{ item.trigger_mode }}</td>
          <td>{{ item.biz_date || '—' }}</td>
          <td>{{ item.duration }}</td>
          <td><span class="ui-status" :class="syncStatusTone(item.status)">{{ item.status }}</span></td>
          <td>{{ item.failed_step }}</td>
        </tr>
      </tbody>
    </table>
    <p v-else class="sync-empty ui-muted">没有符合条件的运行记录。</p>
  </article>

  <article v-else class="ui-stack">
    <header class="sync-head">
      <div><button class="sync-btn" type="button" @click="$emit('openRun', 0)">返回列表</button><h2>{{ current.name_snapshot }}</h2></div>
      <div class="sync-actions">
        <button v-if="current.status === '执行中' || current.status === '排队中'" class="sync-btn danger" type="button" @click="cancel">取消运行</button>
        <button v-if="current.status === '失败' && current.source_type === 'pipeline'" class="sync-btn primary" type="button" @click="rerun('failed')">从失败步骤重新执行</button>
        <button v-if="current.status === '失败'" class="sync-btn" type="button" @click="rerun('all')">{{ current.source_type === 'pipeline' ? '整链重新执行' : '重新执行' }}</button>
      </div>
    </header>
    <section class="ui-card sync-card">
      <div class="run-meta">
        <span class="ui-status" :class="syncStatusTone(current.status)">{{ current.status }}</span>
        <span>{{ current.trigger_mode }} · 业务日期 {{ current.biz_date || '—' }} · {{ current.duration || '—' }}</span>
      </div>
      <p>{{ current.error || '按步骤顺序执行。' }}</p>
    </section>
    <article v-for="step in current.steps || []" :key="step.seq" class="ui-card sync-card">
      <div class="run-meta"><span class="ui-status" :class="syncStatusTone(step.status)">{{ step.status }}</span><strong>{{ step.name_snapshot }}</strong><small class="sync-note">{{ step.step_type }}</small></div>
      <table v-if="step.detail?.tables" class="sync-table">
        <thead><tr><th>源表</th><th>目标表</th><th>方式</th><th>读取</th><th>写入</th><th>水位</th><th>状态</th></tr></thead>
        <tbody>
          <tr v-for="table in step.detail.tables" :key="String(table.source)">
            <td>{{ table.source }}</td><td>{{ table.target }}</td><td>{{ table.mode }}</td><td>{{ table.read ?? '—' }}</td><td>{{ table.written ?? '—' }}</td>
            <td>{{ table.watermark_from || '—' }} → {{ table.watermark_to || '—' }}</td><td>{{ table.status }}</td>
          </tr>
        </tbody>
      </table>
      <p v-if="step.detail?.procedure" class="sync-note">{{ step.detail.db }}.{{ step.detail.procedure }} · 参数 {{ JSON.stringify(step.detail.args || []) }}</p>
      <pre v-if="step.error" class="run-error">{{ step.error }}</pre>
    </article>
  </article>
</template>

<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { syncApi, syncStatusTone, type SyncRun } from '@/api/sync'

const props = defineProps<{ runId: number }>()
const emit = defineEmits<{ openRun: [id: number] }>()
const runs = ref<SyncRun[]>([])
const current = ref<SyncRun | null>(null)
const error = ref('')
const query = ref('')
const status = ref('all')
const trigger = ref('all')
let timer = 0

async function load() {
  error.value = ''
  try { runs.value = (await syncApi.runs(status.value, trigger.value, query.value)).runs }
  catch (err) { error.value = err instanceof Error ? err.message : '运行记录暂时无法加载' }
}
async function loadRun(id: number) {
  if (!id) { current.value = null; window.clearTimeout(timer); return }
  current.value = await syncApi.run(id)
  if (current.value.status === '执行中' || current.value.status === '排队中') timer = window.setTimeout(() => loadRun(id), 5000)
}
async function cancel() {
  if (!current.value) return
  await syncApi.cancelRun(current.value.id)
  ElMessage.success('已请求取消。已写入的数据不回滚。')
  await loadRun(current.value.id)
}
async function rerun(mode: string) {
  if (!current.value) return
  const result = await syncApi.rerun(current.value.id, mode, current.value.biz_date)
  emit('openRun', result.id)
}

watch(() => props.runId, id => { window.clearTimeout(timer); if (id) loadRun(id).catch(err => { error.value = err instanceof Error ? err.message : '运行详情暂时无法加载' }); else load() }, { immediate: true })
onBeforeUnmount(() => window.clearTimeout(timer))
</script>
