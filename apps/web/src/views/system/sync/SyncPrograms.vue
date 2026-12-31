<template>
  <article class="ui-card sync-card">
    <header class="sync-head">
      <div>
        <h2>抽取程序</h2>
        <p class="sync-note">一个程序可以把多张 Oracle 表或查询结果落到本地库。全量覆盖会清空并重写目标表，增量合并按主键和水位列更新。</p>
      </div>
      <button class="sync-btn primary" type="button" @click="edit(null)">新建抽取程序</button>
    </header>
    <div v-if="error" class="sync-alert is-danger">
      <span>{{ error }}</span><button class="sync-link" type="button" @click="reload">重试</button>
    </div>
    <div v-if="programs.length" class="sync-toolbar sync-filter">
      <input v-model="query" class="sync-input sync-search" type="search" placeholder="搜索程序名称或说明" aria-label="搜索抽取程序" />
      <div class="sync-seg" role="group" aria-label="按状态筛选">
        <button v-for="item in filters" :key="item.key" type="button" :class="{ active: filter === item.key }" @click="filter = item.key">{{ item.label }}</button>
      </div>
      <span class="sync-note sync-count">{{ visible.length }} / {{ programs.length }} 个</span>
    </div>
    <p v-if="loading" class="sync-empty">正在加载抽取程序…</p>
    <div v-else-if="visible.length" class="sync-table-wrap">
      <table class="sync-table">
        <thead><tr><th>名称</th><th>表</th><th>方式</th><th>被流水线使用</th><th>最近运行</th><th>启用</th><th class="is-right">操作</th></tr></thead>
        <tbody>
          <tr v-for="item in visible" :key="item.id" class="is-clickable" tabindex="0" @click="edit(item.id)" @keydown.enter.self="edit(item.id)">
            <td class="sync-name"><strong>{{ item.name }}</strong><small v-if="item.description" class="sync-note">{{ item.description }}</small></td>
            <td>{{ item.table_count }} 张</td>
            <td><span class="sync-tag">{{ item.mode_label }}</span></td>
            <td>{{ item.used_by?.join('、') || '—' }}</td>
            <td><span v-if="item.last_status && item.last_status !== '从未运行'" class="ui-status" :class="syncStatusTone(item.last_status)">{{ item.last_run }}</span><span v-else class="sync-note">从未运行</span></td>
            <td @click.stop><el-switch :model-value="Boolean(item.enabled)" :loading="pending === item.id" :aria-label="`启用 ${item.name}`" @change="toggle(item)" /></td>
            <td class="is-right" @click.stop>
              <div class="sync-row-actions">
                <button class="sync-btn" type="button" :disabled="!item.enabled" :title="item.enabled ? '' : '启用后才能运行'" @click="run(item)">运行</button>
                <button class="sync-btn" type="button" @click="edit(item.id)">编辑</button>
                <el-dropdown trigger="click" @command="(cmd: string) => cmd === 'copy' ? copy(item.id) : remove(item)">
                  <button class="sync-btn" type="button" aria-label="更多操作">更多</button>
                  <template #dropdown>
                    <el-dropdown-menu>
                      <el-dropdown-item command="copy">复制</el-dropdown-item>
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
    <div v-else-if="programs.length" class="sync-empty">没有符合条件的抽取程序。</div>
    <div v-else-if="!error" class="sync-empty">
      <strong>还没有抽取程序</strong>
      <span>选择 Oracle 源表或编写查询，配置落地方式后可以单独运行或加入流水线。</span>
      <button class="sync-btn primary" type="button" @click="edit(null)">新建抽取程序</button>
    </div>
  </article>

  <SyncDialog v-if="running" size="small" :title="`运行 ${running.name}`" subtitle="手动运行会立即开始抽取。" :busy="busy" @close="running = null" @submit="confirmRun">
    <label class="sync-field"><span>业务日期</span><input v-model="bizDate" class="sync-input" type="date" data-autofocus /></label>
    <p class="sync-note">默认取昨天。{{ running.mode_label === '增量' ? '增量合并会按已记录的水位继续。' : '全量覆盖的目标表会先清空再写入。' }}</p>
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
    :title="editor.id ? '编辑抽取程序' : '新建抽取程序'"
    subtitle="先选择要抽取的 Oracle 表或编写查询，再确认落地位置和字段。"
    :error="editorError"
    :dirty="dirty"
    :busy="busy"
    @close="editor = null"
    @submit="step === 1 ? next() : save()"
  >
    <template #steps>
      <ol class="sync-steps">
        <li :class="{ active: step === 1, done: step > 1 }"><button type="button" @click="goStep(1)"><b>1</b>选择来源</button></li>
        <li :class="{ active: step === 2 }"><button type="button" :disabled="busy" @click="goStep(2)"><b>2</b>落地与字段</button></li>
      </ol>
    </template>

    <template v-if="step === 1">
      <div class="sync-fields three">
        <label class="sync-field"><span>程序名称 <i>*</i></span><input v-model="editor.name" class="sync-input" maxlength="50" placeholder="例如：店铺维表同步" data-autofocus /></label>
        <label class="sync-field"><span>说明</span><input v-model="editor.description" class="sync-input" placeholder="可选，写清用途" /></label>
        <div class="sync-field"><span>状态</span><label class="sync-switch"><el-switch v-model="editor.enabled" />{{ editor.enabled ? '保存后启用' : '保存为停用' }}</label></div>
      </div>

      <div class="pick-layout">
        <section class="pick-panel">
          <header><h3>Oracle 源表</h3><span class="sync-note">{{ schema ? `${filteredTables.length} 张` : '' }}</span></header>
          <div v-if="schemaError" class="sync-alert is-warn">
            <span>{{ schemaError }}</span>
            <span class="sync-actions">
              <button class="sync-link" type="button" @click="loadSchemas">重试</button>
              <button class="sync-link" type="button" @click="openConnections">去更新连接</button>
            </span>
          </div>
          <div class="pick-tools">
            <el-select v-model="schema" filterable placeholder="选择 Schema" :loading="schemaLoading" loading-text="正在读取 Schema" no-data-text="没有可用的 Schema" :disabled="Boolean(schemaError)" @change="loadTables">
              <el-option v-for="item in schemas" :key="item" :label="item" :value="item" />
            </el-select>
            <input v-model="tableQuery" class="sync-input" type="search" placeholder="筛选表名" aria-label="筛选表名" :disabled="!schema" />
          </div>
          <div class="pick-list">
            <p v-if="tableLoading" class="pick-hint">正在读取表…</p>
            <p v-else-if="tableError" class="pick-hint is-danger">{{ tableError }} <button class="sync-link" type="button" @click="loadTables">重试</button></p>
            <p v-else-if="!schema" class="pick-hint">先选择一个 Schema，再从表清单里添加。</p>
            <p v-else-if="!filteredTables.length" class="pick-hint">没有匹配的表。</p>
            <template v-else>
              <button v-for="name in shownTables" :key="name" class="pick-item" :class="{ picked: isPicked(name) }" type="button" @click="togglePick(name)">
                <span class="sync-mono">{{ name }}</span><em>{{ isPicked(name) ? '已加入' : '加入' }}</em>
              </button>
              <p v-if="filteredTables.length > shownTables.length" class="pick-hint">只显示前 {{ shownTables.length }} 张，输入表名继续筛选。</p>
            </template>
          </div>
          <footer v-if="addable.length && tableQuery.trim()">
            <button class="sync-link" type="button" @click="addAll">加入筛选出的 {{ addable.length }} 张表</button>
          </footer>
        </section>

        <section class="pick-panel">
          <header><h3>已选来源</h3><span class="sync-note">{{ editor.tables.length }} / 50 · 按顺序抽取</span></header>
          <ol class="pick-list">
            <li v-if="!editor.tables.length" class="pick-hint">从左侧加入要落地的表，或在下方加入查询。</li>
            <li v-for="(item, index) in editor.tables" :key="keyOf(item)" class="picked-row">
              <b class="sync-seq">{{ index + 1 }}</b>
              <span class="sync-name"><strong class="sync-mono">{{ item.kind === 'query' ? item.name : item.name }}</strong><small class="sync-note">{{ item.kind === 'query' ? '查询' : item.schema }} → {{ item.target_db }}.{{ item.target_table }}</small></span>
              <span class="sync-row-actions">
                <button class="sync-icon" type="button" :disabled="index === 0" aria-label="上移" title="上移" @click="move(index, -1)">↑</button>
                <button class="sync-icon" type="button" :disabled="index === editor.tables.length - 1" aria-label="下移" title="下移" @click="move(index, 1)">↓</button>
                <button class="sync-icon danger" type="button" aria-label="移除" title="移除" @click="editor.tables.splice(index, 1)">×</button>
              </span>
            </li>
          </ol>
        </section>
      </div>
      <div class="query-box">
        <label class="sync-field"><span>或编写查询后落地</span>
          <textarea v-model="querySql" class="sync-input sync-area" rows="4" placeholder="只允许 SELECT / WITH 查询，例如：SELECT shop_id, biz_date FROM sales WHERE biz_date >= DATE '2026-01-01'" />
        </label>
        <button class="sync-btn" type="button" @click="addQuery">加入这条查询</button>
      </div>
    </template>

    <div v-else-if="active" class="map-layout">
      <aside class="map-nav">
        <div class="sync-field">
          <span>统一目标库</span>
          <div class="sync-inline">
            <el-autocomplete v-model="bulkDb" :fetch-suggestions="suggestDb" placeholder="选择目标库" aria-label="统一目标库" />
            <button class="sync-btn" type="button" :disabled="!bulkDb" @click="applyDb">应用</button>
          </div>
        </div>
        <button v-for="(item, index) in editor.tables" :key="keyOf(item)" class="map-nav__item" :class="{ active: index === activeIndex, invalid: issueOf(item) }" type="button" @click="selectTable(index)">
          <strong class="sync-mono">{{ item.kind === 'query' ? item.name : item.name }}</strong>
          <small>{{ item.kind === 'query' ? '查询' : '表' }} · {{ item.mode }} · {{ selectedCount(item) }}/{{ item.columns?.length || 0 }} 列</small>
          <small v-if="issueOf(item)" class="is-danger">{{ issueOf(item) }}</small>
        </button>
      </aside>

      <section class="map-card">
        <header class="map-card__head">
          <div><h3 class="sync-mono">{{ active.kind === 'query' ? active.name : `${active.schema}.${active.name}` }}</h3><p class="sync-note">落地到 {{ active.target_db || '?' }}.{{ active.target_table || '?' }}{{ active.landingExists ? ' · 目标表已存在，已按同名字段匹配' : '' }}</p></div>
          <button class="sync-btn" type="button" :disabled="refreshing" @click="refreshColumns(active)">{{ refreshing ? '正在刷新…' : '刷新源字段' }}</button>
        </header>
        <label v-if="active.kind === 'query'" class="sync-field"><span>查询语句 <i>*</i></span>
          <textarea v-model="active.sql" class="sync-input sync-area" rows="5" />
        </label>
        <div class="sync-fields three">
          <div class="sync-field"><span>目标库 <i>*</i></span>
            <el-autocomplete v-model="active.target_db" :fetch-suggestions="suggestDb" placeholder="选择或输入目标库" aria-label="目标库" @change="matchLanding(active)" @select="matchLanding(active)" />
          </div>
          <label class="sync-field"><span>目标表名 <i>*</i></span><input v-model.trim="active.target_table" class="sync-input sync-mono" @change="matchLanding(active)" /></label>
          <div class="sync-field"><span>装载方式</span>
            <div class="sync-seg fill">
              <button v-for="mode in modes" :key="mode" type="button" :class="{ active: active.mode === mode }" @click="setMode(active, mode)">{{ mode }}</button>
            </div>
          </div>
          <template v-if="active.mode === '增量合并'">
            <div class="sync-field span-2"><span>主键 <i>*</i></span>
              <el-select v-model="active.pk" multiple filterable placeholder="选择一个或多个主键字段" @change="lockColumns(active)">
                <el-option v-for="column in usable(active)" :key="column.name" :label="column.name" :value="column.name" />
              </el-select>
            </div>
            <div class="sync-field"><span>水位列 <i>*</i></span>
              <el-select v-model="active.watermark" filterable placeholder="选择水位列" @change="lockColumns(active)">
                <el-option v-for="column in usable(active)" :key="column.name" :label="column.name" :value="column.name" />
              </el-select>
            </div>
          </template>
        </div>
        <p class="sync-note">{{ active.mode === '增量合并' ? '只读取水位列大于上次记录的行，并按主键写入或更新。' : '每次先清空目标表，再写入源表全部数据。' }}</p>

        <div class="sync-toolbar">
          <input v-model="columnQuery" class="sync-input sync-search" type="search" placeholder="筛选字段" aria-label="筛选字段" />
          <button class="sync-btn" type="button" @click="selectAll(active, true)">全选</button>
          <button class="sync-btn" type="button" @click="selectAll(active, false)">全不选</button>
          <span class="sync-note sync-count">已选 {{ selectedCount(active) }} / {{ active.columns?.length || 0 }} 列</span>
        </div>
        <div class="map-table-wrap">
          <table class="map-table">
            <thead><tr><th>抽取</th><th>源字段</th><th>Oracle 类型</th><th>MySQL 类型</th><th>目标表字段</th></tr></thead>
            <tbody>
              <tr v-for="column in shownColumns" :key="column.name" :class="{ off: !column.selected }">
                <td><input v-model="column.selected" type="checkbox" :aria-label="`抽取 ${column.name}`" :disabled="!column.supported || locked(active, column.name)" /></td>
                <td class="sync-mono">{{ column.name }}
                  <span v-if="active.mode === '增量合并' && active.pk.includes(column.name)" class="sync-tag">主键</span>
                  <span v-if="active.mode === '增量合并' && active.watermark === column.name" class="sync-tag">水位</span>
                </td>
                <td class="sync-mono">{{ column.oracle_label || column.oracle_type }}</td>
                <td>
                  <input v-model="column.mysql_type" class="sync-input sync-mono" :class="{ invalid: badType(column, active) }" :disabled="!column.supported || Boolean(active.landingExists)" :aria-label="`${column.name} 的 MySQL 类型`" />
                  <small v-if="badType(column, active)" class="is-danger">不支持这个 MySQL 类型</small>
                  <small v-else-if="column.warning" class="is-warn">{{ column.warning }}</small>
                </td>
                <td class="sync-mono">{{ column.target_name || (active.landingExists ? '未匹配' : '新建') }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p class="sync-note">目标表不存在时，按下面的 MySQL 类型建表。目标表已存在时，沿用现有字段并按同名自动匹配。未声明精度的 NUMBER 会落到 DECIMAL(38,10)，避免小数被收成整数。</p>
      </section>
    </div>

    <template #footer>
      <span class="sync-note">已选 {{ editor.tables.length }} 张表</span>
      <div class="sync-actions">
        <button class="sync-btn" type="button" :disabled="busy" @click="dialog?.requestClose()">取消</button>
        <button v-if="step === 2" class="sync-btn" type="button" :disabled="busy" @click="goStep(1)">上一步</button>
        <button v-if="step === 1" class="sync-btn primary" type="submit" :disabled="busy">{{ busy ? '正在读取字段…' : '下一步' }}</button>
        <button v-else class="sync-btn primary" type="submit" :disabled="busy">{{ busy ? '正在保存…' : '保存抽取程序' }}</button>
      </div>
    </template>
  </SyncDialog>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { SYNC_IDENT, SYNC_MYSQL_TYPE, syncApi, syncError, syncStatusTone, yesterday, type SyncColumn, type SyncProgram } from '@/api/sync'
import SyncDialog from './SyncDialog.vue'

type Mode = '全量覆盖' | '增量合并'
interface DraftColumn extends SyncColumn { target_name?: string }
interface DraftTable {
  kind: 'table' | 'query'
  schema: string
  name: string
  sql: string
  target_db: string
  target_table: string
  mode: Mode
  pk: string[]
  watermark: string
  columns: DraftColumn[] | null
  landingExists?: boolean
}
interface Draft { id: number | null; name: string; description: string; enabled: boolean; tables: DraftTable[] }

const props = defineProps<{ create?: boolean }>()
const emit = defineEmits<{ ran: [id: number]; open: [tab: string] }>()
const modes: Mode[] = ['全量覆盖', '增量合并']
const filters = [{ key: 'all', label: '全部' }, { key: 'on', label: '已启用' }, { key: 'off', label: '已停用' }]

const programs = ref<SyncProgram[]>([])
const loading = ref(true)
const error = ref('')
const query = ref('')
const filter = ref('all')
const pending = ref(0)
const dialog = ref<InstanceType<typeof SyncDialog> | null>(null)
const editor = ref<Draft | null>(null)
const snapshot = ref('')
const editorError = ref('')
const step = ref(1)
const schemas = ref<string[]>([])
const schemaLoading = ref(false)
const schemaError = ref('')
const tables = ref<string[]>([])
const tableLoading = ref(false)
const tableError = ref('')
const schema = ref('')
const tableQuery = ref('')
const querySql = ref('')
const databases = ref<string[]>([])
const defaultDb = ref('sj_stg')
const bulkDb = ref('')
const activeIndex = ref(0)
const columnQuery = ref('')
const refreshing = ref(false)
const running = ref<SyncProgram | null>(null)
const bizDate = ref(yesterday())
const busy = ref(false)

const visible = computed(() => {
  const q = query.value.trim().toLowerCase()
  return programs.value.filter(item =>
    (filter.value === 'all' || Boolean(item.enabled) === (filter.value === 'on'))
    && (!q || `${item.name} ${item.description || ''}`.toLowerCase().includes(q)))
})
const dirty = computed(() => Boolean(editor.value) && JSON.stringify(editor.value) !== snapshot.value)
const filteredTables = computed(() => {
  const q = tableQuery.value.trim().toLowerCase()
  return q ? tables.value.filter(name => name.toLowerCase().includes(q)) : tables.value
})
const shownTables = computed(() => filteredTables.value.slice(0, 300))
const addable = computed(() => filteredTables.value.filter(name => !isPicked(name)))
const active = computed(() => editor.value?.tables[activeIndex.value] || editor.value?.tables[0] || null)
const shownColumns = computed(() => {
  const q = columnQuery.value.trim().toLowerCase()
  const list = active.value?.columns || []
  return q ? list.filter(column => column.name.toLowerCase().includes(q)) : list
})

watch(() => editor.value?.name, () => { if (editorError.value === '请填写程序名称') editorError.value = '' })
watch(() => editor.value?.tables.length, () => { if (editorError.value === '至少选择一张表') editorError.value = '' })

async function load() {
  const [list, connections] = await Promise.all([syncApi.programs(), syncApi.connections()])
  programs.value = list.programs
  defaultDb.value = connections.mysql?.service_name || 'sj_stg'
}
async function reload() {
  loading.value = true
  error.value = ''
  try { await load() } catch (err) { error.value = syncError(err, '抽取程序暂时无法加载') }
  finally { loading.value = false }
}

function suggestDb(query: string, done: (items: Array<{ value: string }>) => void) {
  const q = (query || '').trim().toLowerCase()
  const list = databases.value.filter(db => !q || db.toLowerCase().includes(q))
  done((list.length ? list : databases.value).map(value => ({ value })))
}
const keyOf = (item: DraftTable) => item.kind === 'query' ? `query:${item.name}` : `${item.schema}.${item.name}`
const usable = (item: DraftTable) => (item.columns || []).filter(column => column.supported)
const selectedCount = (item: DraftTable) => (item.columns || []).filter(column => column.selected).length
const locked = (item: DraftTable, name: string) => item.mode === '增量合并' && (item.pk.includes(name) || name === item.watermark)
const badType = (column: SyncColumn, item?: DraftTable | null) => {
  if (item?.landingExists) return false
  const value = (column.mysql_type || '').trim().toUpperCase().replace(/\s/g, '')
  return Boolean(column.supported && value && !SYNC_MYSQL_TYPE.test(value))
}
const isPicked = (name: string) => Boolean(editor.value?.tables.some(item => item.schema === schema.value && item.name === name))

function issueOf(item: DraftTable) {
  if (!SYNC_IDENT.test((item.target_db || '').trim())) return '目标库名称不正确'
  if (!SYNC_IDENT.test(item.target_table || '')) return '目标表名只能用中文、字母、数字和下划线'
  if (item.kind === 'query' && !(item.sql || '').trim()) return '请填写查询语句'
  const landing = `${item.target_db}.${item.target_table}`.toLowerCase()
  if ((editor.value?.tables || []).filter(other => `${other.target_db}.${other.target_table}`.toLowerCase() === landing).length > 1) return '目标表重复'
  if (!selectedCount(item)) return '至少选择一个字段'
  if ((item.columns || []).some(column => badType(column, item))) return '有字段的 MySQL 类型不正确'
  if (item.mode === '增量合并' && !item.pk.length) return '请选择主键'
  if (item.mode === '增量合并' && !item.watermark) return '请选择水位列'
  return ''
}

async function edit(id: number | null) {
  editorError.value = ''
  step.value = 1
  schema.value = ''
  tables.value = []
  tableQuery.value = ''
  querySql.value = ''
  tableError.value = ''
  activeIndex.value = 0
  columnQuery.value = ''
  bulkDb.value = defaultDb.value
  try {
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
          kind: table.source_kind === 'query' ? 'query' : 'table',
          schema: table.source_schema,
          name: table.source_table,
          sql: table.source_sql || '',
          target_db: table.target_db,
          target_table: table.target_table,
          mode: table.mode === 'incremental' ? '增量合并' : '全量覆盖',
          pk: [...(table.pk_columns || [])],
          watermark: table.watermark_column || '',
          columns: table.columns || [],
        })),
      }
      bulkDb.value = editor.value.tables[0]?.target_db || defaultDb.value
    }
  } catch (err) {
    ElMessage.error(syncError(err, '抽取程序暂时无法打开'))
    return
  }
  snapshot.value = JSON.stringify(editor.value)
  loadDatabases()
  await loadSchemas()
  const initial = editor.value?.tables[0]?.schema
  if (initial && schemas.value.includes(initial) && !schema.value) {
    schema.value = initial
    loadTables()
  }
}

async function loadSchemas() {
  schemaLoading.value = true
  schemaError.value = ''
  try { schemas.value = (await syncApi.schemas()).schemas }
  catch (err) { schemas.value = []; schemaError.value = syncError(err, '暂时读不到 Oracle Schema') }
  finally { schemaLoading.value = false }
}

async function loadDatabases() {
  try { databases.value = (await syncApi.databases()).databases }
  catch { databases.value = [] }
}

async function loadTables() {
  const target = schema.value
  tables.value = []
  tableError.value = ''
  if (!target) return
  tableLoading.value = true
  try {
    const data = await syncApi.tables(target)
    if (schema.value === target) tables.value = data.tables
  } catch (err) {
    if (schema.value === target) tableError.value = syncError(err, '暂时读不到表')
  } finally {
    if (schema.value === target) tableLoading.value = false
  }
}

async function openConnections() {
  if (dirty.value) {
    try { await ElMessageBox.confirm('离开会丢失当前未保存的修改，继续前往连接页吗？', '前往连接页', { confirmButtonText: '前往', cancelButtonText: '留下' }) }
    catch { return }
  }
  editor.value = null
  emit('open', 'connections')
}

function addTable(name: string) {
  if (!editor.value || isPicked(name)) return
  if (editor.value.tables.length >= 50) { editorError.value = '每个抽取程序最多 50 张表'; return }
  editor.value.tables.push({ kind: 'table', schema: schema.value, name, sql: '', target_db: bulkDb.value || defaultDb.value, target_table: `stg_${name.toLowerCase()}`.slice(0, 64), mode: '全量覆盖', pk: [], watermark: '', columns: null })
}
function addQuery() {
  if (!editor.value) return
  const sql = querySql.value.trim()
  if (!sql) { editorError.value = '请填写查询语句'; return }
  if (editor.value.tables.length >= 50) { editorError.value = '每个抽取程序最多 50 张表'; return }
  const index = editor.value.tables.filter(item => item.kind === 'query').length + 1
  const name = `query_${index}`
  editor.value.tables.push({ kind: 'query', schema: '', name, sql, target_db: bulkDb.value || defaultDb.value, target_table: `stg_${name}`, mode: '全量覆盖', pk: [], watermark: '', columns: null })
  querySql.value = ''
  editorError.value = ''
}
function togglePick(name: string) {
  if (!editor.value) return
  const index = editor.value.tables.findIndex(item => item.schema === schema.value && item.name === name)
  if (index >= 0) editor.value.tables.splice(index, 1)
  else addTable(name)
}
function addAll() { for (const name of addable.value) addTable(name) }
function move(index: number, offset: number) {
  const list = editor.value?.tables
  if (!list) return
  const [item] = list.splice(index, 1)
  list.splice(index + offset, 0, item)
}

function suggestKeys(item: DraftTable, primary: string[]) {
  const columns = usable(item)
  const names = new Set(columns.map(column => column.name))
  if (!item.pk.length) {
    const keys = primary.filter(name => names.has(name))
    item.pk = keys.length ? keys : columns[0] ? [columns[0].name] : []
  }
  if (!item.watermark) item.watermark = columns.find(column => /DATE|TIME/i.test(column.oracle_type || ''))?.name || ''
}

async function ensureColumns(item: DraftTable) {
  if (item.columns) {
    await matchLanding(item)
    return
  }
  const data = item.kind === 'query' ? await syncApi.queryColumns(item.sql) : await syncApi.columns(item.schema, item.name)
  item.columns = data.columns
  suggestKeys(item, data.primary_key)
  await matchLanding(item)
}

async function matchLanding(item: DraftTable | null) {
  if (!item || !SYNC_IDENT.test((item.target_db || '').trim()) || !SYNC_IDENT.test(item.target_table || '')) return
  try {
    const data = await syncApi.mysqlColumns(item.target_db.trim(), item.target_table)
    item.landingExists = data.exists
    if (!item.columns) return
    if (!data.exists) {
      for (const column of item.columns) column.target_name = ''
      return
    }
    const have = new Map(data.columns.map(column => [column.name.toLowerCase(), column]))
    for (const column of item.columns) {
      const hit = have.get(column.name.toLowerCase())
      column.target_name = hit?.name || ''
      if (hit) {
        column.selected = Boolean(column.supported)
        if (hit.column_type) column.mysql_type = hit.column_type.toUpperCase()
        column.warning = column.supported ? null : column.warning
      } else if (column.supported) {
        column.selected = false
        column.warning = '目标表没有这个字段，已取消抽取'
      }
    }
    const names = new Set(usable(item).filter(column => column.selected).map(column => column.name))
    item.pk = item.pk.filter(name => names.has(name))
    if (!names.has(item.watermark)) item.watermark = ''
    if (item.mode === '增量合并') lockColumns(item)
  } catch {
    item.landingExists = false
  }
}

async function refreshColumns(item: DraftTable) {
  refreshing.value = true
  editorError.value = ''
  try {
    const data = item.kind === 'query' ? await syncApi.queryColumns(item.sql) : await syncApi.columns(item.schema, item.name)
    const old = new Map((item.columns || []).map(column => [column.name, column]))
    item.columns = data.columns.map(column => {
      const prev = old.get(column.name)
      return prev && column.supported ? { ...column, selected: prev.selected, mysql_type: prev.mysql_type || column.mysql_type } : column
    })
    const names = new Set(usable(item).map(column => column.name))
    item.pk = item.pk.filter(name => names.has(name))
    if (!names.has(item.watermark)) item.watermark = ''
    suggestKeys(item, data.primary_key)
    if (item.mode === '增量合并') lockColumns(item)
    await matchLanding(item)
    ElMessage.success('源字段已刷新')
  } catch (err) {
    editorError.value = syncError(err, '字段没有刷新')
  } finally { refreshing.value = false }
}

function lockColumns(item: DraftTable) {
  for (const column of item.columns || []) if (column.supported && locked(item, column.name)) column.selected = true
}
function setMode(item: DraftTable, mode: Mode) {
  item.mode = mode
  if (mode === '增量合并') {
    suggestKeys(item, (item.columns || []).filter(column => column.pk).map(column => column.name))
    lockColumns(item)
  }
}
function selectAll(item: DraftTable, value: boolean) {
  for (const column of shownColumns.value) if (column.supported) column.selected = value || locked(item, column.name)
}
function selectTable(index: number) { activeIndex.value = index; columnQuery.value = '' }
function applyDb() {
  bulkDb.value = bulkDb.value.trim()
  for (const item of editor.value?.tables || []) item.target_db = bulkDb.value
  void Promise.all((editor.value?.tables || []).map(item => matchLanding(item)))
  ElMessage.success(`已把全部表的目标库设为 ${bulkDb.value}`)
}

function goStep(target: number) {
  if (target === step.value) return
  if (target === 1) { step.value = 1; editorError.value = ''; return }
  next()
}

async function next() {
  if (!editor.value || busy.value) return
  const name = editor.value.name.trim()
  if (!name) { editorError.value = '请填写程序名称'; return }
  if (programs.value.some(item => item.name === name && item.id !== editor.value?.id)) { editorError.value = '已有同名抽取程序，换一个名称再保存'; return }
  if (!editor.value.tables.length) { editorError.value = '至少选择一张表或一条查询'; return }
  editorError.value = ''
  busy.value = true
  try {
    for (const item of editor.value.tables) await ensureColumns(item)
    if (activeIndex.value >= editor.value.tables.length) activeIndex.value = 0
    step.value = 2
  } catch (err) {
    editorError.value = syncError(err, '字段没有读取完成')
  } finally { busy.value = false }
}

async function save() {
  if (!editor.value || busy.value) return
  const invalid = editor.value.tables.findIndex(item => issueOf(item))
  if (invalid >= 0) {
    selectTable(invalid)
    const item = editor.value.tables[invalid]
    editorError.value = `${item.name}：${issueOf(item)}`
    return
  }
  busy.value = true
  editorError.value = ''
  try {
    for (const item of editor.value.tables) lockColumns(item)
    await syncApi.saveProgram(editor.value.id, {
      name: editor.value.name.trim(),
      description: editor.value.description.trim(),
      enabled: editor.value.enabled,
      tables: editor.value.tables.map(item => ({
        source_schema: item.kind === 'query' ? '' : item.schema,
        source_table: item.name,
        target_db: item.target_db.trim(),
        target_table: item.target_table,
        mode: item.mode,
        pk_columns: item.mode === '增量合并' ? item.pk : [],
        watermark_column: item.mode === '增量合并' ? item.watermark : '',
        columns: item.columns,
        source_kind: item.kind,
        source_sql: item.kind === 'query' ? item.sql : '',
        landing_exists: Boolean(item.landingExists),
      })),
    })
    ElMessage.success('抽取程序已保存')
    editor.value = null
    await load()
  } catch (err) {
    editorError.value = syncError(err, '保存没有完成')
  } finally { busy.value = false }
}

async function toggle(item: SyncProgram) {
  pending.value = item.id
  try {
    await syncApi.enableProgram(item.id, !item.enabled)
    ElMessage.success(item.enabled ? '已停用' : '已启用')
    await load()
  } catch (err) { ElMessage.error(syncError(err, '状态没有更新')) }
  finally { pending.value = 0 }
}
function run(item: SyncProgram) { running.value = item; bizDate.value = yesterday() }
async function confirmRun() {
  if (!running.value || busy.value) return
  busy.value = true
  try {
    const result = await syncApi.runProgram(running.value.id, bizDate.value)
    running.value = null
    emit('ran', result.id)
  } catch (err) {
    ElMessage.error(syncError(err, '没有开始运行'))
  } finally { busy.value = false }
}
async function copy(id: number) {
  try { await syncApi.copyProgram(id); ElMessage.success('已复制'); await load() }
  catch (err) { ElMessage.error(syncError(err, '没有复制')) }
}
async function remove(item: SyncProgram) {
  if (item.used_by?.length) { ElMessage.warning(`仍被流水线「${item.used_by.join('、')}」引用，请先从流水线移除`); return }
  try { await ElMessageBox.confirm(`删除抽取程序「${item.name}」？已落地的数据不会删除。`, '删除确认', { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' }) }
  catch { return }
  try { await syncApi.deleteProgram(item.id); ElMessage.success('已删除'); await load() }
  catch (err) { ElMessage.error(syncError(err, '没有删除')) }
}

onMounted(async () => {
  await reload()
  if (props.create && !error.value) edit(null)
})
</script>
