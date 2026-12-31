<template>
  <div class="gantt-shell">
    <header class="gantt-toolbar">
      <div>
        <h3>项目规划甘特图</h3>
        <p>按计划上线月份排列项目。规划中落在计划月；开发中、试运行从当前月延伸到计划月；逾期未上线会标红。</p>
      </div>
      <div class="gantt-tools">
        <div class="year-switch" role="tablist" aria-label="规划年份">
          <button v-for="item in yearOptions" :key="item.value" type="button" :class="{ active: yearFilter === item.value }" @click="yearFilter = item.value">{{ item.label }}</button>
        </div>
        <div class="gantt-legend" aria-label="状态图例">
          <span><i class="planning"></i>规划中</span>
          <span><i class="developing"></i>开发中</span>
          <span><i class="trial"></i>试运行</span>
          <span><i class="running"></i>已上线</span>
          <span><i class="overdue"></i>逾期未上线</span>
        </div>
      </div>
    </header>

    <div class="gantt-summary" aria-label="规划月份概览">
      <article><span>已排期</span><strong>{{ yearScheduledCount }}</strong><small>{{ months.length }} 个规划月份</small></article>
      <article><span>本月计划上线</span><strong>{{ monthCount(todayMonth) }}</strong><small>{{ monthLabel(todayMonth) }}</small></article>
      <article><span>逾期未上线</span><strong>{{ yearOverdueCount }}</strong><small>计划月已过且尚未实际上线</small></article>
      <article><span>未排期</span><strong>{{ unscheduledRows.length }}</strong><small>缺少计划上线日期</small></article>
    </div>

    <div v-if="!visibleRows.length" class="gantt-empty">当前筛选下没有可展示的项目</div>
    <div v-else class="gantt-scroll">
      <div class="gantt-board" :style="{ '--month-count': String(months.length) }">
        <div class="gantt-head">
          <div class="gantt-meta">项目</div>
          <div class="gantt-months">
            <span v-for="month in months" :key="month.key" :class="{ current: month.key === todayMonth, busy: month.count > 0 }">
              <em>{{ month.year }}</em>
              <b>{{ month.label }}</b>
              <small>{{ month.count }} 项</small>
            </span>
          </div>
        </div>

        <section v-for="group in groupedRows" :key="group.category" class="gantt-group">
          <header>
            <strong>{{ group.category }}</strong>
            <span>{{ group.rows.length }} 个项目</span>
          </header>
          <button
            v-for="row in group.rows"
            :key="row.project.id"
            type="button"
            class="gantt-row"
            :class="{ active: selectedId === row.project.id, overdue: row.overdue }"
            :title="row.hint"
            @click="$emit('select', row.project.id)"
          >
            <div class="gantt-meta">
              <div>
                <span class="code">{{ row.project.code }}</span>
                <strong>{{ row.project.name }}</strong>
                <small>{{ row.project.owner }}{{ row.project.planPriority ? ` · ${row.project.planPriority}` : '' }} · {{ statusLabel(row.project.status) }} · {{ row.dateLabel }}</small>
              </div>
            </div>
            <div class="gantt-track">
              <i v-for="month in months" :key="month.key" :class="{ current: month.key === todayMonth }"></i>
              <span v-if="row.bar" class="gantt-bar" :class="[row.project.status, { overdue: row.overdue, milestone: row.milestone }]" :style="row.bar">
                <b>{{ row.barLabel }}</b>
                <i :style="{ width: `${row.project.progress}%` }"></i>
              </span>
              <span v-else class="gantt-out">不在当前年份</span>
            </div>
          </button>
        </section>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import type { ModelProject, ProjectStatus } from '@/api/modelProjects'

const props = defineProps<{
  projects: ModelProject[]
  selectedId?: string
}>()

defineEmits<{ select: [id: string] }>()

const STATUS_LABEL: Record<ProjectStatus, string> = {
  planning: '规划中',
  developing: '开发中',
  trial: '试运行',
  running: '正常运行',
  maintenance: '待维护',
  disabled: '已停用',
}

const yearFilter = ref('all')
const todayMonth = monthKey(new Date())

const yearOptions = computed(() => {
  const years = [...new Set(props.projects.flatMap(project => [project.plannedOnlineDate, project.actualOnlineDate].filter(Boolean).map(value => value.slice(0, 4))))].sort()
  return [{ label: '全部年份', value: 'all' }, ...years.map(year => ({ label: `${year}年`, value: year }))]
})

const scheduledRows = computed(() => props.projects.filter(project => project.plannedOnlineDate || project.actualOnlineDate))
const unscheduledRows = computed(() => props.projects.filter(project => !project.plannedOnlineDate && !project.actualOnlineDate))
const yearScheduledCount = computed(() => yearFilter.value === 'all' ? scheduledRows.value.length : scheduledRows.value.filter(project => monthKey(project.plannedOnlineDate || project.actualOnlineDate).startsWith(yearFilter.value) || (scheduleOf(project)?.span || []).some(key => key.startsWith(yearFilter.value))).length)
const yearOverdueCount = computed(() => scheduledRows.value.filter(project => isOverdue(project) && (yearFilter.value === 'all' || (scheduleOf(project)?.span || []).some(key => key.startsWith(yearFilter.value)))).length)

const rangeMonths = computed(() => {
  const keys = scheduledRows.value.flatMap(project => scheduleOf(project)?.span || [])
  if (!keys.length) return [todayMonth]
  const start = keys.reduce((min, key) => key < min ? key : min)
  const end = keys.reduce((max, key) => key > max ? key : max)
  return enumerateMonths(start, end)
})

const months = computed(() => {
  const source = yearFilter.value === 'all' ? rangeMonths.value : rangeMonths.value.filter(key => key.startsWith(yearFilter.value))
  const keys = source.length ? source : enumerateMonths(`${yearFilter.value}-01`, `${yearFilter.value}-12`)
  return keys.map(key => ({
    key,
    year: key.slice(0, 4),
    label: `${Number(key.slice(5))}月`,
    count: monthCount(key),
  }))
})

const visibleRows = computed(() => {
  const monthSet = new Set(months.value.map(item => item.key))
  const scheduled = scheduledRows.value
    .map(project => toRow(project, monthSet))
    .filter(row => yearFilter.value === 'all' || row.intersects)
  const unscheduled = yearFilter.value === 'all' ? unscheduledRows.value.map(project => toRow(project, monthSet)) : []
  return [...scheduled, ...unscheduled]
})

const groupedRows = computed(() => {
  const map = new Map<string, typeof visibleRows.value>()
  for (const row of visibleRows.value) {
    const category = row.project.ledgerCategory || '未分类'
    const list = map.get(category) || []
    list.push(row)
    map.set(category, list)
  }
  return [...map.entries()]
    .sort((a, b) => a[0].localeCompare(b[0], 'zh-CN'))
    .map(([category, rows]) => ({
      category,
      rows: rows.sort((a, b) => (a.sortKey || '9999-99').localeCompare(b.sortKey || '9999-99') || a.project.code.localeCompare(b.project.code)),
    }))
})

function statusLabel(status: ProjectStatus) {
  return STATUS_LABEL[status] || status
}

function monthKey(value: Date | string) {
  if (typeof value === 'string') return value.slice(0, 7)
  return `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, '0')}`
}

function monthLabel(key: string) {
  return `${key.slice(0, 4)}年${Number(key.slice(5))}月`
}

function enumerateMonths(start: string, end: string) {
  const keys: string[] = []
  let year = Number(start.slice(0, 4))
  let month = Number(start.slice(5))
  const endYear = Number(end.slice(0, 4))
  const endMonth = Number(end.slice(5))
  while (year < endYear || (year === endYear && month <= endMonth)) {
    keys.push(`${year}-${String(month).padStart(2, '0')}`)
    month += 1
    if (month > 12) {
      month = 1
      year += 1
    }
  }
  return keys
}

function isOverdue(project: ModelProject) {
  const planned = project.plannedOnlineDate ? monthKey(project.plannedOnlineDate) : ''
  return Boolean(planned && planned < todayMonth && !project.actualOnlineDate && project.status !== 'running' && project.status !== 'disabled')
}

function scheduleOf(project: ModelProject) {
  const planned = project.plannedOnlineDate ? monthKey(project.plannedOnlineDate) : ''
  const actual = project.actualOnlineDate ? monthKey(project.actualOnlineDate) : ''
  if (!planned && !actual) return null
  let start = planned || actual
  let end = actual || planned
  if (planned && actual) {
    start = planned < actual ? planned : actual
    end = planned > actual ? planned : actual
  } else if (planned && !actual && project.status !== 'planning' && project.status !== 'running' && project.status !== 'disabled') {
    start = planned < todayMonth ? planned : todayMonth
    end = planned > todayMonth ? planned : todayMonth
  } else if (isOverdue(project)) {
    start = planned
    end = todayMonth
  }
  return { start, end, planned, actual, span: enumerateMonths(start, end), overdue: isOverdue(project) }
}

function monthCount(key: string) {
  return scheduledRows.value.filter(project => monthKey(project.plannedOnlineDate || project.actualOnlineDate) === key).length
}

function toRow(project: ModelProject, monthSet: Set<string>) {
  const schedule = scheduleOf(project)
  const first = months.value[0]?.key
  const last = months.value.at(-1)?.key
  if (!schedule || !first || !last) {
    return {
      project,
      bar: null,
      intersects: false,
      overdue: false,
      milestone: false,
      sortKey: '',
      dateLabel: '未排期',
      barLabel: '',
      hint: `${project.code} ${project.name} · 尚未填写计划上线日期`,
    }
  }
  const visibleStart = schedule.start < first ? first : schedule.start
  const visibleEnd = schedule.end > last ? last : schedule.end
  const intersects = [...monthSet].some(key => key >= schedule.start && key <= schedule.end)
  const startIndex = months.value.findIndex(item => item.key === visibleStart)
  const endIndex = months.value.findIndex(item => item.key === visibleEnd)
  const count = months.value.length || 1
  const bar = intersects && startIndex >= 0 && endIndex >= 0
    ? { left: `${(startIndex / count) * 100}%`, width: `${((endIndex - startIndex + 1) / count) * 100}%` }
    : null
  const dateLabel = project.actualOnlineDate
    ? `实际 ${monthLabel(monthKey(project.actualOnlineDate))}`
    : `计划 ${monthLabel(monthKey(project.plannedOnlineDate))}`
  return {
    project,
    bar,
    intersects,
    overdue: schedule.overdue,
    milestone: schedule.start === schedule.end,
    sortKey: schedule.start,
    dateLabel,
    barLabel: schedule.overdue ? '逾期' : (project.progress ? `${project.progress}%` : monthLabel(schedule.end).replace(/^\d+年/, '')),
    hint: `${project.code} ${project.name} · ${statusLabel(project.status)} · 计划上线 ${project.plannedOnlineDate || '未填'} · 实际上线 ${project.actualOnlineDate || '未上线'}`,
  }
}
</script>

<style scoped>
.gantt-shell{display:grid;gap:14px;padding:16px}
.gantt-toolbar{display:flex;align-items:flex-start;justify-content:space-between;gap:16px}
.gantt-toolbar h3{margin:0;font-size:16px}
.gantt-toolbar p{max-width:720px;margin:6px 0 0;color:var(--color-text-secondary);font-size:12px;line-height:1.6}
.gantt-tools{display:flex;flex-wrap:wrap;justify-content:flex-end;gap:10px}
.year-switch{display:flex;padding:3px;border-radius:9px;background:#eef5f3}
.year-switch button{padding:6px 10px;border:0;border-radius:7px;color:var(--color-text-secondary);font-size:12px;background:transparent;cursor:pointer}
.year-switch button.active{color:var(--linsy-immersive);font-weight:700;background:white;box-shadow:0 1px 2px rgba(0,60,72,.08)}
.year-switch button:focus-visible,.gantt-row:focus-visible{outline:2px solid var(--linsy-vitality-strong);outline-offset:2px}
.gantt-legend{display:flex;flex-wrap:wrap;align-items:center;gap:10px;color:var(--color-text-secondary);font-size:12px}
.gantt-legend span{display:flex;align-items:center;gap:5px}
.gantt-legend i,.gantt-bar{border-radius:6px}
.gantt-legend i{width:10px;height:10px}
.planning{background:#8ca3d5}
.developing{background:#e9b84d}
.trial{background:#6ea8d8}
.running{background:#31b79f}
.overdue,.gantt-legend i.overdue{background:#df7373}
.gantt-summary{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
.gantt-summary article{padding:12px 14px;border:1px solid var(--color-border);border-radius:12px;background:#f7fbfa}
.gantt-summary span,.gantt-summary strong,.gantt-summary small{display:block}
.gantt-summary span{color:var(--color-text-secondary);font-size:12px}
.gantt-summary strong{margin:4px 0;font-size:22px;font-variant-numeric:tabular-nums}
.gantt-summary small{color:var(--color-text-tertiary);font-size:12px}
.gantt-empty{padding:40px 16px;text-align:center;color:var(--color-text-tertiary);font-size:13px}
.gantt-scroll{overflow:auto;max-height:min(720px,calc(100vh - 280px));border:1px solid var(--color-border);border-radius:14px;background:white}
.gantt-board{min-width:calc(340px + var(--month-count) * 76px)}
.gantt-head,.gantt-row{display:grid;grid-template-columns:340px minmax(0,1fr)}
.gantt-head{position:sticky;top:0;z-index:3;border-bottom:1px solid var(--color-border);background:#f7faf9}
.gantt-meta{position:sticky;left:0;z-index:2;display:flex;align-items:center;padding:10px 12px;border-right:1px solid var(--color-border);background:inherit}
.gantt-head .gantt-meta{color:var(--color-text-secondary);font-size:12px;font-weight:650;background:#f7faf9}
.gantt-months,.gantt-track{display:grid;grid-template-columns:repeat(var(--month-count),minmax(76px,1fr))}
.gantt-months span{display:grid;justify-items:center;gap:2px;padding:8px 4px;border-left:1px solid #edf2f1;color:var(--color-text-secondary);font-size:12px}
.gantt-months em{color:var(--color-text-tertiary);font-size: 12px;font-style:normal}
.gantt-months b{font-size:13px}
.gantt-months small{color:var(--color-text-tertiary);font-size: 12px}
.gantt-months span.current{background:#e8fbf6;color:var(--linsy-immersive)}
.gantt-months span.busy small{color:var(--linsy-immersive);font-weight:700}
.gantt-group>header{display:flex;align-items:center;gap:8px;padding:8px 12px;border-top:1px solid var(--color-border);border-left:3px solid var(--linsy-vitality-strong);background:#f3f9f8}
.gantt-group>header strong{font-size:13px}
.gantt-group>header span{color:var(--color-text-tertiary);font-size:12px}
.gantt-row{width:100%;padding:0;border:0;border-bottom:1px solid #edf1f0;color:var(--color-text);text-align:left;background:white;cursor:pointer}
.gantt-row:hover,.gantt-row.active{background:#f4fbf8}
.gantt-row.active{box-shadow:inset 3px 0 0 #128f78}
.gantt-row.overdue{background:#fff8f7}
.gantt-row .gantt-meta>div{min-width:0}
.gantt-row .code{margin-right:6px;color:var(--linsy-immersive);font-size:12px;font-weight:700}
.gantt-row strong,.gantt-row small{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.gantt-row strong{font-size:13px}
.gantt-row small{display:block;margin-top:3px;color:var(--color-text-tertiary);font-size: 12px}
.gantt-track{position:relative;min-height:52px;align-items:stretch}
.gantt-track>i{border-left:1px solid #f1f5f4}
.gantt-track>i.current{background:rgba(58,239,208,.08)}
.gantt-bar{position:absolute;top:14px;z-index:1;display:flex;align-items:center;justify-content:flex-end;height:24px;overflow:hidden;padding:0 8px;color:white}
.gantt-bar.planning{background:#8ca3d5}
.gantt-bar.developing{background:#e0a93a}
.gantt-bar.trial{background:#5b97cc}
.gantt-bar.running,.gantt-bar.disabled{background:#2eae97}
.gantt-bar.maintenance{background:#d86b6b}
.gantt-bar.overdue{background:#d76565}
.gantt-bar.milestone{border-radius:999px}
.gantt-bar b{position:relative;z-index:1;font-size: 12px;font-weight:700}
.gantt-bar>i{position:absolute;inset:0 auto 0 0;background:rgba(255,255,255,.22)}
.gantt-out{position:absolute;inset:0;display:grid;place-items:center;color:var(--color-text-tertiary);font-size:12px}
@media(max-width:900px){.gantt-toolbar,.gantt-tools{align-items:stretch;flex-direction:column}.gantt-summary{grid-template-columns:repeat(2,1fr)}.gantt-board{min-width:calc(240px + var(--month-count) * 72px)}.gantt-head,.gantt-row{grid-template-columns:240px minmax(0,1fr)}}
</style>
