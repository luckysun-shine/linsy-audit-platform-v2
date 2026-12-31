<template>
  <section class="smart-ledger">
    <header class="ledger-head">
      <div class="head-copy">
        <div class="title-row">
          <h2>{{ title }}</h2>
          <span class="count-pill tabular-nums">
            <template v-if="hasActiveFilter && filteredRows.length !== rows.length">
              {{ filteredRows.length }} / {{ rows.length }} 条
            </template>
            <template v-else>{{ filteredRows.length }} 条记录</template>
          </span>
        </div>
        <p v-if="subtitle">{{ subtitle }}</p>
      </div>
      <div class="head-actions">
        <button class="btn-secondary" type="button" @click="$emit('import')">
          <el-icon><Upload /></el-icon>
          <span>导入</span>
        </button>
        <button class="btn-secondary" type="button" @click="handleExport">
          <el-icon><Download /></el-icon>
          <span>导出</span>
        </button>
        <button class="btn-primary" type="button" @click="$emit('create')">
          <el-icon><Plus /></el-icon>
          <span>新建记录</span>
        </button>
      </div>
    </header>

    <div class="view-bar">
      <div class="saved-views" role="tablist" aria-label="台账视图">
        <button
          v-for="view in views"
          :key="view.value"
          type="button"
          role="tab"
          :aria-selected="activeView === view.value"
          :class="{ active: activeView === view.value }"
          @click="activeView = view.value"
        >
          <span>{{ view.label }}</span>
          <em v-if="view.count !== undefined" class="tabular-nums">{{ view.count }}</em>
        </button>
      </div>
      <span v-if="hasEditableColumns" class="edit-tip">
        <el-icon><EditPen /></el-icon>
        <span>双击带编辑标记的单元格可快速修改</span>
      </span>
    </div>

    <div class="toolbar">
      <el-input
        v-model="query"
        class="ledger-search-input"
        :prefix-icon="Search"
        :placeholder="searchPlaceholder"
        clearable
      />

      <el-select
        v-if="statusOptions.length"
        v-model="statusFilter"
        class="ledger-filter-select"
        placeholder="全部状态"
        filterable
        clearable
      >
        <el-option
          v-for="item in statusOptions"
          :key="item.value"
          :label="item.label"
          :value="item.value"
        >
          <span class="status-chip" :class="item.tone || 'neutral'">
            <i class="status-dot"></i>
            {{ item.label }}
          </span>
        </el-option>
      </el-select>

      <el-select
        v-if="personOptions.length"
        v-model="personFilter"
        class="ledger-filter-select person-select"
        placeholder="全部负责人"
        filterable
        clearable
      >
        <el-option
          v-for="person in personOptions"
          :key="person"
          :label="displayPersonName(person) || person"
          :value="person"
        >
          <span class="mini-person">
            <i>{{ initials(person) }}</i>
            {{ displayPersonName(person) || person }}
          </span>
        </el-option>
      </el-select>

      <el-date-picker
        v-if="dateColumn"
        v-model="dateRange"
        class="ledger-date-picker"
        type="daterange"
        value-format="YYYY-MM-DD"
        range-separator="至"
        :start-placeholder="`${dateColumn.label}起`"
        :end-placeholder="`${dateColumn.label}止`"
        clearable
      />

      <button
        v-if="hasActiveFilter"
        class="reset-filter-btn"
        type="button"
        @click="resetFilters"
      >
        重置筛选
      </button>

      <span class="toolbar-spacer"></span>

      <div class="toolbar-tools">
        <el-tooltip content="刷新数据" placement="top" :show-after="300">
          <button
            class="icon-button"
            type="button"
            aria-label="刷新数据"
            @click="$emit('refresh')"
          >
            <el-icon :class="{ spinning: loading }"><Refresh /></el-icon>
          </button>
        </el-tooltip>

        <!-- Real Column Visibility Popover with Search -->
        <el-popover
          placement="bottom-end"
          :width="244"
          trigger="click"
          popper-class="ledger-filter-popper"
        >
          <template #reference>
            <button
              class="icon-button"
              :class="{ active: hiddenKeys.size > 0 }"
              type="button"
              title="字段显示设置"
              aria-label="字段显示设置"
            >
              <el-icon><Setting /></el-icon>
              <em v-if="hiddenKeys.size > 0" class="tool-badge">{{ hiddenKeys.size }}</em>
            </button>
          </template>
          <div class="popper-panel">
            <div class="popper-head">
              <strong>显示字段 ({{ visibleColumns.length }}/{{ columns.length }})</strong>
              <button v-if="hiddenKeys.size > 0" type="button" @click="resetColumns">恢复默认</button>
            </div>
            <el-input
              v-if="columns.length > 5"
              v-model="columnSearch"
              size="small"
              :prefix-icon="Search"
              placeholder="搜索字段名称…"
              clearable
            />
            <div class="popper-list column-checklist">
              <label
                v-for="col in filteredSettingColumns"
                :key="col.key"
                class="col-check-item"
                :class="{ disabled: !hiddenKeys.has(col.key) && visibleColumns.length <= 1 }"
              >
                <input
                  type="checkbox"
                  :checked="!hiddenKeys.has(col.key)"
                  :disabled="!hiddenKeys.has(col.key) && visibleColumns.length <= 1"
                  @change="toggleColumn(col.key)"
                />
                <span>{{ col.label }}</span>
              </label>
              <div v-if="!filteredSettingColumns.length" class="popper-empty">无匹配字段</div>
            </div>
          </div>
        </el-popover>

        <el-tooltip :content="compact ? '切换为舒适密度' : '切换为紧凑密度'" placement="top" :show-after="300">
          <button
            class="icon-button"
            :class="{ active: compact }"
            type="button"
            :aria-label="compact ? '舒适模式' : '紧凑模式'"
            @click="compact = !compact"
          >
            <el-icon><Grid /></el-icon>
          </button>
        </el-tooltip>
      </div>
    </div>

    <Transition name="batch-slide">
      <div v-if="selectedIds.size" class="batch-bar">
        <div class="batch-left">
          <span class="batch-count tabular-nums">已选择 <strong>{{ selectedIds.size }}</strong> 项</span>

          <el-popover
            v-if="statusColumn?.editable && statusOptions.length"
            v-model:visible="batchStatusOpen"
            placement="bottom-start"
            :width="196"
            trigger="click"
            popper-class="ledger-filter-popper"
          >
            <template #reference>
              <button class="batch-btn" type="button">
                <el-icon><Switch /></el-icon>
                <span>批量变更状态</span>
              </button>
            </template>
            <div class="popper-panel">
              <div class="popper-head">
                <strong>统一更新为</strong>
              </div>
              <div class="popper-list">
                <button
                  v-for="opt in statusOptions"
                  :key="opt.value"
                  type="button"
                  class="popper-item"
                  @click="applyBatchStatus(opt.value)"
                >
                  <span class="status-chip" :class="opt.tone || 'neutral'">
                    <i class="status-dot"></i>
                    {{ opt.label }}
                  </span>
                </button>
              </div>
            </div>
          </el-popover>

          <button class="batch-btn" type="button" @click="exportSelectedCsv">
            <el-icon><Download /></el-icon>
            <span>导出所选</span>
          </button>
        </div>

        <button class="batch-clear" type="button" @click="clearSelection">取消选择</button>
      </div>
    </Transition>

    <div class="table-shell" :class="{ compact }">
      <div v-if="loading && !rows.length" class="table-skeleton">
        <div v-for="n in 6" :key="n" class="skeleton-row">
          <span class="sk-box sk-check"></span>
          <span class="sk-box sk-sm"></span>
          <span class="sk-box sk-lg"></span>
          <span class="sk-box sk-md"></span>
          <span class="sk-box sk-sm"></span>
        </div>
      </div>

      <table v-else>
        <thead>
          <tr>
            <th class="check-cell sticky-left">
              <input
                type="checkbox"
                :checked="allSelected"
                :indeterminate="someSelected"
                aria-label="选择当前页全部记录"
                @change="toggleAll"
              />
            </th>
            <th
              v-for="column in visibleColumns"
              :key="column.key"
              :style="columnStyle(column)"
              :class="[
                `col-type-${column.type || 'text'}`,
                {
                  sortable: column.sortable,
                  'is-sorted': sortKey === column.key,
                  'align-right': column.type === 'money' || column.type === 'number',
                },
              ]"
              @click="column.sortable && setSort(column.key)"
            >
              <div class="th-inner">
                <span>{{ column.label }}</span>
                <span v-if="column.sortable" class="sort-indicator" :class="sortKey === column.key ? sortDirection : ''">
                  <el-icon v-if="sortKey === column.key && sortDirection === 'asc'"><CaretTop /></el-icon>
                  <el-icon v-else-if="sortKey === column.key && sortDirection === 'desc'"><CaretBottom /></el-icon>
                  <el-icon v-else><Sort /></el-icon>
                </span>
              </div>
            </th>
            <th class="action-cell sticky-right">操作</th>
          </tr>
        </thead>

        <tbody>
          <tr
            v-for="row in pagedRows"
            :key="row.id"
            :class="{ selected: selectedIds.has(row.id) }"
          >
            <td class="check-cell sticky-left">
              <input
                type="checkbox"
                :checked="selectedIds.has(row.id)"
                :aria-label="`选择记录 ${row.id}`"
                @change="toggleRow(row.id)"
              />
            </td>

            <td
              v-for="column in visibleColumns"
              :key="column.key"
              :class="[
                `type-${column.type || 'text'}`,
                {
                  editable: column.editable,
                  editing: editing?.rowId === row.id && editing?.key === column.key,
                  wrap: column.wrap,
                  'align-right': column.type === 'money' || column.type === 'number',
                },
              ]"
              :title="column.editable ? '双击快速编辑' : undefined"
              @dblclick="startEdit(row, column)"
            >
              <template v-if="editing?.rowId === row.id && editing?.key === column.key">
                <el-select
                  v-if="column.options"
                  ref="editControl"
                  class="inline-editor"
                  filterable
                  style="width:100%"
                  :model-value="String(row[column.key] ?? '')"
                  @change="(val: string | number) => commitEdit(row, column, String(val ?? ''))"
                  @visible-change="(open: boolean) => { if (!open) editing = null }"
                >
                  <el-option v-for="item in column.options" :key="item.value" :label="item.label" :value="item.value" />
                </el-select>
                <input
                  v-else
                  ref="editControl"
                  class="inline-editor"
                  :type="column.type === 'date' ? 'date' : column.type === 'number' || column.type === 'money' ? 'number' : 'text'"
                  :value="String(row[column.key] ?? '')"
                  @keyup.enter="commitEdit(row, column, ($event.target as HTMLInputElement).value)"
                  @keyup.esc="editing = null"
                  @blur="commitEdit(row, column, ($event.target as HTMLInputElement).value)"
                />
              </template>

              <template v-else-if="column.type === 'status'">
                <span class="status-chip" :class="optionTone(column, row[column.key])">
                  <i class="status-dot"></i>
                  {{ optionLabel(column, row[column.key]) }}
                </span>
              </template>

              <template v-else-if="column.type === 'person'">
                <span v-if="row[column.key]" class="person">
                  <i>{{ initials(row[column.key]) }}</i>
                  <span class="person-name">{{ displayPersonName(String(row[column.key] || '')) || row[column.key] }}</span>
                </span>
                <span v-else class="cell-muted">未分配</span>
              </template>

              <template v-else-if="column.type === 'progress'">
                <span class="progress-cell">
                  <i class="progress-track">
                    <em :style="{ width: `${clampProgress(row[column.key])}%` }"></em>
                  </i>
                  <b class="tabular-nums">{{ clampProgress(row[column.key]) }}%</b>
                </span>
              </template>

              <template v-else-if="column.type === 'money'">
                <span class="mono-num">{{ formatMoney(row[column.key]) }}</span>
              </template>

              <template v-else-if="column.type === 'number'">
                <span class="mono-num">{{ formatNumber(row[column.key]) }}</span>
              </template>

              <template v-else-if="column.type === 'date'">
                <span class="mono-date">{{ row[column.key] || '—' }}</span>
              </template>

              <template v-else>
                <span
                  class="cell-text"
                  :class="{ 'is-empty': row[column.key] === undefined || row[column.key] === null || row[column.key] === '' }"
                  :title="String(row[column.key] ?? '')"
                >
                  {{ formatCellText(row[column.key]) }}
                </span>
              </template>
            </td>

            <td class="action-cell sticky-right">
              <button
                class="detail-btn"
                type="button"
                aria-label="查看详情"
                @click="$emit('open', row)"
              >
                <span>详情</span>
                <el-icon><ArrowRight /></el-icon>
              </button>
            </td>
          </tr>

          <tr v-if="!pagedRows.length">
            <td :colspan="visibleColumns.length + 2" class="empty-cell">
              <div class="empty-state">
                <div class="empty-icon">
                  <el-icon :size="26"><DocumentDelete /></el-icon>
                </div>
                <strong>{{ hasActiveFilter ? '没有符合筛选条件的记录' : '暂无业务记录' }}</strong>
                <span>{{ hasActiveFilter ? '尝试放宽关键词或筛选条件，或一键重置查看全部数据' : '点击下方按钮创建第一条台账记录，或通过 Excel 导入历史数据' }}</span>
                <div class="empty-actions">
                  <button v-if="hasActiveFilter" class="btn-secondary" type="button" @click="resetFilters">
                    重置全部筛选
                  </button>
                  <button v-else class="btn-primary" type="button" @click="$emit('create')">
                    <el-icon><Plus /></el-icon>
                    <span>新建记录</span>
                  </button>
                </div>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <footer class="ledger-footer">
      <div class="footer-info">
        <span class="tabular-nums">
          显示 <strong>{{ rangeStart }}–{{ rangeEnd }}</strong>，共 <strong>{{ filteredRows.length }}</strong> 条
        </span>
        <div class="page-size-select">
          <span>每页</span>
          <el-select v-model="currentPageSize" size="small" class="page-size-el">
            <el-option v-for="size in pageSizeOptions" :key="size" :label="`${size} 条`" :value="size" />
          </el-select>
        </div>
      </div>

      <div class="pagination" aria-label="分页导航">
        <button
          class="page-nav"
          type="button"
          :disabled="page <= 1"
          aria-label="上一页"
          @click="page--"
        >
          <el-icon><ArrowLeft /></el-icon>
        </button>

        <template v-for="(item, idx) in paginationItems" :key="`${item}-${idx}`">
          <span v-if="item === '...'" class="page-ellipsis">…</span>
          <button
            v-else
            type="button"
            class="tabular-nums"
            :class="{ active: page === item }"
            @click="page = item"
          >
            {{ item }}
          </button>
        </template>

        <button
          class="page-nav"
          type="button"
          :disabled="page >= pageCount"
          aria-label="下一页"
          @click="page++"
        >
          <el-icon><ArrowRight /></el-icon>
        </button>
      </div>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import {
  ArrowLeft,
  ArrowRight,
  CaretBottom,
  CaretTop,
  DocumentDelete,
  Download,
  EditPen,
  Grid,
  Plus,
  Refresh,
  Search,
  Setting,
  Sort,
  Switch,
  Upload,
} from '@element-plus/icons-vue'
import type { LedgerColumn, LedgerRow, LedgerView } from '@/types/ledger'
import { confirmAction } from '@/utils/feedback'
import { useQuerySync } from '@/composables/useQuerySync'
import { displayPersonInitials, displayPersonName } from '@/utils/personName'

const props = withDefaults(
  defineProps<{
    title: string
    subtitle: string
    rows: LedgerRow[]
    columns: LedgerColumn[]
    views?: LedgerView[]
    searchPlaceholder?: string
    pageSize?: number
    customExport?: boolean
    loading?: boolean
  }>(),
  {
    views: () => [{ label: '全部记录', value: 'all' }],
    searchPlaceholder: '搜索台账内容',
    pageSize: 8,
    customExport: false,
    loading: false,
  },
)

const emit = defineEmits<{
  create: []
  open: [row: LedgerRow]
  import: []
  export: []
  refresh: []
  update: [row: LedgerRow, key: string, value: unknown]
}>()

const query = ref('')
const statusFilter = ref('')
const personFilter = ref('')
const dateRange = ref<[string, string] | null>(null)
const columnSearch = ref('')
const activeView = ref(props.views[0]?.value || 'all')
const compact = ref(false)
const selectedIds = ref(new Set<string | number>())
const hiddenKeys = ref(new Set<string>())
const batchStatusOpen = ref(false)
const sortKey = ref('')
const sortDirection = ref<'asc' | 'desc'>('asc')
const page = ref(1)
const currentPageSize = ref(props.pageSize)
const hydrating = ref(true)
const editing = ref<{ rowId: string | number; key: string } | null>(null)
const editControl = ref<HTMLInputElement | HTMLSelectElement | Array<HTMLInputElement | HTMLSelectElement> | null>(null)

watch(
  () => props.pageSize,
  value => {
    currentPageSize.value = value
  },
)

watch(
  () => props.columns,
  () => {
    hiddenKeys.value = new Set()
  },
)

const pageSizeOptions = computed(() => {
  const base = [8, 10, 20, 50]
  if (!base.includes(props.pageSize)) base.push(props.pageSize)
  return base.sort((a, b) => a - b)
})

const visibleColumns = computed(() => props.columns.filter(col => !hiddenKeys.value.has(col.key)))
const filteredSettingColumns = computed(() => {
  const kw = columnSearch.value.trim().toLowerCase()
  if (!kw) return props.columns
  return props.columns.filter(col => col.label.toLowerCase().includes(kw))
})
const hasEditableColumns = computed(() => props.columns.some(col => col.editable))

const statusColumn = computed(() => props.columns.find(item => item.type === 'status'))
const statusOptions = computed(() => statusColumn.value?.options || [])

const personColumns = computed(() =>
  props.columns.filter(
    col => col.type === 'person' || ['owner', 'handler', 'requester'].includes(col.key),
  ),
)

const personOptions = computed(() => {
  const set = new Set<string>()
  for (const row of props.rows) {
    for (const col of personColumns.value) {
      const value = String(row[col.key] ?? '').trim()
      if (value) set.add(value)
    }
  }
  return Array.from(set).sort((a, b) => a.localeCompare(b, 'zh-CN'))
})

const dateColumn = computed(() =>
  props.columns.find(
    col => col.type === 'date' || /date$/i.test(col.key),
  ),
)

const dateFrom = computed(() => dateRange.value?.[0] || '')
const dateTo = computed(() => dateRange.value?.[1] || '')

const hasActiveFilter = computed(() =>
  Boolean(
    query.value.trim() ||
    statusFilter.value ||
    personFilter.value ||
    dateFrom.value ||
    dateTo.value ||
    activeView.value !== (props.views[0]?.value || 'all'),
  ),
)

const filteredRows = computed(() => {
  let result = [...props.rows]
  const term = query.value.trim().toLowerCase()
  if (term) {
    result = result.filter(row =>
      props.columns.some(column => String(row[column.key] ?? '').toLowerCase().includes(term)),
    )
  }
  if (statusFilter.value && statusColumn.value) {
    result = result.filter(row => String(row[statusColumn.value!.key]) === statusFilter.value)
  }
  if (personFilter.value && personColumns.value.length) {
    result = result.filter(row =>
      personColumns.value.some(col => String(row[col.key] ?? '').trim() === personFilter.value),
    )
  }
  if ((dateFrom.value || dateTo.value) && dateColumn.value) {
    const key = dateColumn.value.key
    result = result.filter(row => {
      const raw = String(row[key] ?? '').slice(0, 10)
      if (!raw) return false
      if (dateFrom.value && raw < dateFrom.value) return false
      if (dateTo.value && raw > dateTo.value) return false
      return true
    })
  }
  if (activeView.value !== 'all') {
    result = result.filter(row => String(row.view || row.status) === activeView.value)
  }
  if (sortKey.value) {
    const col = props.columns.find(c => c.key === sortKey.value)
    const isNum = col?.type === 'number' || col?.type === 'money' || col?.type === 'progress'
    const factor = sortDirection.value === 'asc' ? 1 : -1
    result.sort((a, b) => {
      if (isNum) {
        return ((Number(a[sortKey.value]) || 0) - (Number(b[sortKey.value]) || 0)) * factor
      }
      return (
        String(a[sortKey.value] ?? '').localeCompare(String(b[sortKey.value] ?? ''), 'zh-CN', {
          numeric: true,
        }) * factor
      )
    })
  }
  return result
})

const pageCount = computed(() => Math.max(1, Math.ceil(filteredRows.value.length / currentPageSize.value)))
const pagedRows = computed(() =>
  filteredRows.value.slice((page.value - 1) * currentPageSize.value, page.value * currentPageSize.value),
)
const rangeStart = computed(() => (filteredRows.value.length ? (page.value - 1) * currentPageSize.value + 1 : 0))
const rangeEnd = computed(() => Math.min(page.value * currentPageSize.value, filteredRows.value.length))

const allSelected = computed(
  () => pagedRows.value.length > 0 && pagedRows.value.every(row => selectedIds.value.has(row.id)),
)
const someSelected = computed(
  () => pagedRows.value.some(row => selectedIds.value.has(row.id)) && !allSelected.value,
)

const paginationItems = computed<Array<number | '...'>>(() => {
  const total = pageCount.value
  const current = page.value
  if (total <= 7) {
    return Array.from({ length: total }, (_, idx) => idx + 1)
  }
  const items: Array<number | '...'> = [1]
  if (current > 3) items.push('...')
  const start = Math.max(2, current - 1)
  const end = Math.min(total - 1, current + 1)
  for (let i = start; i <= end; i++) items.push(i)
  if (current < total - 2) items.push('...')
  items.push(total)
  return items
})

watch([query, statusFilter, personFilter, dateFrom, dateTo, activeView, currentPageSize], () => {
  if (hydrating.value) return
  page.value = 1
})

useQuerySync({
  q: { get: () => query.value, set: value => { query.value = value } },
  status: { get: () => statusFilter.value, set: value => { statusFilter.value = value } },
  person: { get: () => personFilter.value, set: value => { personFilter.value = value } },
  view: { get: () => activeView.value, set: value => { activeView.value = value || (props.views[0]?.value || 'all') }, empty: props.views[0]?.value || 'all' },
  page: { get: () => page.value, set: value => { page.value = Math.max(1, Number(value) || 1) }, empty: 1 },
  selected: {
    get: () => [...selectedIds.value].map(String).join(','),
    set: value => {
      selectedIds.value = new Set(value.split(',').filter(Boolean).map(id => {
        const matched = props.rows.find(row => String(row.id) === id)
        return matched ? matched.id : id
      }))
    },
  },
})
watch(pageCount, count => {
  if (page.value > count) page.value = count
})
watch(() => props.rows, rows => {
  if (!selectedIds.value.size) return
  selectedIds.value = new Set([...selectedIds.value].map(id => {
    const matched = rows.find(row => String(row.id) === String(id))
    return matched ? matched.id : id
  }))
})
onMounted(() => { hydrating.value = false })

function setSort(key: string) {
  if (sortKey.value === key) {
    if (sortDirection.value === 'asc') {
      sortDirection.value = 'desc'
    } else {
      sortKey.value = ''
      sortDirection.value = 'asc'
    }
  } else {
    sortKey.value = key
    sortDirection.value = 'asc'
  }
}

function toggleRow(id: string | number) {
  const copy = new Set(selectedIds.value)
  if (copy.has(id)) copy.delete(id)
  else copy.add(id)
  selectedIds.value = copy
}

function toggleAll() {
  const copy = new Set(selectedIds.value)
  if (allSelected.value) pagedRows.value.forEach(row => copy.delete(row.id))
  else pagedRows.value.forEach(row => copy.add(row.id))
  selectedIds.value = copy
}

function clearSelection() {
  selectedIds.value = new Set()
}

function toggleColumn(key: string) {
  const copy = new Set(hiddenKeys.value)
  if (copy.has(key)) {
    copy.delete(key)
  } else if (visibleColumns.value.length > 1) {
    copy.add(key)
  }
  hiddenKeys.value = copy
}

function resetColumns() {
  hiddenKeys.value = new Set()
}

function resetFilters() {
  query.value = ''
  statusFilter.value = ''
  personFilter.value = ''
  dateRange.value = null
  activeView.value = props.views[0]?.value || 'all'
}

async function applyBatchStatus(targetStatus: string) {
  if (!statusColumn.value) return
  const key = statusColumn.value.key
  const selectedRows = props.rows.filter(row => selectedIds.value.has(row.id) && String(row[key]) !== targetStatus)
  if (!selectedRows.length) {
    batchStatusOpen.value = false
    return
  }
  const label = statusOptions.value.find(item => item.value === targetStatus)?.label || targetStatus
  if (!await confirmAction({ title: '批量变更状态', message: `将把已选的 ${selectedRows.length} 条记录更新为「${label}」。确认继续？` })) return
  selectedRows.forEach(row => emit('update', row, key, targetStatus))
  batchStatusOpen.value = false
  clearSelection()
}

function columnStyle(column: LedgerColumn) {
  return {
    width: column.width ? `${column.width}px` : undefined,
    minWidth: column.minWidth ? `${column.minWidth}px` : undefined,
  }
}

function optionLabel(column: LedgerColumn, value: unknown) {
  return column.options?.find(item => item.value === String(value))?.label || String(value || '—')
}

function optionTone(column: LedgerColumn, value: unknown) {
  return column.options?.find(item => item.value === String(value))?.tone || 'neutral'
}

function initials(value: unknown) {
  return displayPersonInitials(String(value || ''))
}

function clampProgress(value: unknown) {
  const num = Number(value || 0)
  return Math.max(0, Math.min(100, Number.isFinite(num) ? Math.round(num) : 0))
}

function formatMoney(value: unknown) {
  if (value === undefined || value === null || value === '') return '—'
  const amount = Number(value)
  if (!Number.isFinite(amount)) return '—'
  return `¥${amount.toLocaleString('zh-CN', { minimumFractionDigits: 0, maximumFractionDigits: 2 })}`
}

function formatNumber(value: unknown) {
  if (value === undefined || value === null || value === '') return '—'
  const num = Number(value)
  if (!Number.isFinite(num)) return String(value)
  return num.toLocaleString('zh-CN')
}

function formatCellText(value: unknown) {
  if (value === undefined || value === null || value === '') return '—'
  return String(value)
}

async function startEdit(row: LedgerRow, column: LedgerColumn) {
  if (!column.editable) return
  editing.value = { rowId: row.id, key: column.key }
  await nextTick()
  const el = Array.isArray(editControl.value) ? editControl.value[0] : editControl.value
  el?.focus()
  if (el instanceof HTMLInputElement && el.type === 'text') {
    el.select()
  }
}

function commitEdit(row: LedgerRow, column: LedgerColumn, value: string) {
  if (!editing.value) return
  const parsed = column.type === 'number' || column.type === 'money' ? Number(value) : value
  editing.value = null
  if (String(row[column.key] ?? '') === String(parsed ?? '')) return
  emit('update', row, column.key, parsed)
}

function downloadCsv(targetRows: LedgerRow[], fileName: string) {
  const cols = visibleColumns.value
  const header = cols.map(column => `"${column.label.replaceAll('"', '""')}"`).join(',')
  const lines = targetRows.map(row =>
    cols
      .map(column => {
        const raw = column.type === 'status' ? optionLabel(column, row[column.key]) : row[column.key]
        return `"${String(raw ?? '').replaceAll('"', '""')}"`
      })
      .join(','),
  )
  const blob = new Blob([`\ufeff${[header, ...lines].join('\n')}`], {
    type: 'text/csv;charset=utf-8',
  })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `${fileName}.csv`
  link.click()
  URL.revokeObjectURL(url)
}

function exportSelectedCsv() {
  const selectedRows = filteredRows.value.filter(row => selectedIds.value.has(row.id))
  if (!selectedRows.length) return
  downloadCsv(selectedRows, `${props.title}-已选${selectedRows.length}条`)
}

function handleExport() {
  if (props.customExport) {
    emit('export')
    return
  }
  downloadCsv(filteredRows.value, props.title)
}
</script>

<style scoped>
.smart-ledger {
  overflow: hidden;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  background: var(--color-surface);
  box-shadow: var(--shadow-card);
}

/* ── Header ── */
.ledger-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 20px 24px 16px;
}

.head-copy {
  min-width: 0;
}

.title-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.title-row h2 {
  margin: 0;
  color: var(--color-text);
  font-size: 18px;
  font-weight: var(--weight-semibold);
  letter-spacing: -0.015em;
}

.count-pill {
  padding: 2px 9px;
  border: 1px solid rgba(0, 88, 109, 0.12);
  border-radius: 999px;
  color: var(--linsy-immersive);
  font-size: 12px;
  font-weight: var(--weight-medium);
  background: var(--linsy-immersive-soft);
}

.ledger-head p {
  margin: 5px 0 0;
  color: var(--color-text-secondary);
  font-size: 13px;
  line-height: 1.5;
}

.head-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.btn-secondary,
.btn-primary {
  height: 36px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 0 14px;
  border-radius: var(--radius-sm);
  font-size: 13px;
  font-weight: var(--weight-medium);
  white-space: nowrap;
  cursor: pointer;
  transition: background-color var(--motion-fast), border-color var(--motion-fast), color var(--motion-fast), box-shadow var(--motion-fast);
}

.btn-secondary {
  border: 1px solid var(--color-border-strong);
  color: var(--color-text);
  background: var(--color-surface);
}

.btn-secondary:hover {
  border-color: var(--linsy-immersive);
  color: var(--linsy-immersive);
  background: var(--color-surface-soft);
}

.btn-primary {
  border: 1px solid var(--linsy-immersive);
  color: #ffffff;
  background: var(--linsy-immersive);
  box-shadow: 0 4px 12px rgba(0, 88, 109, 0.16);
}

.btn-primary:hover {
  border-color: var(--linsy-immersive-hover);
  background: var(--linsy-immersive-hover);
  box-shadow: 0 6px 16px rgba(0, 88, 109, 0.22);
}

/* ── View Tabs ── */
.view-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  min-width: 0;
  padding: 0 24px;
  border-bottom: 1px solid var(--color-border);
}

.saved-views {
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
  gap: 20px;
  overflow-x: auto;
  overflow-y: hidden;
  scrollbar-width: none;
  overscroll-behavior-inline: contain;
}

.saved-views::-webkit-scrollbar {
  display: none;
}

.saved-views button {
  position: relative;
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 11px 2px;
  border: 0;
  color: var(--color-text-secondary);
  font-size: 13px;
  font-weight: var(--weight-medium);
  white-space: nowrap;
  background: transparent;
  cursor: pointer;
  transition: color var(--motion-fast);
}

.saved-views button:hover {
  color: var(--color-text);
}

.saved-views button.active {
  color: var(--linsy-immersive);
  font-weight: var(--weight-semibold);
}

.saved-views button.active::after {
  content: '';
  position: absolute;
  right: 0;
  bottom: -1px;
  left: 0;
  height: 2px;
  border-radius: 2px 2px 0 0;
  background: var(--linsy-immersive);
}

.saved-views em {
  padding: 1px 6px;
  border-radius: 999px;
  color: var(--color-text-tertiary);
  font-size: 12px;
  font-style: normal;
  font-weight: var(--weight-medium);
  background: var(--color-surface-muted);
}

.saved-views button.active em {
  color: var(--linsy-immersive);
  background: var(--linsy-immersive-soft);
}

.edit-tip {
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: var(--color-text-tertiary);
  font-size: 12px;
  white-space: nowrap;
}

/* ── Toolbar ── */
.toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  padding: 12px 24px;
  border-bottom: 1px solid var(--color-border);
  background: var(--color-surface-soft);
}

.ledger-search-input {
  width: min(280px, 100%);
}

.ledger-filter-select {
  width: 148px;
}

.ledger-filter-select.person-select {
  width: 158px;
}

.ledger-date-picker {
  width: 248px !important;
}

.page-size-el {
  width: 86px;
}

.popper-empty {
  padding: 16px 8px;
  text-align: center;
  color: var(--color-text-tertiary);
  font-size: 12px;
}

.reset-filter-btn {
  height: 36px;
  padding: 0 10px;
  border: 0;
  border-radius: var(--radius-sm);
  color: var(--linsy-accent-text);
  font-size: 12px;
  font-weight: var(--weight-medium);
  background: transparent;
  cursor: pointer;
}

.reset-filter-btn:hover {
  background: var(--linsy-immersive-soft);
}

.toolbar-spacer {
  flex: 1;
}

.toolbar-tools {
  display: flex;
  align-items: center;
  gap: 6px;
}

.icon-button {
  position: relative;
  width: 36px;
  height: 36px;
  display: grid;
  place-items: center;
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-sm);
  color: var(--color-text-secondary);
  background: var(--color-surface);
  cursor: pointer;
  transition: border-color var(--motion-fast), color var(--motion-fast), background-color var(--motion-fast);
}

.icon-button:hover {
  border-color: var(--linsy-immersive);
  color: var(--linsy-immersive);
}

.icon-button.active {
  border-color: rgba(0, 88, 109, 0.3);
  color: var(--linsy-immersive);
  background: var(--linsy-immersive-soft);
}

.tool-badge {
  position: absolute;
  top: -5px;
  right: -5px;
  min-width: 16px;
  height: 16px;
  padding: 0 4px;
  border-radius: 999px;
  color: #ffffff;
  font-size: 12px;
  font-style: normal;
  font-weight: var(--weight-semibold);
  line-height: 16px;
  text-align: center;
  background: var(--linsy-immersive);
}

.spinning {
  animation: spin 0.9s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

/* ── Batch Bar ── */
.batch-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 9px 24px;
  border-bottom: 1px solid rgba(0, 88, 109, 0.14);
  color: var(--linsy-immersive-deep);
  font-size: 13px;
  background: #edf8f6;
}

.batch-left {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.batch-count strong {
  color: var(--linsy-immersive);
  font-weight: var(--weight-semibold);
}

.batch-btn {
  height: 30px;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 0 11px;
  border: 1px solid rgba(0, 88, 109, 0.22);
  border-radius: 7px;
  color: var(--linsy-immersive);
  font-size: 12px;
  font-weight: var(--weight-medium);
  background: #ffffff;
  cursor: pointer;
  transition: background-color var(--motion-fast), border-color var(--motion-fast);
}

.batch-btn:hover {
  border-color: var(--linsy-immersive);
  background: var(--linsy-immersive-soft);
}

.batch-clear {
  border: 0;
  padding: 4px 8px;
  border-radius: 6px;
  color: var(--color-text-secondary);
  font-size: 12px;
  background: transparent;
  cursor: pointer;
}

.batch-clear:hover {
  color: var(--color-text);
  background: rgba(0, 88, 109, 0.08);
}

.batch-slide-enter-active,
.batch-slide-leave-active {
  transition: opacity 0.16s ease, transform 0.16s ease;
}

.batch-slide-enter-from,
.batch-slide-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

/* ── Table Shell ── */
.table-shell {
  width: 100%;
  overflow-x: auto;
  overflow-y: hidden;
  scrollbar-width: thin;
  scrollbar-color: rgba(0, 88, 109, 0.24) transparent;
}

.table-shell::-webkit-scrollbar {
  height: 8px;
}

.table-shell::-webkit-scrollbar-track {
  background: transparent;
}

.table-shell::-webkit-scrollbar-thumb {
  border: 2px solid transparent;
  border-radius: 999px;
  background: rgba(0, 88, 109, 0.24);
  background-clip: padding-box;
}

.table-shell table {
  width: 100%;
  min-width: 980px;
  border-collapse: separate;
  border-spacing: 0;
  table-layout: fixed;
}

.table-shell th {
  height: 44px;
  padding: 0 14px;
  border-bottom: 1px solid var(--color-border);
  color: var(--color-text-secondary);
  font-size: 12px;
  font-weight: var(--weight-semibold);
  text-align: left;
  background: var(--color-surface-soft);
  user-select: none;
}

.table-shell th.sortable {
  cursor: pointer;
}

.table-shell th.sortable:hover {
  color: var(--linsy-immersive);
}

.table-shell th.is-sorted {
  color: var(--linsy-immersive);
}

.th-inner {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.table-shell th.align-right .th-inner {
  width: 100%;
  justify-content: flex-end;
}

.sort-indicator {
  display: inline-flex;
  align-items: center;
  opacity: 0.4;
  font-size: 12px;
}

.sort-indicator.asc,
.sort-indicator.desc {
  color: var(--linsy-immersive);
  opacity: 1;
}

.table-shell td {
  height: 54px;
  padding: 10px 14px;
  border-bottom: 1px solid #edf2f2;
  color: var(--color-text);
  font-size: 13px;
  line-height: 1.5;
  background: var(--color-surface);
  transition: background-color var(--motion-fast);
}

.table-shell.compact td {
  height: 42px;
  padding: 6px 14px;
}

.table-shell td.align-right {
  text-align: right;
}

.table-shell tbody tr:hover td {
  background: #f5fbf9;
}

.table-shell tbody tr.selected td {
  background: #edf8f6;
}

/* Sticky Left Checkbox & Sticky Right Action */
.check-cell {
  width: 46px;
  text-align: center !important;
  padding-left: 12px !important;
  padding-right: 12px !important;
}

.check-cell input {
  width: 15px;
  height: 15px;
  accent-color: var(--linsy-immersive);
  cursor: pointer;
}

.sticky-left {
  position: sticky;
  left: 0;
  z-index: 2;
  box-shadow: 1px 0 0 var(--color-border);
}

.action-cell {
  width: 82px;
  text-align: center !important;
  padding-left: 10px !important;
  padding-right: 12px !important;
}

.sticky-right {
  position: sticky;
  right: 0;
  z-index: 2;
  box-shadow: -6px 0 12px -8px rgba(15, 38, 46, 0.14), -1px 0 0 var(--color-border);
}

.detail-btn {
  height: 28px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 3px;
  padding: 0 9px;
  border: 1px solid rgba(0, 88, 109, 0.14);
  border-radius: 7px;
  color: var(--linsy-immersive);
  font-size: 12px;
  font-weight: var(--weight-medium);
  background: var(--linsy-immersive-soft);
  cursor: pointer;
  transition: background-color var(--motion-fast), border-color var(--motion-fast), color var(--motion-fast);
}

.detail-btn:hover {
  border-color: var(--linsy-immersive);
  color: #ffffff;
  background: var(--linsy-immersive);
}

/* Cell Content Types */
.cell-text {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cell-text.is-empty,
.cell-muted {
  color: var(--color-text-tertiary);
}

.wrap .cell-text {
  display: -webkit-box;
  white-space: normal;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 3;
}

.mono-num,
.mono-date {
  font-family: var(--font-mono);
  font-variant-numeric: tabular-nums;
}

.mono-num {
  font-weight: var(--weight-medium);
  color: var(--color-text);
}

.mono-date {
  color: var(--color-text-secondary);
  font-size: 12px;
}

.editable {
  cursor: text;
}

.editable:hover:not(.editing) {
  box-shadow: inset 0 0 0 1px rgba(0, 88, 109, 0.28);
  border-radius: 4px;
}

.inline-editor {
  width: 100%;
  min-height: 32px;
  padding: 4px 8px;
  border: 1.5px solid var(--linsy-immersive);
  border-radius: 6px;
  outline: 0;
  color: var(--color-text);
  font: inherit;
  font-size: 13px;
  background: #ffffff;
  box-shadow: 0 0 0 3px rgba(0, 88, 109, 0.1);
}

/* Status Chip */
.status-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: var(--weight-medium);
  line-height: 1.3;
  white-space: nowrap;
}

.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
}

.status-chip.success {
  color: var(--color-success);
  background: var(--color-success-soft);
}

.status-chip.warning {
  color: var(--color-warning);
  background: var(--color-warning-soft);
}

.status-chip.danger {
  color: var(--color-danger);
  background: var(--color-danger-soft);
}

.status-chip.info {
  color: var(--color-info);
  background: var(--color-info-soft);
}

.status-chip.neutral {
  color: var(--color-text-secondary);
  background: var(--color-surface-muted);
}

/* Person Chip */
.person {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  max-width: 100%;
}

.person i {
  width: 24px;
  height: 24px;
  flex-shrink: 0;
  display: grid;
  place-items: center;
  border-radius: 7px;
  color: var(--linsy-immersive);
  font-size: 12px;
  font-style: normal;
  font-weight: var(--weight-semibold);
  background: var(--linsy-immersive-soft);
}

.person-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* Progress Cell */
.progress-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}

.progress-track {
  flex: 1;
  min-width: 52px;
  height: 6px;
  overflow: hidden;
  border-radius: 999px;
  background: var(--color-surface-muted);
}

.progress-track em {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, var(--linsy-immersive), var(--linsy-vitality-strong));
}

.progress-cell b {
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: var(--weight-medium);
  color: var(--color-text-secondary);
}

/* Skeleton Loader */
.table-skeleton {
  padding: 16px 24px;
  display: grid;
  gap: 12px;
}

.skeleton-row {
  display: grid;
  grid-template-columns: 24px 120px 1fr 160px 90px;
  gap: 16px;
  align-items: center;
  padding: 10px 0;
  border-bottom: 1px solid #edf2f2;
}

.sk-box {
  display: block;
  height: 14px;
  border-radius: 6px;
  background: linear-gradient(90deg, #edf3f3 25%, #f6fafa 50%, #edf3f3 75%);
  background-size: 200% 100%;
  animation: shimmer 1.4s ease infinite;
}

.sk-check {
  width: 16px;
  height: 16px;
}

@keyframes shimmer {
  0% {
    background-position: 200% 0;
  }
  100% {
    background-position: -200% 0;
  }
}

/* Empty State */
.empty-cell {
  padding: 48px 24px !important;
  text-align: center !important;
  background: var(--color-surface) !important;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}

.empty-icon {
  width: 52px;
  height: 52px;
  display: grid;
  place-items: center;
  border-radius: 14px;
  color: var(--color-text-tertiary);
  background: var(--color-surface-soft);
}

.empty-state strong {
  color: var(--color-text);
  font-size: 14px;
  font-weight: var(--weight-semibold);
}

.empty-state span {
  max-width: 400px;
  color: var(--color-text-tertiary);
  font-size: 13px;
}

.empty-actions {
  margin-top: 8px;
}

/* ── Footer & Pagination ── */
.ledger-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 12px 24px;
  border-top: 1px solid var(--color-border);
  color: var(--color-text-secondary);
  font-size: 13px;
  background: var(--color-surface-soft);
}

.footer-info {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
}

.footer-info strong {
  color: var(--color-text);
  font-weight: var(--weight-semibold);
}

.page-size-select {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--color-text-tertiary);
  font-size: 12px;
}

.page-size-select select {
  height: 28px;
  padding: 0 8px;
  border: 1px solid var(--color-border-strong);
  border-radius: 6px;
  color: var(--color-text);
  font-size: 12px;
  background: var(--color-surface);
  cursor: pointer;
}

.pagination {
  display: flex;
  align-items: center;
  gap: 4px;
}

.pagination button {
  min-width: 30px;
  height: 30px;
  padding: 0 6px;
  display: inline-grid;
  place-items: center;
  border: 1px solid var(--color-border-strong);
  border-radius: 7px;
  color: var(--color-text-secondary);
  font-size: 12px;
  font-weight: var(--weight-medium);
  background: var(--color-surface);
  cursor: pointer;
  transition: border-color var(--motion-fast), color var(--motion-fast), background-color var(--motion-fast);
}

.pagination button:hover:not(:disabled):not(.active) {
  border-color: var(--linsy-immersive);
  color: var(--linsy-immersive);
}

.pagination button.active {
  border-color: var(--linsy-immersive);
  color: #ffffff;
  background: var(--linsy-immersive);
}

.pagination button:disabled {
  opacity: 0.38;
  cursor: not-allowed;
}

.page-ellipsis {
  padding: 0 4px;
  color: var(--color-text-tertiary);
  font-size: 12px;
}

/* ── Popover Contents ── */
.popper-panel {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.popper-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-bottom: 6px;
  border-bottom: 1px solid var(--color-border);
}

.popper-head strong {
  color: var(--color-text);
  font-size: 12px;
  font-weight: var(--weight-semibold);
}

.popper-head button {
  border: 0;
  padding: 0;
  color: var(--linsy-accent-text);
  font-size: 12px;
  background: transparent;
  cursor: pointer;
}

.popper-list {
  display: grid;
  gap: 2px;
  max-height: 240px;
  overflow-y: auto;
}

.popper-item {
  width: 100%;
  height: 34px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 8px;
  border: 0;
  border-radius: 7px;
  color: var(--color-text);
  font-size: 13px;
  text-align: left;
  background: transparent;
  cursor: pointer;
}

.popper-item:hover {
  background: var(--color-surface-soft);
}

.popper-item.active {
  color: var(--linsy-immersive);
  font-weight: var(--weight-medium);
  background: var(--linsy-immersive-soft);
}

.mini-person {
  display: inline-flex;
  align-items: center;
  gap: 7px;
}

.mini-person i {
  width: 20px;
  height: 20px;
  display: grid;
  place-items: center;
  border-radius: 6px;
  color: var(--linsy-immersive);
  font-size: 12px;
  font-style: normal;
  font-weight: var(--weight-semibold);
  background: var(--linsy-immersive-soft);
}

.date-range-fields {
  display: grid;
  gap: 10px;
}

.date-range-fields label {
  display: grid;
  gap: 4px;
}

.date-range-fields span {
  color: var(--color-text-secondary);
  font-size: 12px;
}

.date-range-fields input {
  height: 34px;
  padding: 0 10px;
  border: 1px solid var(--color-border-strong);
  border-radius: 7px;
  color: var(--color-text);
  font: inherit;
  font-size: 13px;
  background: var(--color-surface);
}

.col-check-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 8px;
  border-radius: 7px;
  color: var(--color-text);
  font-size: 13px;
  cursor: pointer;
}

.col-check-item:hover {
  background: var(--color-surface-soft);
}

.col-check-item.disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.col-check-item input {
  accent-color: var(--linsy-immersive);
}

/* ── Responsive ── */
@media (max-width: 820px) {
  .ledger-head {
    flex-direction: column;
    align-items: flex-start;
  }

  .head-actions {
    width: 100%;
  }

  .head-actions button {
    flex: 1;
  }

  .edit-tip {
    display: none;
  }

  .ledger-search {
    width: 100%;
  }

  .ledger-footer {
    flex-direction: column;
    align-items: flex-start;
  }
}

@media (max-width: 520px) {
  .ledger-head,
  .view-bar,
  .toolbar,
  .ledger-footer {
    padding-left: 16px;
    padding-right: 16px;
  }

  .page-size-select {
    display: none;
  }
}
</style>
