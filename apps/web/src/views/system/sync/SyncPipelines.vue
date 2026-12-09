<template>
  <article class="ui-card sync-card">
    <header class="sync-head">
      <div><h2>流水线</h2><p class="sync-note">上一步成功才执行下一步。调度按本机时间触发，错过超过宽限时间只记未执行。</p></div>
      <button class="sync-btn primary" type="button" @click="edit(null)">新建流水线</button>
    </header>
    <p v-if="error" class="sync-result">{{ error }}</p>
    <table v-if="pipelines.length" class="sync-table">
      <thead><tr><th>名称</th><th>调度</th><th>下次</th><th>步骤</th><th>最近</th><th>状态</th><th>操作</th></tr></thead>
      <tbody>
        <tr v-for="item in pipelines" :key="item.id" @click="edit(item.id)">
          <td><strong>{{ item.name }}</strong><small class="sync-note">{{ item.description }}</small></td>
          <td>{{ item.schedule_label }}</td>
          <td>{{ item.next_run }}</td>
          <td>{{ item.step_count }} 步</td>
          <td><span class="ui-status" :class="syncStatusTone(item.last_status)">{{ item.last_status }}</span></td>
          <td><span class="ui-status" :class="item.enabled ? 'ui-status--success' : ''">{{ item.enabled ? '启用' : '停用' }}</span></td>
          <td class="sync-actions" @click.stop>
            <button class="sync-btn" type="button" @click="toggle(item)">{{ item.enabled ? '停用' : '启用' }}</button>
            <button class="sync-btn" type="button" @click="run(item)">运行</button>
            <button class="sync-btn" type="button" @click="copy(item.id)">复制</button>
            <button class="sync-btn danger" type="button" @click="remove(item)">删除</button>
          </td>
        </tr>
      </tbody>
    </table>
    <p v-else class="sync-empty ui-muted">还没有流水线。</p>
  </article>

  <div v-if="running" class="sync-mask" @click.self="running = null">
    <form class="sync-dialog" style="width:min(420px,100%)" @submit.prevent="confirmRun">
      <header><h2>运行 {{ running.name }}</h2><button class="sync-btn" type="button" @click="running = null">关闭</button></header>
      <div class="body"><label class="field">业务日期<input v-model="bizDate" type="date" required /></label></div>
      <footer><button class="sync-btn primary" :disabled="busy">开始运行</button></footer>
    </form>
  </div>

  <div v-if="editor" class="sync-mask">
    <form class="sync-dialog" @submit.prevent="save">
      <header><h2>{{ editor.id ? '编辑流水线' : '新建流水线' }}</h2><button class="sync-btn" type="button" @click="editor = null">关闭</button></header>
      <div class="body sync-layout">
        <section>
          <div class="sync-grid">
            <label class="field">名称<input v-model="editor.name" maxlength="50" required /></label>
            <label class="field">说明<input v-model="editor.description" /></label>
          </div>
          <header class="sync-head"><h2>执行顺序</h2></header>
          <div class="sync-toolbar">
            <el-select v-model="pickedProgram" filterable style="width:100%"><el-option label="加入已启用的抽取程序" value="" /><el-option v-for="item in enabledPrograms" :key="item.id" :label="`${item.name} · ${item.table_count} 张表`" :value="item.id" /></el-select>
            <button class="sync-btn" type="button" @click="addProgram">加入</button>
            <button class="sync-btn" type="button" @click="showProc = !showProc">加入存储过程</button>
          </div>
          <div v-if="showProc" class="map-card">
            <div class="sync-grid">
              <label class="field">过程所在库<input v-model="proc.db" /></label>
              <label class="field">存储过程<input v-model="proc.name" placeholder="sp_build_voucher" /></label>
              <label class="field">参数
                <el-select v-model="proc.param" filterable style="width:100%"><el-option label="传入业务日期" value="biz_date" /><el-option label="无参数" value="none" /><el-option label="传入常量" value="const" /></el-select>
              </label>
              <label v-if="proc.param === 'const'" class="field">常量值<input v-model="proc.constValue" /></label>
            </div>
            <div class="sync-actions">
              <button class="sync-btn" type="button" @click="loadProcedures">读取过程列表</button>
              <el-select v-model="proc.name" v-if="procedures.length" filterable style="width:100%"><el-option v-for="name in procedures" :key="name" :label="name" :value="name" /></el-select>
              <button class="sync-btn primary" type="button" @click="addProcedure">加入顺序</button>
            </div>
          </div>
          <div class="step-list">
            <div v-for="(item, index) in editor.steps" :key="index" class="step-row">
              <span><small class="sync-note">{{ item.step_type === 'extract' ? '抽取' : '过程' }}</small><strong>{{ item.name }}</strong><small class="sync-note">{{ item.meta }}</small></span>
              <span class="sync-actions">
                <button type="button" :disabled="index === 0" @click="move(index, -1)">上移</button>
                <button type="button" :disabled="index === editor.steps.length - 1" @click="move(index, 1)">下移</button>
                <button class="danger" type="button" @click="editor.steps.splice(index, 1)">移除</button>
              </span>
            </div>
            <p v-if="!editor.steps.length" class="sync-note">还没有步骤。</p>
          </div>
        </section>
        <aside class="ui-card sync-card">
          <h2>调度</h2>
          <div class="mode-grid">
            <button v-for="item in modes" :key="item.key" class="sync-btn" type="button" :class="{ active: editor.mode === item.key }" @click="editor.mode = item.key">{{ item.label }}</button>
          </div>
          <label v-if="editor.mode === 'daily' || editor.mode === 'weekly'" class="field">时刻<input v-model="editor.clock" type="time" /></label>
          <div v-if="editor.mode === 'weekly'" class="week-row">
            <label v-for="(name, index) in weekNames" :key="name"><input v-model="editor.weekdays" type="checkbox" :value="index" />周{{ name }}</label>
          </div>
          <template v-if="editor.mode === 'interval'">
            <label class="field">间隔小时<input v-model.number="editor.hours" type="number" min="1" /></label>
            <label class="field">允许开始<input v-model="editor.start" type="time" /></label>
            <label class="field">允许结束<input v-model="editor.end" type="time" /></label>
          </template>
          <label class="field"><span><input v-model="editor.enabled" type="checkbox" /> 启用这条流水线</span></label>
        </aside>
      </div>
      <p v-if="editorError" class="sync-result">{{ editorError }}</p>
      <footer><span></span><button class="sync-btn primary" :disabled="busy">保存流水线</button></footer>
    </form>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { syncApi, syncStatusTone, yesterday, type SyncPipeline, type SyncProgram } from '@/api/sync'

interface DraftStep { step_type: 'extract' | 'procedure'; program_id?: number; proc_db?: string; proc_name?: string; param_mode?: string; const_value?: string; name: string; meta: string }
interface Draft { id: number | null; name: string; description: string; enabled: boolean; mode: string; clock: string; weekdays: number[]; hours: number; start: string; end: string; steps: DraftStep[] }

const emit = defineEmits<{ ran: [id: number] }>()
const pipelines = ref<SyncPipeline[]>([])
const programs = ref<SyncProgram[]>([])
const error = ref('')
const editor = ref<Draft | null>(null)
const editorError = ref('')
const running = ref<SyncPipeline | null>(null)
const bizDate = ref(yesterday())
const busy = ref(false)
const showProc = ref(false)
const pickedProgram = ref<number | ''>('')
const procedures = ref<string[]>([])
const proc = reactive({ db: 'sj_ana', name: '', param: 'biz_date', constValue: '' })
const weekNames = ['一', '二', '三', '四', '五', '六', '日']
const modes = [
  { key: 'off', label: '不自动执行' },
  { key: 'daily', label: '每天' },
  { key: 'weekly', label: '每周' },
  { key: 'interval', label: '按间隔' },
]
const enabledPrograms = computed(() => programs.value.filter(item => item.enabled))

function clock(schedule: Record<string, unknown>) {
  const hour = Number(schedule.hour ?? 2)
  const minute = Number(schedule.minute ?? 10)
  return `${String(hour).padStart(2, '0')}:${String(minute).padStart(2, '0')}`
}

async function load() {
  const [pipes, list] = await Promise.all([syncApi.pipelines(), syncApi.programs()])
  pipelines.value = pipes.pipelines
  programs.value = list.programs
}

async function edit(id: number | null) {
  editorError.value = ''
  showProc.value = false
  if (!id) {
    editor.value = { id: null, name: '', description: '', enabled: true, mode: 'daily', clock: '02:10', weekdays: [], hours: 4, start: '20:00', end: '06:00', steps: [] }
    return
  }
  const item = await syncApi.pipeline(id)
  const schedule = item.schedule || {}
  editor.value = {
    id: item.id,
    name: item.name,
    description: item.description || '',
    enabled: Boolean(item.enabled),
    mode: item.schedule_mode || 'off',
    clock: clock(schedule),
    weekdays: Array.isArray(schedule.weekdays) ? schedule.weekdays as number[] : [],
    hours: Number(schedule.hours || 4),
    start: String(schedule.start || '20:00'),
    end: String(schedule.end || '06:00'),
    steps: (item.steps || []).map(step => step.step_type === 'extract'
      ? { step_type: 'extract', program_id: step.program_id || undefined, name: step.program_name || '抽取程序', meta: `${step.table_count || 0} 张表` }
      : { step_type: 'procedure', proc_db: step.proc_db || '', proc_name: step.proc_name || '', param_mode: step.param_mode || 'none', const_value: step.const_value || '', name: step.display_name || step.proc_name || '存储过程', meta: `${step.proc_db} · ${step.param_mode}` }),
  }
}

function addProgram() {
  const program = programs.value.find(item => item.id === Number(pickedProgram.value))
  if (!editor.value || !program) return
  if (editor.value.steps.some(step => step.program_id === program.id)) { editorError.value = '同一个抽取程序在一条流水线里只能出现一次'; return }
  editor.value.steps.push({ step_type: 'extract', program_id: program.id, name: program.name, meta: `${program.table_count || 0} 张表` })
  pickedProgram.value = ''
}
async function loadProcedures() {
  try { procedures.value = (await syncApi.procedures(proc.db)).procedures }
  catch (err) { editorError.value = err instanceof Error ? err.message : '没有读到存储过程' }
}
function addProcedure() {
  if (!editor.value || !proc.name.trim()) { editorError.value = '请填写存储过程'; return }
  editor.value.steps.push({ step_type: 'procedure', proc_db: proc.db.trim(), proc_name: proc.name.trim(), param_mode: proc.param, const_value: proc.constValue, name: proc.name.trim(), meta: `${proc.db} · ${proc.param}` })
}
function move(index: number, offset: number) {
  const list = editor.value?.steps
  if (!list) return
  const next = index + offset
  ;[list[index], list[next]] = [list[next], list[index]]
}

async function save() {
  if (!editor.value) return
  const [hour, minute] = editor.value.clock.split(':').map(Number)
  const schedule = editor.value.mode === 'weekly'
    ? { weekdays: editor.value.weekdays, hour, minute }
    : editor.value.mode === 'interval'
      ? { hours: editor.value.hours, start: editor.value.start, end: editor.value.end }
      : editor.value.mode === 'daily' ? { hour, minute } : {}
  busy.value = true
  editorError.value = ''
  try {
    await syncApi.savePipeline(editor.value.id, {
      name: editor.value.name.trim(),
      description: editor.value.description.trim(),
      enabled: editor.value.enabled,
      schedule_mode: editor.value.mode,
      schedule,
      steps: editor.value.steps.map(step => step.step_type === 'extract'
        ? { step_type: 'extract', program_id: step.program_id }
        : { step_type: 'procedure', proc_db: step.proc_db, proc_name: step.proc_name, param_mode: step.param_mode, const_value: step.const_value, display_name: step.name }),
    })
    ElMessage.success('流水线已保存')
    editor.value = null
    await load()
  } catch (err) {
    editorError.value = err instanceof Error ? err.message : '保存没有完成'
  } finally { busy.value = false }
}

async function toggle(item: SyncPipeline) { await syncApi.enablePipeline(item.id, !item.enabled); await load() }
function run(item: SyncPipeline) { running.value = item; bizDate.value = yesterday() }
async function confirmRun() {
  if (!running.value) return
  busy.value = true
  try {
    const result = await syncApi.runPipeline(running.value.id, bizDate.value)
    running.value = null
    emit('ran', result.id)
  } catch (err) { ElMessage.error(err instanceof Error ? err.message : '没有开始运行') }
  finally { busy.value = false }
}
async function copy(id: number) { await syncApi.copyPipeline(id); ElMessage.success('已复制为停用副本'); await load() }
async function remove(item: SyncPipeline) {
  try { await ElMessageBox.confirm(`删除流水线「${item.name}」？已产生的运行记录仍会保留。`, '删除确认') }
  catch { return }
  await syncApi.deletePipeline(item.id)
  await load()
}

onMounted(() => load().catch(err => { error.value = err instanceof Error ? err.message : '流水线暂时无法加载' }))
</script>
