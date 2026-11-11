<template>
  <section class="smart-ledger">
    <header class="ledger-head">
      <div>
        <div class="title-row"><h2>{{ title }}</h2><span>{{ filteredRows.length }} 条记录</span></div>
        <p>{{ subtitle }}</p>
      </div>
      <div class="head-actions">
        <button class="ghost" type="button" @click="$emit('import')"><el-icon><Upload /></el-icon>导入</button>
        <button class="ghost" type="button" @click="exportCsv"><el-icon><Download /></el-icon>导出</button>
        <button class="primary" type="button" @click="$emit('create')"><el-icon><Plus /></el-icon>新建记录</button>
      </div>
    </header>

    <div class="view-bar">
      <div class="saved-views" role="tablist" aria-label="台账视图">
        <button v-for="view in views" :key="view.value" role="tab" :aria-selected="activeView === view.value" :class="{ active: activeView === view.value }" @click="activeView = view.value">
          {{ view.label }}<span v-if="view.count !== undefined">{{ view.count }}</span>
        </button>
      </div>
      <button class="view-action" type="button"><el-icon><Plus /></el-icon>保存当前视图</button>
    </div>

    <div class="toolbar">
      <label class="ledger-search"><el-icon><Search /></el-icon><input v-model="query" type="search" :placeholder="searchPlaceholder" /></label>
      <label class="filter-select"><el-icon><Filter /></el-icon><select v-model="statusFilter"><option value="">全部状态</option><option v-for="item in statusOptions" :key="item.value" :value="item.value">{{ item.label }}</option></select></label>
      <button class="filter-button" type="button"><el-icon><User /></el-icon>负责人</button>
      <button class="filter-button" type="button"><el-icon><Calendar /></el-icon>日期范围</button>
      <span class="toolbar-spacer"></span>
      <button class="icon-button" type="button" title="刷新" aria-label="刷新" @click="$emit('refresh')"><el-icon><Refresh /></el-icon></button>
      <button class="icon-button" type="button" title="字段设置" aria-label="字段设置"><el-icon><Setting /></el-icon></button>
      <button class="icon-button" type="button" title="紧凑模式" aria-label="紧凑模式" @click="compact = !compact"><el-icon><Grid /></el-icon></button>
    </div>

    <div v-if="selectedIds.size" class="batch-bar">
      <strong>已选择 {{ selectedIds.size }} 项</strong><button type="button">批量变更状态</button><button type="button">批量分派</button><button type="button">导出所选</button><button class="clear" type="button" @click="selectedIds.clear()">取消选择</button>
    </div>

    <div class="table-shell" :class="{ compact }">
      <table>
        <thead><tr>
          <th class="check-cell"><input type="checkbox" :checked="allSelected" aria-label="选择当前页全部记录" @change="toggleAll" /></th>
          <th v-for="column in columns" :key="column.key" :style="columnStyle(column)" :class="{ sortable: column.sortable }" @click="column.sortable && setSort(column.key)">
            <span>{{ column.label }}</span><el-icon v-if="column.sortable" :class="sortKey === column.key ? 'sorted' : ''"><Sort /></el-icon>
          </th>
          <th class="action-cell">操作</th>
        </tr></thead>
        <tbody>
          <tr v-for="row in pagedRows" :key="row.id" :class="{ selected: selectedIds.has(row.id) }">
            <td class="check-cell"><input type="checkbox" :checked="selectedIds.has(row.id)" :aria-label="`选择记录 ${row.id}`" @change="toggleRow(row.id)" /></td>
            <td v-for="column in columns" :key="column.key" :class="[`type-${column.type || 'text'}`, { editable: column.editable, wrap: column.wrap }]" @dblclick="startEdit(row, column)">
              <template v-if="editing?.rowId === row.id && editing?.key === column.key">
                <select v-if="column.options" ref="editControl" :value="String(row[column.key] ?? '')" @change="commitEdit(row, column, ($event.target as HTMLSelectElement).value)" @blur="editing = null">
                  <option v-for="item in column.options" :key="item.value" :value="item.value">{{ item.label }}</option>
                </select>
                <input v-else ref="editControl" :type="column.type === 'date' ? 'date' : column.type === 'number' || column.type === 'money' ? 'number' : 'text'" :value="String(row[column.key] ?? '')" @keyup.enter="commitEdit(row, column, ($event.target as HTMLInputElement).value)" @keyup.esc="editing = null" @blur="commitEdit(row, column, ($event.target as HTMLInputElement).value)" />
              </template>
              <template v-else-if="column.type === 'status'"><span class="status-chip" :class="optionTone(column, row[column.key])">{{ optionLabel(column, row[column.key]) }}</span></template>
              <template v-else-if="column.type === 'person'"><span class="person"><i>{{ initials(row[column.key]) }}</i>{{ row[column.key] || '未分配' }}</span></template>
              <template v-else-if="column.type === 'progress'"><span class="progress-cell"><i><em :style="{ width: `${Number(row[column.key] || 0)}%` }"></em></i><b>{{ row[column.key] }}%</b></span></template>
              <template v-else-if="column.type === 'money'">{{ formatMoney(row[column.key]) }}</template>
              <template v-else><span class="cell-text" :title="String(row[column.key] ?? '')">{{ row[column.key] ?? '—' }}</span></template>
            </td>
            <td class="action-cell"><button type="button" aria-label="查看详情" @click="$emit('open', row)"><el-icon><ArrowRight /></el-icon></button></td>
          </tr>
          <tr v-if="!pagedRows.length"><td :colspan="columns.length + 2" class="empty"><el-icon :size="30"><DocumentDelete /></el-icon><strong>没有匹配的记录</strong><span>可以清除筛选条件或新建一条记录</span></td></tr>
        </tbody>
      </table>
    </div>

    <footer class="ledger-footer">
      <span>显示 {{ rangeStart }}–{{ rangeEnd }}，共 {{ filteredRows.length }} 条</span>
      <div class="pagination"><button :disabled="page === 1" aria-label="上一页" @click="page--"><el-icon><ArrowLeft /></el-icon></button><button class="active">{{ page }}</button><button v-if="pageCount > 1 && page < pageCount" @click="page++">{{ page + 1 }}</button><button :disabled="page === pageCount" aria-label="下一页" @click="page++"><el-icon><ArrowRight /></el-icon></button></div>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { ArrowLeft, ArrowRight, Calendar, DocumentDelete, Download, Filter, Grid, Plus, Refresh, Search, Setting, Sort, Upload, User } from '@element-plus/icons-vue'
import type { LedgerColumn, LedgerRow, LedgerView } from '@/types/ledger'

const props = withDefaults(defineProps<{ title: string; subtitle: string; rows: LedgerRow[]; columns: LedgerColumn[]; views?: LedgerView[]; searchPlaceholder?: string; pageSize?: number }>(), {
  views: () => [{ label: '全部记录', value: 'all' }], searchPlaceholder: '搜索台账内容', pageSize: 8
})
const emit = defineEmits<{ create: []; open: [row: LedgerRow]; import: []; refresh: []; update: [row: LedgerRow, key: string, value: unknown] }>()
const query = ref('')
const statusFilter = ref('')
const activeView = ref(props.views[0]?.value || 'all')
const compact = ref(false)
const selectedIds = ref(new Set<string | number>())
const sortKey = ref('')
const sortDirection = ref<'asc' | 'desc'>('asc')
const page = ref(1)
const editing = ref<{ rowId: string | number; key: string } | null>(null)
const editControl = ref<HTMLInputElement | HTMLSelectElement | null>(null)

const statusColumn = computed(() => props.columns.find(item => item.type === 'status'))
const statusOptions = computed(() => statusColumn.value?.options || [])
const filteredRows = computed(() => {
  let result = [...props.rows]
  const term = query.value.trim().toLowerCase()
  if (term) result = result.filter(row => props.columns.some(column => String(row[column.key] ?? '').toLowerCase().includes(term)))
  if (statusFilter.value && statusColumn.value) result = result.filter(row => String(row[statusColumn.value!.key]) === statusFilter.value)
  if (activeView.value !== 'all') result = result.filter(row => String(row.view || row.status) === activeView.value)
  if (sortKey.value) result.sort((a, b) => String(a[sortKey.value] ?? '').localeCompare(String(b[sortKey.value] ?? ''), 'zh-CN', { numeric: true }) * (sortDirection.value === 'asc' ? 1 : -1))
  return result
})
const pageCount = computed(() => Math.max(1, Math.ceil(filteredRows.value.length / props.pageSize)))
const pagedRows = computed(() => filteredRows.value.slice((page.value - 1) * props.pageSize, page.value * props.pageSize))
const rangeStart = computed(() => filteredRows.value.length ? (page.value - 1) * props.pageSize + 1 : 0)
const rangeEnd = computed(() => Math.min(page.value * props.pageSize, filteredRows.value.length))
const allSelected = computed(() => pagedRows.value.length > 0 && pagedRows.value.every(row => selectedIds.value.has(row.id)))
watch([query, statusFilter, activeView], () => { page.value = 1 })
watch(pageCount, count => { if (page.value > count) page.value = count })

function setSort(key: string) { if (sortKey.value === key) sortDirection.value = sortDirection.value === 'asc' ? 'desc' : 'asc'; else { sortKey.value = key; sortDirection.value = 'asc' } }
function toggleRow(id: string | number) { const copy = new Set(selectedIds.value); copy.has(id) ? copy.delete(id) : copy.add(id); selectedIds.value = copy }
function toggleAll() { const copy = new Set(selectedIds.value); allSelected.value ? pagedRows.value.forEach(row => copy.delete(row.id)) : pagedRows.value.forEach(row => copy.add(row.id)); selectedIds.value = copy }
function columnStyle(column: LedgerColumn) { return { width: column.width ? `${column.width}px` : undefined, minWidth: column.minWidth ? `${column.minWidth}px` : undefined } }
function optionLabel(column: LedgerColumn, value: unknown) { return column.options?.find(item => item.value === String(value))?.label || String(value ?? '—') }
function optionTone(column: LedgerColumn, value: unknown) { return column.options?.find(item => item.value === String(value))?.tone || 'neutral' }
function initials(value: unknown) { const text = String(value || '待'); return text.slice(-2) }
function formatMoney(value: unknown) { const amount = Number(value || 0); return `¥${amount.toLocaleString('zh-CN', { minimumFractionDigits: 0, maximumFractionDigits: 2 })}` }
async function startEdit(row: LedgerRow, column: LedgerColumn) { if (!column.editable) return; editing.value = { rowId: row.id, key: column.key }; await nextTick(); editControl.value?.focus() }
function commitEdit(row: LedgerRow, column: LedgerColumn, value: string) { if (!editing.value) return; emit('update', row, column.key, column.type === 'number' || column.type === 'money' ? Number(value) : value); editing.value = null }
function exportCsv() {
  const header = props.columns.map(column => column.label).join(',')
  const lines = filteredRows.value.map(row => props.columns.map(column => `"${String(row[column.key] ?? '').replaceAll('"', '""')}"`).join(','))
  const blob = new Blob([`\ufeff${[header, ...lines].join('\n')}`], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob); const link = document.createElement('a'); link.href = url; link.download = `${props.title}.csv`; link.click(); URL.revokeObjectURL(url)
}
</script>

<style scoped>
.smart-ledger { overflow: hidden; border: 1px solid rgba(0,88,109,.07); border-radius: var(--radius-lg); background: rgba(255,255,255,.96); box-shadow: var(--shadow-card); }
.ledger-head { display: flex; align-items: center; justify-content: space-between; gap: 20px; padding: 22px 24px 18px; }.title-row { display: flex; align-items: center; gap: 10px; }.title-row h2 { margin: 0; font-size: 18px; }.title-row > span { padding: 3px 7px; border-radius: 8px; color: var(--linsy-immersive); font-size:12px; background: var(--linsy-immersive-soft); }.ledger-head p { margin: 6px 0 0; color: var(--color-text-secondary); font-size: 11px; }.head-actions { display: flex; gap: 8px; }.head-actions button, .filter-button, .view-action { display: inline-flex; align-items: center; gap: 6px; min-height: 36px; padding: 0 12px; border: 1px solid var(--color-border); border-radius: 10px; font-size: 11px; background: white; cursor: pointer; }.head-actions .primary { border-color: var(--linsy-immersive); color: white; background: var(--linsy-immersive); box-shadow: 0 8px 18px rgba(0,88,109,.18); }
.view-bar { display: flex; align-items: center; min-width: 0; padding: 0 24px; border-bottom: 1px solid var(--color-border); }.saved-views { flex: 1 1 auto; min-width: 0; display: flex; gap: 22px; overflow-x: auto; overflow-y: hidden; scrollbar-width: none; overscroll-behavior-inline: contain; }.saved-views::-webkit-scrollbar { display: none; }.saved-views button { position: relative; flex: 0 0 auto; display: flex; align-items: center; gap: 5px; padding: 12px 1px; border: 0; color: var(--color-text-secondary); font-size: 11px; white-space: nowrap; background: transparent; cursor: pointer; }.saved-views button.active { color: var(--linsy-immersive); font-weight: 700; }.saved-views button.active::after { content: ''; position: absolute; right: 0; bottom: -1px; left: 0; height: 2px; background: var(--linsy-vitality-strong); }.saved-views span { padding: 2px 5px; border-radius: 6px; font-size:11px; background: var(--color-surface-soft); }.view-action { flex: 0 0 auto; min-height: 30px; margin-left: auto; border: 0; color: var(--color-text-secondary); background: transparent; }
.toolbar { display: flex; align-items: center; gap: 8px; padding: 13px 24px; background: var(--color-surface-soft); }.ledger-search { width: min(290px,32vw); height: 36px; display: flex; align-items: center; gap: 7px; padding: 0 10px; border: 1px solid var(--color-border); border-radius: 10px; color: var(--color-text-tertiary); background: white; }.ledger-search:focus-within { border-color: var(--linsy-vitality-strong); }.ledger-search input { width: 100%; border: 0; outline: 0; color: var(--color-text); background: transparent; }.filter-select { height: 36px; display: flex; align-items: center; gap: 5px; padding: 0 8px; border: 1px solid var(--color-border); border-radius: 10px; color: var(--color-text-secondary); background: white; }.filter-select select { border: 0; outline: 0; color: var(--color-text-secondary); background: transparent; }.toolbar-spacer { flex: 1; }.icon-button { width: 34px; height: 34px; display: grid; place-items: center; border: 1px solid var(--color-border); border-radius: 9px; color: var(--color-text-secondary); background: white; cursor: pointer; }
.batch-bar { display: flex; align-items: center; gap: 10px; padding: 9px 24px; color: var(--linsy-immersive-deep); font-size:12px; background: var(--linsy-vitality-soft); }.batch-bar button { border: 0; color: var(--linsy-immersive); font-size:12px; background: transparent; cursor: pointer; }.batch-bar .clear { margin-left: auto; color: var(--color-text-secondary); }
.table-shell { width: 100%; overflow-x: auto; overflow-y: hidden; scrollbar-width: thin; scrollbar-color: rgba(0,88,109,.28) transparent; }.table-shell::-webkit-scrollbar { height: 8px; }.table-shell::-webkit-scrollbar-track { background: transparent; }.table-shell::-webkit-scrollbar-thumb { border: 2px solid transparent; border-radius: 999px; background: rgba(0,88,109,.28); background-clip: padding-box; }.table-shell table { width: 100%; min-width: 1020px; border-collapse: collapse; table-layout: fixed; }.table-shell th { height: 42px; padding: 0 12px; border-bottom: 1px solid var(--color-border); color: var(--color-text-secondary); font-size:12px; font-weight: 600; text-align: left; background: #fbfdfc; }.table-shell th.sortable { cursor: pointer; }.table-shell th > span { vertical-align: middle; }.table-shell th .el-icon { margin-left: 4px; vertical-align: middle; opacity: .35; }.table-shell th .sorted { color: var(--linsy-immersive); opacity: 1; }.table-shell td { height: 54px; padding: 0 12px; border-bottom: 1px solid #eef3f2; color: var(--color-text); font-size:12px; }.table-shell.compact td { height: 42px; }.table-shell tbody tr { transition: var(--motion); }.table-shell tbody tr:hover, .table-shell tbody tr.selected { background: #f5fbf9; }.check-cell { width: 42px; text-align: center !important; }.check-cell input { accent-color: var(--linsy-immersive); }.action-cell { width: 50px; text-align: center !important; }.action-cell button { width: 28px; height: 28px; display: grid; place-items: center; margin: auto; border: 0; border-radius: 8px; color: var(--linsy-immersive); background: var(--linsy-immersive-soft); cursor: pointer; }.cell-text { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }.editable { cursor: text; }.editable:hover { box-shadow: inset 0 0 0 1px var(--linsy-vitality-strong); }.editable input, .editable select { width: 100%; padding: 6px; border: 1px solid var(--linsy-vitality-strong); border-radius: 7px; outline: 0; background: white; }.status-chip { display: inline-flex; padding: 4px 8px; border-radius: 8px; font-size:11px; }.status-chip.success { color: #078d77; background: var(--linsy-vitality-soft); }.status-chip.warning { color: #bd7419; background: var(--color-warning-soft); }.status-chip.danger { color: #d34f59; background: var(--color-danger-soft); }.status-chip.info { color: #3579bd; background: var(--color-info-soft); }.status-chip.neutral { color: var(--color-text-secondary); background: #eff3f3; }.person { display: inline-flex; align-items: center; gap: 6px; }.person i { width: 24px; height: 24px; display: grid; place-items: center; border-radius: 8px; color: var(--linsy-immersive); font-size:11px; font-style: normal; background: var(--linsy-immersive-soft); }.progress-cell { display: flex; align-items: center; gap: 7px; }.progress-cell > i { width: 62px; height: 5px; overflow: hidden; border-radius: 5px; background: #eaf0ef; }.progress-cell em { display: block; height: 100%; border-radius: inherit; background: linear-gradient(90deg,var(--linsy-immersive),var(--linsy-vitality)); }.progress-cell b { font-size:11px; }.empty { height: 230px !important; text-align: center !important; color: var(--color-text-tertiary) !important; }.empty .el-icon,.empty strong,.empty span { display: block; margin: 6px auto; }.empty strong { color: var(--color-text-secondary); }
.ledger-footer { display: flex; align-items: center; justify-content: space-between; padding: 13px 24px; color: var(--color-text-secondary); font-size:12px; background: #fbfdfc; }.pagination { display: flex; gap: 5px; }.pagination button { min-width: 28px; height: 28px; display: grid; place-items: center; border: 1px solid var(--color-border); border-radius: 8px; background: white; cursor: pointer; }.pagination button.active { border-color: var(--linsy-immersive); color: white; background: var(--linsy-immersive); }.pagination button:disabled { opacity: .4; cursor: not-allowed; }
.title-row h2 { font-size: 21px; }.title-row > span { font-size: 12px; }.ledger-head p { font-size: 13px; }.head-actions button, .filter-button, .view-action { min-height: 40px; padding-right: 14px; padding-left: 14px; font-size: 13px; }
.saved-views button { padding-top: 14px; padding-bottom: 14px; font-size: 13px; }.saved-views span { font-size: 11px; }.view-action { min-height: 34px; }
.ledger-search,.filter-select { height: 40px; }.ledger-search { width: min(340px,34vw); }.ledger-search input,.filter-select select { font-size: 13px; }.icon-button { width: 38px; height: 38px; }
.table-shell th { height: 48px; padding-right: 14px; padding-left: 14px; font-size: 13px; }.table-shell td { height: 62px; padding: 10px 14px; font-size: 13px; line-height: 1.55; }.table-shell.compact td { height: 48px; padding-top: 6px; padding-bottom: 6px; }.wrap .cell-text { display: -webkit-box; white-space: normal; -webkit-box-orient: vertical; -webkit-line-clamp: 3; }.status-chip { padding: 5px 9px; font-size: 11px; }.person i { width: 28px; height: 28px; font-size:12px; }.progress-cell b { font-size: 11px; }.action-cell button { width: 32px; height: 32px; }
.ledger-footer { padding: 15px 26px; font-size: 12px; }.pagination button { min-width: 32px; height: 32px; }
@media (max-width: 820px) { .ledger-head { align-items: flex-start; flex-direction: column; }.head-actions { width: 100%; }.head-actions button { flex: 1; justify-content: center; }.toolbar { overflow-x: auto; overflow-y: hidden; scrollbar-width: none; }.toolbar::-webkit-scrollbar { display: none; }.ledger-search { flex: 0 0 220px; }.toolbar-spacer,.icon-button { display: none; } }
@media (max-width: 520px) { .ledger-head,.view-bar,.toolbar,.ledger-footer { padding-right: 16px; padding-left: 16px; }.head-actions .ghost { display: none; }.saved-views { gap: 16px; }.view-action,.filter-button { display: none; } }
</style>
