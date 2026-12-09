<template>
  <article class="ui-card sync-card">
    <header class="sync-head">
      <div><h2>抽取程序</h2><p class="sync-note">一次程序可以把多张 Oracle 表落到本地库。全量覆盖会重建目标表，增量合并按主键和水位列追加。</p></div>
      <button class="sync-btn primary" type="button" @click="edit(null)">新建抽取程序</button>
    </header>
    <p v-if="error" class="sync-result">{{ error }}</p>
    <table v-if="programs.length" class="sync-table">
      <thead><tr><th>名称</th><th>表</th><th>方式</th><th>被流水线使用</th><th>最近运行</th><th>状态</th><th>操作</th></tr></thead>
      <tbody>
        <tr v-for="item in programs" :key="item.id" @click="edit(item.id)">
          <td><strong>{{ item.name }}</strong><small class="sync-note">{{ item.description }}</small></td>
          <td>{{ item.table_count }} 张</td>
          <td>{{ item.mode_label }}</td>
          <td>{{ item.used_by?.join('、') || '—' }}</td>
          <td>{{ item.last_run }}</td>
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
    <p v-else class="sync-empty ui-muted">还没有抽取程序。</p>
  </article>

  <div v-if="running" class="sync-mask" @click.self="running = null">
    <form class="sync-dialog" style="width:min(420px,100%)" @submit.prevent="confirmRun">
      <header><h2>运行 {{ running.name }}</h2><button class="sync-btn" type="button" @click="running = null">关闭</button></header>
      <div class="body"><label class="field">业务日期<input v-model="bizDate" type="date" required /></label><p class="sync-note">默认取昨天。已停用的程序不能运行。</p></div>
      <footer><button class="sync-btn primary" :disabled="busy">开始运行</button></footer>
    </form>
  </div>

  <div v-if="editor" class="sync-mask">
    <form class="sync-dialog" @submit.prevent="save">
      <header>
        <h2>{{ editor.id ? '编辑抽取程序' : '新建抽取程序' }}</h2>
        <div class="sync-actions"><span class="ui-status">第 {{ step }} / 2 步</span><button class="sync-btn" type="button" @click="editor = null">关闭</button></div>
      </header>
      <div class="body">
        <template v-if="step === 1">
          <div class="sync-grid">
            <label class="field">名称<input v-model="editor.name" maxlength="50" required /></label>
            <label class="field">说明<input v-model="editor.description" /></label>
          </div>
          <label class="field"><span><input v-model="editor.enabled" type="checkbox" /> 保存后启用</span></label>
          <div class="pick-layout">
            <div>
              <div class="sync-toolbar">
                <el-select v-model="schema" @change="loadTables" filterable style="width:100%"><el-option label="选择 Schema" value="" /><el-option v-for="item in schemas" :key="item" :label="item" :value="item" /></el-select>
                <input v-model="tableQuery" class="sync-search" placeholder="筛选表名" />
              </div>
              <div class="pick-list">
                <button v-for="name in filteredTables" :key="name" type="button" @click="addTable(name)"><span>{{ name }}</span><em>加入</em></button>
                <p v-if="schema && !filteredTables.length" class="sync-note">没有匹配的表。</p>
              </div>
            </div>
            <div class="pick-list">
              <div v-for="(item, index) in editor.tables" :key="`${item.schema}.${item.name}`" class="step-row">
                <span>{{ index + 1 }}. {{ item.schema }}.{{ item.name }}</span>
                <span class="sync-actions">
                  <button type="button" :disabled="index === 0" @click="move(index, -1)">上移</button>
                  <button type="button" :disabled="index === editor.tables.length - 1" @click="move(index, 1)">下移</button>
                  <button class="danger" type="button" @click="editor.tables.splice(index, 1)">移除</button>
                </span>
              </div>
              <p v-if="!editor.tables.length" class="sync-note">从左侧选取要落地的表。</p>
            </div>
          </div>
        </template>
        <template v-else>
          <article v-for="item in editor.tables" :key="`${item.schema}.${item.name}`" class="map-card">
            <strong>{{ item.schema }}.{{ item.name }}</strong>
            <div class="sync-grid">
              <label class="field">目标库<input v-model="item.target_db" /></label>
              <label class="field">目标表名<input v-model="item.target_table" /></label>
              <label class="field">装载方式
                <el-select v-model="item.mode" filterable style="width:100%"><el-option label="全量覆盖" value="全量覆盖" /><el-option label="增量合并" value="增量合并" /></el-select>
              </label>
              <label v-if="item.mode === '增量合并'" class="field">主键
                <el-select v-model="item.pk" filterable style="width:100%"><el-option v-for="column in usable(item)" :key="column.name" :label="column.name" :value="column.name" /></el-select>
              </label>
              <label v-if="item.mode === '增量合并'" class="field">水位列
                <el-select v-model="item.watermark" filterable style="width:100%"><el-option v-for="column in usable(item)" :key="column.name" :label="column.name" :value="column.name" /></el-select>
              </label>
            </div>
            <table>
              <thead><tr><th>抽取</th><th>源字段</th><th>Oracle</th><th>MySQL，首次建表时生效</th></tr></thead>
              <tbody>
                <tr v-for="column in item.columns || []" :key="column.name">
                  <td><input v-model="column.selected" type="checkbox" :disabled="!column.supported || locked(item, column.name)" /></td>
                  <td>{{ column.name }}</td>
                  <td>{{ column.oracle_label || column.oracle_type }}</td>
                  <td>
                    <input v-model="column.mysql_type" :disabled="!column.supported" />
                    <small v-if="column.warning" class="sync-note">{{ column.warning }}</small>
                  </td>
                </tr>
              </tbody>
            </table>
          </article>
          <p class="sync-note">超过单行长度限制时，默认改为 TEXT。这里修改的类型只在目标表还不存在、第一次建表时使用。</p>
        </template>
        <p v-if="editorError" class="sync-result">{{ editorError }}</p>
      </div>
      <footer>
        <button v-if="step === 2" class="sync-btn" type="button" @click="step = 1">上一步</button>
        <span v-else></span>
        <button v-if="step === 1" class="sync-btn primary" type="button" :disabled="busy" @click="next">下一步</button>
        <button v-else class="sync-btn primary" :disabled="busy">保存抽取程序</button>
      </footer>
    </form>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { syncApi, yesterday, type SyncColumn, type SyncProgram } from '@/api/sync'

interface DraftTable {
  schema: string
  name: string
  target_db: string
  target_table: string
  mode: '全量覆盖' | '增量合并'
  pk: string
  watermark: string
  columns: SyncColumn[] | null
}
interface Draft { id: number | null; name: string; description: string; enabled: boolean; tables: DraftTable[] }

const emit = defineEmits<{ ran: [id: number] }>()
const programs = ref<SyncProgram[]>([])
const error = ref('')
const editor = ref<Draft | null>(null)
const editorError = ref('')
const step = ref(1)
const schemas = ref<string[]>([])
const tables = ref<string[]>([])
const schema = ref('')
const tableQuery = ref('')
const defaultDb = ref('sj_stg')
const running = ref<SyncProgram | null>(null)
const bizDate = ref(yesterday())
const busy = ref(false)
const filteredTables = computed(() => tables.value.filter(name => name.toLowerCase().includes(tableQuery.value.trim().toLowerCase())))

async function load() {
  const [list, connections] = await Promise.all([syncApi.programs(), syncApi.connections()])
  programs.value = list.programs
  defaultDb.value = connections.mysql?.service_name || 'sj_stg'
}

function usable(item: DraftTable) { return (item.columns || []).filter(column => column.supported) }
function locked(item: DraftTable, name: string) { return item.mode === '增量合并' && (name === item.pk || name === item.watermark) }

async function edit(id: number | null) {
  editorError.value = ''
  step.value = 1
  schema.value = ''
  tables.value = []
  if (!id) {
    editor.value = { id: null, name: '', description: '', enabled: true, tables: [] }
  } else {
    const program = await syncApi.program(id)
    editor.value = {
      id: program.id,
      name: program.name,
      description: program.description || '',
      enabled: Boolean(program.enabled),
      tables: (program.tables || []).map(table => ({
        schema: table.source_schema,
        name: table.source_table,
        target_db: table.target_db,
        target_table: table.target_table,
        mode: table.mode === 'incremental' ? '增量合并' : '全量覆盖',
        pk: table.pk_columns?.[0] || '',
        watermark: table.watermark_column || '',
        columns: table.columns || [],
      })),
    }
  }
  try { schemas.value = (await syncApi.schemas()).schemas } catch (err) { editorError.value = err instanceof Error ? err.message : '暂时读不到 Oracle Schema' }
}

async function loadTables() {
  if (!schema.value) { tables.value = []; return }
  try { tables.value = (await syncApi.tables(schema.value)).tables } catch (err) { editorError.value = err instanceof Error ? err.message : '暂时读不到表' }
}

function addTable(name: string) {
  if (!editor.value || editor.value.tables.some(item => item.schema === schema.value && item.name === name)) return
  editor.value.tables.push({ schema: schema.value, name, target_db: defaultDb.value, target_table: `stg_${name.toLowerCase()}`, mode: '全量覆盖', pk: '', watermark: '', columns: null })
}
function move(index: number, offset: number) {
  const list = editor.value?.tables
  if (!list) return
  const next = index + offset
  ;[list[index], list[next]] = [list[next], list[index]]
}

async function ensureColumns(item: DraftTable) {
  if (item.columns) return
  const data = await syncApi.columns(item.schema, item.name)
  item.columns = data.columns
  item.pk = item.pk || data.primary_key[0] || data.columns.find(column => column.supported)?.name || ''
  item.watermark = item.watermark || data.columns.find(column => /DATE|TIME/i.test(column.oracle_type || ''))?.name || ''
}

async function next() {
  if (!editor.value?.name.trim()) { editorError.value = '请填写程序名称'; return }
  if (!editor.value.tables.length) { editorError.value = '至少选择一张表'; return }
  editorError.value = ''
  busy.value = true
  try {
    for (const item of editor.value.tables) await ensureColumns(item)
    step.value = 2
  } catch (err) {
    editorError.value = err instanceof Error ? err.message : '字段没有读取完成'
  } finally { busy.value = false }
}

async function save() {
  if (!editor.value) return
  busy.value = true
  editorError.value = ''
  try {
    for (const item of editor.value.tables) {
      if (item.mode === '增量合并') {
        for (const column of item.columns || []) if (column.name === item.pk || column.name === item.watermark) column.selected = true
      }
    }
    const saved = await syncApi.saveProgram(editor.value.id, {
      name: editor.value.name.trim(),
      description: editor.value.description.trim(),
      enabled: editor.value.enabled,
      tables: editor.value.tables.map(item => ({
        source_schema: item.schema,
        source_table: item.name,
        target_db: item.target_db,
        target_table: item.target_table,
        mode: item.mode,
        pk_columns: item.mode === '增量合并' && item.pk ? [item.pk] : [],
        watermark_column: item.mode === '增量合并' ? item.watermark : '',
        columns: item.columns,
      })),
    })
    ElMessage.success('抽取程序已保存')
    editor.value = null
    await load()
    return saved
  } catch (err) {
    editorError.value = err instanceof Error ? err.message : '保存没有完成'
  } finally { busy.value = false }
}

async function toggle(item: SyncProgram) {
  await syncApi.enableProgram(item.id, !item.enabled)
  await load()
}
function run(item: SyncProgram) { running.value = item; bizDate.value = yesterday() }
async function confirmRun() {
  if (!running.value) return
  busy.value = true
  try {
    const result = await syncApi.runProgram(running.value.id, bizDate.value)
    running.value = null
    emit('ran', result.id)
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '没有开始运行')
  } finally { busy.value = false }
}
async function copy(id: number) { await syncApi.copyProgram(id); ElMessage.success('已复制'); await load() }
async function remove(item: SyncProgram) {
  try { await ElMessageBox.confirm(`删除抽取程序「${item.name}」？被流水线引用时不能删除。`, '删除确认') }
  catch { return }
  try { await syncApi.deleteProgram(item.id); await load() }
  catch (err) { ElMessage.error(err instanceof Error ? err.message : '没有删除') }
}

onMounted(() => load().catch(err => { error.value = err instanceof Error ? err.message : '抽取程序暂时无法加载' }))
</script>
