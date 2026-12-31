<template>
  <article class="ui-card sync-card">
    <header class="sync-head">
      <div>
        <h2>流水线</h2>
        <p class="sync-note">上一步成功才执行下一步。调度按北京时间触发，错过超过宽限时间只记未执行。</p>
      </div>
      <button class="sync-btn primary" type="button" @click="edit(null)">新建流水线</button>
    </header>
    <div v-if="error" class="sync-alert is-danger">
      <span>{{ error }}</span><button class="sync-link" type="button" @click="reload">重试</button>
    </div>
    <div v-if="pipelines.length" class="sync-toolbar sync-filter">
      <input v-model="query" class="sync-input sync-search" type="search" placeholder="搜索流水线名称或说明" aria-label="搜索流水线" />
      <span class="sync-note sync-count">{{ visible.length }} / {{ pipelines.length }} 条</span>
    </div>
    <p v-if="loading" class="sync-empty">正在加载流水线…</p>
    <div v-else-if="visible.length" class="sync-table-wrap">
      <table class="sync-table">
        <thead><tr><th>名称</th><th>调度</th><th>下次执行</th><th>步骤</th><th>最近运行</th><th>启用</th><th class="is-right">操作</th></tr></thead>
        <tbody>
          <tr v-for="item in visible" :key="item.id" class="is-clickable" tabindex="0" @click="edit(item.id)" @keydown.enter.self="edit(item.id)">
            <td class="sync-name"><strong>{{ item.name }}</strong><small v-if="item.description" class="sync-note">{{ item.description }}</small></td>
            <td>{{ item.schedule_label }}</td>
            <td>{{ item.next_run }}</td>
            <td>{{ item.step_count }} 步</td>
            <td><span class="ui-status" :class="syncStatusTone(item.last_status)">{{ item.last_status }}</span></td>
            <td @click.stop><el-switch :model-value="Boolean(item.enabled)" :loading="pending === item.id" :aria-label="`启用 ${item.name}`" @change="toggle(item)" /></td>
            <td class="is-right" @click.stop>
              <div class="sync-row-actions">
                <button class="sync-btn" type="button" @click="run(item)">运行</button>
                <button class="sync-btn" type="button" @click="edit(item.id)">编辑</button>
                <el-dropdown trigger="click" @command="(cmd: string) => cmd === 'copy' ? copy(item.id) : remove(item)">
                  <button class="sync-btn" type="button" aria-label="更多操作">更多</button>
                  <template #dropdown>
                    <el-dropdown-menu>
                      <el-dropdown-item command="copy">复制为停用副本</el-dropdown-item>
                      <el-dropdown-item command="remove" class="sync-danger-item">删除</el-dropdown-item>
                    </el-dropdown-menu>
                  </template>
                </el-dropdown>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <div v-else-if="pipelines.length" class="sync-empty">没有符合条件的流水线。</div>
    <div v-else-if="!error" class="sync-empty">
      <strong>还没有流水线</strong>
      <span>把抽取程序和存储过程串起来，并设置自动执行时间。</span>
      <button class="sync-btn primary" type="button" @click="edit(null)">新建流水线</button>
    </div>
  </article>

  <SyncDialog v-if="running" size="small" :title="`运行 ${running.name}`" subtitle="手动运行会立即按步骤顺序执行。" :busy="busy" @close="running = null" @submit="confirmRun">
    <label class="sync-field"><span>业务日期</span><input v-model="bizDate" class="sync-input" type="date" data-autofocus /></label>
    <p class="sync-note">默认取昨天，会传给使用业务日期参数的存储过程。</p>
    <template #footer>
      <span />
      <div class="sync-actions">
        <button class="sync-btn" type="button" @click="running = null">取消</button>
        <button class="sync-btn primary" type="submit" :disabled="busy || !bizDate">{{ busy ? '正在启动…' : '开始运行' }}</button>
      </div>
    </template>
  </SyncDialog>

  <SyncDialog
    v-if="editor"
    ref="dialog"
    :title="editor.id ? '编辑流水线' : '新建流水线'"
    subtitle="编排执行步骤，并设置自动执行时间。"
    :error="editorError"
    :dirty="dirty"
    :busy="busy"
    @close="editor = null"
    @submit="save"
  >
    <div class="sync-fields three">
      <label class="sync-field"><span>流水线名称 <i>*</i></span><input v-model="editor.name" class="sync-input" maxlength="50" placeholder="例如：每日经营数据同步" data-autofocus /></label>
      <label class="sync-field"><span>说明</span><input v-model="editor.description" class="sync-input" placeholder="可选，写清用途" /></label>
      <div class="sync-field"><span>状态</span><label class="sync-switch"><el-switch v-model="editor.enabled" />{{ editor.enabled ? '启用' : '停用' }}</label></div>
    </div>

    <div class="pipe-layout">
      <section class="pipe-main">
        <header class="sync-subhead">
          <h3>执行步骤 <small class="sync-note">{{ editor.steps.length }} / 30</small></h3>
          <div class="sync-actions">
            <button class="sync-btn" :class="{ active: adder === 'extract' }" type="button" @click="openAdder('extract')">+ 抽取程序</button>
            <button class="sync-btn" :class="{ active: adder === 'procedure' }" type="button" @click="openAdder('procedure')">+ 存储过程</button>
          </div>
        </header>

        <div v-if="adder === 'extract'" class="adder">
          <div v-if="!enabledPrograms.length" class="pick-hint">
            还没有已启用的抽取程序。
            <button class="sync-link" type="button" @click="goPrograms">去新建抽取程序</button>
          </div>
          <template v-else>
            <input v-model="programQuery" class="sync-input" type="search" placeholder="搜索抽取程序" aria-label="搜索可加入的抽取程序" />
            <div class="adder-list">
              <button v-for="item in candidates" :key="item.id" class="pick-item" :class="{ picked: used(item.id) }" type="button" :disabled="used(item.id)" @click="addProgram(item)">
                <span class="sync-name"><strong>{{ item.name }}</strong><small class="sync-note">{{ item.table_count || 0 }} 张表 · {{ item.mode_label }}</small></span>
                <em>{{ used(item.id) ? '已加入' : '加入' }}</em>
              </button>
              <p v-if="!candidates.length" class="pick-hint">没有匹配的抽取程序。</p>
            </div>
          </template>
        </div>

        <div v-if="adder === 'procedure'" class="adder">
          <div class="sync-fields">
            <div class="sync-field"><span>过程所在库 <i>*</i></span>
              <el-autocomplete v-model="proc.db" :fetch-suggestions="suggest(databases)" placeholder="选择或输入数据库" aria-label="过程所在库" @change="loadProcedures" @select="loadProcedures" />
            </div>
            <div class="sync-field"><span>存储过程 <i>*</i></span>
              <el-autocomplete v-model="proc.name" :fetch-suggestions="suggest(procedures)" :placeholder="procLoading ? '正在读取存储过程…' : '选择或输入存储过程名'" aria-label="存储过程" @change="loadProcedureParams" @select="loadProcedureParams" />
            </div>
            <div class="sync-field span-2"><span>参数</span>
              <div class="param-list">
                <div v-for="(item, index) in proc.params" :key="index" class="param-row">
                  <span class="sync-mono">{{ item.name || `参数 ${index + 1}` }}</span>
                  <el-select v-model="item.kind">
                    <el-option v-for="kind in paramKinds" :key="kind.value" :label="kind.label" :value="kind.value" />
                  </el-select>
                  <input v-if="item.kind === 'const' || item.kind === 'expr'" v-model="item.value" class="sync-input" :placeholder="item.kind === 'expr' ? '例如 DATE_FORMAT(biz_date, \'%Y%m%d\')' : '常量值'" />
                  <button class="sync-icon danger" type="button" aria-label="移除参数" @click="proc.params.splice(index, 1)">×</button>
                </div>
                <div class="sync-actions">
                  <button class="sync-link" type="button" @click="proc.params.push({ name: '', kind: 'biz_date', value: '' })">添加参数</button>
                  <button class="sync-link" type="button" @click="fillExpr('DATE_FORMAT(biz_date, \'%Y%m%d\')')">插入 DATE_FORMAT</button>
                  <span class="sync-note">无参数就留空。表达式可用 biz_date、today、yesterday，以及 DATE_FORMAT、DATE_ADD、DATE_SUB、CONCAT。</span>
                </div>
              </div>
            </div>
          </div>
          <p v-if="procError" class="sync-note is-warn">{{ procError }}，可以直接输入存储过程名称。</p>
          <div class="sync-actions end">
            <button class="sync-btn" type="button" @click="adder = ''">收起</button>
            <button class="sync-btn primary" type="button" @click="addProcedure">加入步骤</button>
          </div>
        </div>

        <ol v-if="editor.steps.length" class="flow">
          <li
            v-for="(item, index) in editor.steps"
            :key="item.uid"
            class="flow-step"
            :class="{ over: overIndex === index && dragIndex !== index, invalid: stepIssue(item) }"
            :draggable="editing !== item.uid"
            @dragstart="dragIndex = index"
            @dragover.prevent="overIndex = index"
            @drop.prevent="drop(index)"
            @dragend="dragIndex = -1; overIndex = -1"
          >
            <div class="flow-step__row">
              <span class="flow-grip" title="拖动调整顺序" aria-hidden="true">⋮⋮</span>
              <b class="sync-seq">{{ index + 1 }}</b>
              <span class="sync-tag" :class="item.step_type">{{ item.step_type === 'extract' ? '抽取' : '过程' }}</span>
              <span class="sync-name">
                <strong>{{ item.name }}</strong>
                <small class="sync-note" :class="{ 'is-danger': stepIssue(item) }">{{ stepIssue(item) || metaOf(item) }}</small>
              </span>
              <span class="sync-row-actions">
                <button v-if="item.step_type === 'procedure'" class="sync-link" type="button" @click="editing = editing === item.uid ? 0 : item.uid">{{ editing === item.uid ? '收起' : '编辑' }}</button>
                <button class="sync-icon" type="button" :disabled="index === 0" aria-label="上移" title="上移" @click="move(index, index - 1)">↑</button>
                <button class="sync-icon" type="button" :disabled="index === editor.steps.length - 1" aria-label="下移" title="下移" @click="move(index, index + 1)">↓</button>
                <button class="sync-icon danger" type="button" aria-label="移除" title="移除" @click="editor.steps.splice(index, 1)">×</button>
              </span>
            </div>
            <div v-if="editing === item.uid" class="flow-edit">
              <label class="sync-field"><span>步骤名称</span><input v-model="item.name" class="sync-input" /></label>
              <div class="param-list">
                <div v-for="(param, pIndex) in item.params" :key="pIndex" class="param-row">
                  <span class="sync-mono">{{ param.name || `参数 ${pIndex + 1}` }}</span>
                  <el-select v-model="param.kind">
                    <el-option v-for="kind in paramKinds" :key="kind.value" :label="kind.label" :value="kind.value" />
                  </el-select>
                  <input v-if="param.kind === 'const' || param.kind === 'expr'" v-model="param.value" class="sync-input" :placeholder="param.kind === 'expr' ? '例如 DATE_FORMAT(biz_date, \'%Y-%m-%d\')' : '常量值'" />
                  <button class="sync-icon danger" type="button" aria-label="移除参数" @click="item.params?.splice(pIndex, 1)">×</button>
                </div>
                <button class="sync-link" type="button" @click="(item.params ||= []).push({ name: '', kind: 'const', value: '' })">添加参数</button>
              </div>
            </div>
          </li>
        </ol>
        <div v-else-if="!adder" class="sync-empty flow-empty">
          <strong>还没有步骤</strong>
          <span>先加入抽取程序，再按需加入后续的存储过程。</span>
        </div>
      </section>

      <aside class="schedule">
        <h3>调度</h3>
        <div class="mode-grid">
          <button v-for="item in modes" :key="item.key" class="sync-btn" type="button" :class="{ active: editor.mode === item.key }" @click="editor.mode = item.key">{{ item.label }}</button>
        </div>
        <div v-if="editor.mode === 'weekly'" class="sync-field">
          <span>执行日</span>
          <div class="week-row">
            <button v-for="(name, index) in weekNames" :key="name" type="button" :class="{ active: editor.weekdays.includes(index) }" :aria-pressed="editor.weekdays.includes(index)" :aria-label="`周${name}`" @click="toggleDay(index)">{{ name }}</button>
          </div>
          <div class="sync-actions">
            <button class="sync-link" type="button" @click="editor.weekdays = [0, 1, 2, 3, 4]">工作日</button>
            <button class="sync-link" type="button" @click="editor.weekdays = [5, 6]">周末</button>
          </div>
        </div>
        <label v-if="editor.mode === 'daily' || editor.mode === 'weekly'" class="sync-field"><span>执行时刻</span><input v-model="editor.clock" class="sync-input" type="time" /></label>
        <template v-if="editor.mode === 'interval'">
          <div class="sync-field"><span>间隔小时</span><el-input-number v-model="editor.hours" :min="1" :max="24" controls-position="right" /></div>
          <div class="sync-fields">
            <label class="sync-field"><span>允许开始</span><input v-model="editor.start" class="sync-input" type="time" /></label>
            <label class="sync-field"><span>允许结束</span><input v-model="editor.end" class="sync-input" type="time" /></label>
          </div>
          <p class="sync-note">结束早于开始时表示跨夜时段。</p>
        </template>
        <div class="schedule-preview" :class="{ 'is-warn': scheduleIssue }">
          <small>调度预览</small>
          <strong>{{ scheduleIssue || scheduleText }}</strong>
          <span v-if="!scheduleIssue && editor.mode !== 'off'">{{ editor.enabled ? '保存后按此计划自动执行，业务日期取前一天。' : '流水线当前停用，启用后才会自动执行。' }}</span>
          <span v-else-if="!scheduleIssue">只能在列表中手动运行。</span>
        </div>
      </aside>
    </div>

    <template #footer>
      <span class="sync-note">{{ editor.steps.length }} 个步骤 · {{ scheduleIssue ? '调度待完善' : scheduleText }}</span>
      <div class="sync-actions">
        <button class="sync-btn" type="button" :disabled="busy" @click="dialog?.requestClose()">取消</button>
        <button class="sync-btn primary" type="submit" :disabled="busy">{{ busy ? '正在保存…' : '保存流水线' }}</button>
      </div>
    </template>
  </SyncDialog>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { SYNC_IDENT, syncApi, syncError, syncStatusTone, yesterday, type SyncPipeline, type SyncProcParam, type SyncProgram } from '@/api/sync'
import SyncDialog from './SyncDialog.vue'

interface DraftStep { uid: number; step_type: 'extract' | 'procedure'; program_id?: number; proc_db?: string; proc_name?: string; param_mode?: string; const_value?: string; params?: SyncProcParam[]; name: string; tables?: number }
interface Draft { id: number | null; name: string; description: string; enabled: boolean; mode: string; clock: string; weekdays: number[]; hours: number; start: string; end: string; steps: DraftStep[] }

const props = defineProps<{ create?: boolean }>()
const emit = defineEmits<{ ran: [id: number]; open: [tab: string, create?: boolean] }>()

const pipelines = ref<SyncPipeline[]>([])
const programs = ref<SyncProgram[]>([])
const loading = ref(true)
const error = ref('')
const query = ref('')
const pending = ref(0)
const dialog = ref<InstanceType<typeof SyncDialog> | null>(null)
const editor = ref<Draft | null>(null)
const snapshot = ref('')
const editorError = ref('')
const running = ref<SyncPipeline | null>(null)
const bizDate = ref(yesterday())
const busy = ref(false)
const adder = ref<'' | 'extract' | 'procedure'>('')
const programQuery = ref('')
const editing = ref(0)
const dragIndex = ref(-1)
const overIndex = ref(-1)
const databases = ref<string[]>([])
const procedures = ref<string[]>([])
const procLoading = ref(false)
const procError = ref('')
const proc = reactive({ db: '', name: '', params: [{ name: '', kind: 'biz_date', value: '' }] as SyncProcParam[] })
let uid = 0
let loadingDb = ''

const weekNames = ['一', '二', '三', '四', '五', '六', '日']
const modes = [
  { key: 'off', label: '不自动执行' },
  { key: 'daily', label: '每天' },
  { key: 'weekly', label: '每周' },
  { key: 'interval', label: '按间隔' },
]
const paramKinds = [
  { value: 'biz_date', label: '业务日期' },
  { value: 'today', label: '今天' },
  { value: 'yesterday', label: '昨天' },
  { value: 'const', label: '常量' },
  { value: 'expr', label: '表达式' },
]

const visible = computed(() => {
  const q = query.value.trim().toLowerCase()
  return q ? pipelines.value.filter(item => `${item.name} ${item.description || ''}`.toLowerCase().includes(q)) : pipelines.value
})
const enabledPrograms = computed(() => programs.value.filter(item => item.enabled))
const candidates = computed(() => {
  const q = programQuery.value.trim().toLowerCase()
  return enabledPrograms.value.filter(item => !q || item.name.toLowerCase().includes(q))
})
const dirty = computed(() => Boolean(editor.value) && JSON.stringify(editor.value) !== snapshot.value)

const scheduleIssue = computed(() => {
  const draft = editor.value
  if (!draft) return ''
  if (draft.mode === 'weekly' && !draft.weekdays.length) return '请至少选择一个执行日'
  if ((draft.mode === 'daily' || draft.mode === 'weekly') && !draft.clock) return '请填写执行时刻'
  if (draft.mode === 'interval') {
    if (!draft.hours || draft.hours < 1) return '间隔至少 1 小时'
    if (!draft.start || !draft.end) return '请填写允许执行的时段'
    if (draft.start === draft.end) return '允许开始和结束不能是同一时刻'
  }
  return ''
})
const scheduleText = computed(() => {
  const draft = editor.value
  if (!draft || draft.mode === 'off') return '不自动执行'
  if (draft.mode === 'daily') return `每天 ${draft.clock}`
  if (draft.mode === 'weekly') return `每${[...draft.weekdays].sort().map(day => `周${weekNames[day]}`).join('、')} ${draft.clock}`
  return `每 ${draft.hours} 小时（${draft.start}–${draft.end}）`
})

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
async function reload() {
  loading.value = true
  error.value = ''
  try { await load() } catch (err) { error.value = syncError(err, '流水线暂时无法加载') }
  finally { loading.value = false }
}

const suggest = (list: string[]) => (query: string, done: (items: Array<{ value: string }>) => void) => {
  const q = (query || '').trim().toLowerCase()
  done(list.filter(item => !q || item.toLowerCase().includes(q)).map(value => ({ value })))
}
const used = (id: number) => Boolean(editor.value?.steps.some(step => step.program_id === id))
function metaOf(step: DraftStep) {
  if (step.step_type === 'extract') return `${step.tables || 0} 张表`
  const params = step.params || []
  const label = params.length ? params.map(item => paramLabel(item)).join('，') : '无参数'
  return `${step.proc_db}.${step.proc_name} · ${label}`
}
function paramLabel(item: SyncProcParam) {
  if (item.kind === 'const') return item.value || '常量'
  if (item.kind === 'expr') return item.value || '表达式'
  return paramKinds.find(kind => kind.value === item.kind)?.label || item.kind
}
function stepIssue(step: DraftStep) {
  if (step.step_type === 'extract') {
    const program = programs.value.find(item => item.id === step.program_id)
    if (!program) return '抽取程序已不存在，请移除'
    if (!program.enabled) return '抽取程序已停用，请先启用或移除'
    return ''
  }
  const bad = (step.params || []).find(item => (item.kind === 'const' || item.kind === 'expr') && !(item.value || '').trim())
  if (bad) return bad.kind === 'expr' ? '请填写表达式' : '请填写常量值'
  return ''
}
function fillExpr(value: string) {
  const target = proc.params.find(item => item.kind === 'expr') || proc.params[proc.params.length - 1]
  if (!target) { proc.params.push({ name: '', kind: 'expr', value }); return }
  target.kind = 'expr'
  target.value = value
}

async function edit(id: number | null) {
  editorError.value = ''
  adder.value = ''
  editing.value = 0
  programQuery.value = ''
  try {
    if (!id) {
      editor.value = { id: null, name: '', description: '', enabled: true, mode: 'daily', clock: '02:10', weekdays: [0, 1, 2, 3, 4], hours: 4, start: '20:00', end: '06:00', steps: [] }
      adder.value = 'extract'
    } else {
      const item = await syncApi.pipeline(id)
      const schedule = item.schedule || {}
      editor.value = {
        id: item.id,
        name: item.name,
        description: item.description || '',
        enabled: Boolean(item.enabled),
        mode: item.schedule_mode || 'off',
        clock: clock(schedule),
        weekdays: Array.isArray(schedule.weekdays) ? [...schedule.weekdays as number[]] : [0, 1, 2, 3, 4],
        hours: Number(schedule.hours || 4),
        start: String(schedule.start || '20:00'),
        end: String(schedule.end || '06:00'),
        steps: (item.steps || []).map(step => step.step_type === 'extract'
          ? { uid: ++uid, step_type: 'extract', program_id: step.program_id || undefined, name: step.program_name || '抽取程序', tables: step.table_count || 0 }
          : { uid: ++uid, step_type: 'procedure', proc_db: step.proc_db || '', proc_name: step.proc_name || '', param_mode: step.param_mode || 'none', const_value: step.const_value || '', params: copyParams(step), name: step.display_name || step.proc_name || '存储过程' }),
      }
    }
    snapshot.value = JSON.stringify(editor.value)
  } catch (err) {
    ElMessage.error(syncError(err, '流水线暂时无法打开'))
  }
}

async function openAdder(kind: 'extract' | 'procedure') {
  adder.value = adder.value === kind ? '' : kind
  if (adder.value !== 'procedure') return
  if (!databases.value.length) {
    syncApi.databases().then(data => {
      databases.value = data.databases
      if (!proc.db && databases.value[0]) { proc.db = databases.value[0]; loadProcedures() }
    }).catch(() => { databases.value = [] })
  }
  if (!proc.db) {
    const connections = await syncApi.connections().catch(() => null)
    proc.db = proc.db || connections?.mysql?.service_name || ''
  }
  if (proc.db && !procedures.value.length && !procLoading.value) loadProcedures()
}

function pushStep(step: Omit<DraftStep, 'uid'>) {
  if (!editor.value) return false
  if (editor.value.steps.length >= 30) { editorError.value = '一条流水线最多 30 步'; return false }
  editor.value.steps.push({ ...step, uid: ++uid })
  editorError.value = ''
  return true
}
function addProgram(program: SyncProgram) {
  if (used(program.id)) return
  pushStep({ step_type: 'extract', program_id: program.id, name: program.name, tables: program.table_count || 0 })
}
async function loadProcedures() {
  const db = (proc.db || '').trim()
  procedures.value = []
  procError.value = ''
  if (!SYNC_IDENT.test(db)) return
  if (procLoading.value && loadingDb === db) return
  loadingDb = db
  procLoading.value = true
  try {
    const data = await syncApi.procedures(db)
    if (proc.db.trim() === db) procedures.value = data.procedures
  } catch (err) { procError.value = syncError(err, '没有读到存储过程') }
  finally { if (loadingDb === db) procLoading.value = false }
}
async function loadProcedureParams() {
  const db = (proc.db || '').trim()
  const name = (proc.name || '').trim()
  if (!SYNC_IDENT.test(db) || !SYNC_IDENT.test(name)) return
  try {
    const data = await syncApi.procedureParams(db, name)
    if (proc.name.trim() !== name) return
    if (!data.params.length) { proc.params = []; return }
    proc.params = data.params.filter(item => (item.mode || 'IN') !== 'OUT').map(item => ({
      name: item.name,
      kind: 'biz_date',
      value: '',
      data_type: item.data_type,
    }))
  } catch { /* 读不到参数时仍可手工添加 */ }
}
function copyParams(step: { params?: SyncProcParam[]; param_mode?: string | null; const_value?: string | null }) {
  if (step.params?.length) return step.params.map(item => ({ ...item }))
  if (step.param_mode === 'biz_date') return [{ name: '', kind: 'biz_date' as const, value: '' }]
  if (step.param_mode === 'const') return [{ name: '', kind: 'const' as const, value: step.const_value || '' }]
  return []
}
function addProcedure() {
  const db = (proc.db || '').trim()
  const name = (proc.name || '').trim()
  if (!SYNC_IDENT.test(db)) { editorError.value = '请选择有效的过程所在库'; return }
  if (!SYNC_IDENT.test(name)) { editorError.value = '请选择或输入有效的存储过程名称'; return }
  const bad = proc.params.find(item => (item.kind === 'const' || item.kind === 'expr') && !(item.value || '').trim())
  if (bad) { editorError.value = bad.kind === 'expr' ? '请填写表达式' : '请填写常量值'; return }
  if (pushStep({ step_type: 'procedure', proc_db: db, proc_name: name, param_mode: 'params', params: proc.params.map(item => ({ ...item, value: (item.value || '').trim() })), name })) {
    proc.name = ''
    proc.params = [{ name: '', kind: 'biz_date', value: '' }]
    adder.value = ''
  }
}
function move(from: number, to: number) {
  const list = editor.value?.steps
  if (!list || from < 0 || to < 0 || from === to) return
  const [item] = list.splice(from, 1)
  list.splice(to, 0, item)
}
function drop(index: number) {
  move(dragIndex.value, index)
  dragIndex.value = -1
  overIndex.value = -1
}
function toggleDay(day: number) {
  if (!editor.value) return
  const days = editor.value.weekdays
  editor.value.weekdays = days.includes(day) ? days.filter(item => item !== day) : [...days, day].sort()
}
async function goPrograms() {
  if (dirty.value) {
    try { await ElMessageBox.confirm('离开会丢失当前未保存的修改，继续前往抽取程序吗？', '前往抽取程序', { confirmButtonText: '前往', cancelButtonText: '留下' }) }
    catch { return }
  }
  editor.value = null
  emit('open', 'programs', true)
}

async function save() {
  const draft = editor.value
  if (!draft || busy.value) return
  const name = draft.name.trim()
  if (!name) { editorError.value = '请填写流水线名称'; return }
  if (pipelines.value.some(item => item.name === name && item.id !== draft.id)) { editorError.value = '已有同名流水线，换一个名称再保存'; return }
  if (!draft.steps.length) { editorError.value = '至少保留一个步骤'; return }
  const bad = draft.steps.find(step => stepIssue(step))
  if (bad) { editorError.value = `${bad.name}：${stepIssue(bad)}`; return }
  if (scheduleIssue.value) { editorError.value = scheduleIssue.value; return }
  const [hour, minute] = draft.clock.split(':').map(Number)
  const schedule = draft.mode === 'weekly'
    ? { weekdays: [...draft.weekdays].sort() }
    : draft.mode === 'interval'
      ? { hours: draft.hours, start: draft.start, end: draft.end }
      : {}
  const body = draft.mode === 'daily' || draft.mode === 'weekly' ? { ...schedule, hour, minute } : schedule
  busy.value = true
  editorError.value = ''
  try {
    await syncApi.savePipeline(draft.id, {
      name,
      description: draft.description.trim(),
      enabled: draft.enabled,
      schedule_mode: draft.mode,
      schedule: body,
      steps: draft.steps.map(step => step.step_type === 'extract'
        ? { step_type: 'extract', program_id: step.program_id }
        : { step_type: 'procedure', proc_db: step.proc_db, proc_name: step.proc_name, param_mode: 'params', params: step.params || [], display_name: step.name.trim() || step.proc_name }),
    })
    ElMessage.success('流水线已保存')
    editor.value = null
    await load()
  } catch (err) {
    editorError.value = syncError(err, '保存没有完成')
  } finally { busy.value = false }
}

async function toggle(item: SyncPipeline) {
  pending.value = item.id
  try {
    await syncApi.enablePipeline(item.id, !item.enabled)
    ElMessage.success(item.enabled ? '已停用' : '已启用')
    await load()
  } catch (err) { ElMessage.error(syncError(err, '状态没有更新')) }
  finally { pending.value = 0 }
}
function run(item: SyncPipeline) { running.value = item; bizDate.value = yesterday() }
async function confirmRun() {
  if (!running.value || busy.value) return
  busy.value = true
  try {
    const result = await syncApi.runPipeline(running.value.id, bizDate.value)
    running.value = null
    emit('ran', result.id)
  } catch (err) { ElMessage.error(syncError(err, '没有开始运行')) }
  finally { busy.value = false }
}
async function copy(id: number) {
  try { await syncApi.copyPipeline(id); ElMessage.success('已复制为停用副本'); await load() }
  catch (err) { ElMessage.error(syncError(err, '没有复制')) }
}
async function remove(item: SyncPipeline) {
  try { await ElMessageBox.confirm(`删除流水线「${item.name}」？已产生的运行记录仍会保留。`, '删除确认', { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' }) }
  catch { return }
  try { await syncApi.deletePipeline(item.id); ElMessage.success('已删除'); await load() }
  catch (err) { ElMessage.error(syncError(err, '没有删除')) }
}

onMounted(async () => {
  await reload()
  if (props.create && !error.value) edit(null)
})
</script>
