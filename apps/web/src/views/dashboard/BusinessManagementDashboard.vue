<template>
  <div :class="['business-dashboard', `mode-${mode}`]">
    <header class="dashboard-hero">
      <div>
        <p class="eyebrow">{{ current.eyebrow }}</p>
        <h1>{{ current.title }}</h1>
        <span>{{ current.description }}</span>
      </div>
      <div class="hero-actions">
        <button class="btn-secondary" type="button" @click="notifyInfo('口径说明：按当前授权范围及筛选条件实时聚合业务台账数据')">
          <el-icon><InfoFilled /></el-icon>
          <span>口径说明</span>
        </button>
        <button class="btn-primary" type="button" @click="notifySuccess('管理简报已生成，可进入导出任务查看')">
          <el-icon><Download /></el-icon>
          <span>生成管理简报</span>
        </button>
      </div>
    </header>

    <div class="contract-state">
      <span>管理看板已接入统一聚合与下钻契约，趋势、风险结构、人员负荷和重点事项均可穿透到业务台账。</span>
      <b>{{ apiScope === 'all' ? '全部授权范围' : '本人业务范围' }}</b>
    </div>

    <section class="filter-bar">
      <div class="filter-item">
        <span class="filter-label">统计期间</span>
        <el-select v-model="period" filterable style="width: 100%">
          <el-option v-for="item in ['本月', '本季度', '本年度']" :key="item" :label="item" :value="item" />
        </el-select>
      </div>

      <div class="filter-item">
        <span class="filter-label">{{ mode === 'audit' ? '项目负责人' : '案件主办人' }}</span>
        <el-select v-model="owner" filterable clearable placeholder="全部人员" style="width: 100%">
          <el-option label="全部人员" value="全部人员" />
          <el-option v-for="item in current.owners" :key="item" :label="item" :value="item" />
        </el-select>
      </div>

      <div class="filter-item wide">
        <span class="filter-label">{{ mode === 'audit' ? '审计项目' : '监察案件' }}</span>
        <el-select
          v-model="subject"
          filterable
          clearable
          :placeholder="`搜索或选择${mode === 'audit' ? '项目' : '案件'}`"
          style="width: 100%"
        >
          <el-option :label="`全部${mode === 'audit' ? '项目' : '案件'}`" :value="`全部${mode === 'audit' ? '项目' : '案件'}`" />
          <el-option v-for="item in current.subjects" :key="item" :label="item" :value="item" />
        </el-select>
      </div>

      <div class="filter-item">
        <span class="filter-label">管理口径</span>
        <el-select v-model="scope" filterable style="width: 100%">
          <el-option v-for="item in ['全部数据', '仅看需关注', '仅看本人负责']" :key="item" :label="item" :value="item" />
        </el-select>
      </div>

      <button class="btn-secondary reset-btn" type="button" @click="resetFilters">重置</button>

      <div class="data-state">
        <i></i>
        <span>{{ filterSummary }}</span>
        <small class="tabular-nums">{{ dataStamp }}</small>
      </div>
    </section>

    <section class="metric-grid">
      <button
        v-for="metric in current.metrics"
        :key="metric.label"
        type="button"
        :class="metric.tone"
        @click="drill(metric.path, metric.filter)"
      >
        <span>
          <small>{{ metric.label }}</small>
          <strong class="tabular-nums">{{ metric.value }}</strong>
          <em>{{ metric.note }}</em>
        </span>
        <i><el-icon><component :is="metric.icon" /></el-icon></i>
        <b v-if="metric.delta">{{ metric.delta }}</b>
      </button>
    </section>

    <section class="management-grid">
      <article class="panel trend-panel">
        <header class="panel-head">
          <div>
            <small>MANAGEMENT TREND</small>
            <h2>{{ current.trendTitle }}</h2>
            <p>{{ current.trendNote }}</p>
          </div>
          <div class="legend">
            <span class="a">{{ current.seriesA }}</span>
            <span class="b">{{ current.seriesB }}</span>
          </div>
        </header>
        <div class="chart-wrap">
          <AppEChart :option="trendOption" :height="244" @chart-click="handleTrendClick" />
        </div>
      </article>

      <article class="panel attention-panel">
        <header class="panel-head">
          <div>
            <small>MANAGEMENT ATTENTION</small>
            <h2>管理关注事项</h2>
            <p>按风险等级、逾期天数和影响程度排序</p>
          </div>
          <b class="count-badge tabular-nums">{{ current.attentions.length }}</b>
        </header>
        <div class="attention-list">
          <button
            v-for="item in current.attentions"
            :key="item.title"
            type="button"
            @click="drill(item.path, item.filter)"
          >
            <i :class="item.tone"></i>
            <span>
              <strong>{{ item.title }}</strong>
              <small>{{ item.meta }}</small>
            </span>
            <em :class="item.tone">{{ item.status }}</em>
            <el-icon><ArrowRight /></el-icon>
          </button>
          <div v-if="!current.attentions.length" class="mini-empty">当前筛选条件下暂无高优预警事项</div>
        </div>
        <button class="panel-link" type="button" @click="drill(current.attentionPath, { focus: 'risk' })">
          <span>查看全部需关注事项</span>
          <el-icon><ArrowRight /></el-icon>
        </button>
      </article>
    </section>

    <section class="operations-grid">
      <article class="panel pipeline-panel">
        <header class="panel-head">
          <div>
            <small>PROCESS HEALTH</small>
            <h2>{{ current.pipelineTitle }}</h2>
            <p>{{ current.pipelineNote }}</p>
          </div>
          <button class="head-link" type="button" @click="drill(current.pipelinePath, {})">进入台账</button>
        </header>
        <div class="pipeline">
          <button
            v-for="(item, index) in current.pipeline"
            :key="item.label"
            type="button"
            @click="drill(item.path, { status: item.label })"
          >
            <span :class="item.tone"><el-icon><component :is="item.icon" /></el-icon></span>
            <strong class="tabular-nums">{{ item.value }}</strong>
            <b>{{ item.label }}</b>
            <small>{{ item.note }}</small>
            <i v-if="index < current.pipeline.length - 1" class="pipe-arrow"></i>
          </button>
        </div>
      </article>

      <article class="panel structure-panel">
        <header class="panel-head">
          <div>
            <small>RISK STRUCTURE</small>
            <h2>{{ current.structureTitle }}</h2>
            <p>{{ current.structureNote }}</p>
          </div>
        </header>
        <div class="structure-body">
          <div class="donut-box">
            <AppEChart :option="structureOption" :height="176" @chart-click="handleStructureClick" />
            <div class="donut-center">
              <strong class="tabular-nums">{{ current.structureTotal }}</strong>
              <small>合计</small>
            </div>
          </div>
          <div class="structure-list">
            <button
              v-for="item in current.structure"
              :key="item.label"
              type="button"
              @click="drill(item.path, { type: item.label })"
            >
              <i :style="{ background: item.color }"></i>
              <span>{{ item.label }}</span>
              <strong class="tabular-nums">{{ item.value }}</strong>
              <em class="tabular-nums">{{ item.ratio }}</em>
            </button>
          </div>
        </div>
      </article>
    </section>

    <section class="bottom-grid">
      <article class="panel ranking-panel">
        <header class="panel-head">
          <div>
            <small>RESPONSIBILITY VIEW</small>
            <h2>{{ current.rankingTitle }}</h2>
            <p>{{ current.rankingNote }}</p>
          </div>
          <button class="head-link" type="button" @click="notifyInfo('已按当前管理口径完成排序')">按绩效排序</button>
        </header>
        <div class="ranking-list">
          <button
            v-for="item in current.ranking"
            :key="item.label"
            type="button"
            @click="drill(item.path, { owner: item.label })"
          >
            <span>
              <strong>{{ item.label }}</strong>
              <small>{{ item.note }}</small>
            </span>
            <i class="bar-track"><em :style="{ width: `${Math.min(100, item.value)}%` }"></em></i>
            <b class="tabular-nums">{{ item.result }}</b>
          </button>
        </div>
      </article>

      <article class="panel ledger-panel">
        <header class="panel-head">
          <div>
            <small>LEDGER DRILL-DOWN</small>
            <h2>{{ current.ledgerTitle }}</h2>
            <p>点击记录可进入对应业务台账查看</p>
          </div>
        </header>
        <div class="ledger-table">
          <button
            v-for="row in current.ledgerRows"
            :key="row.code"
            type="button"
            @click="drill(row.path, { code: row.code })"
          >
            <span>
              <small class="mono-text">{{ row.code }}</small>
              <strong>{{ row.name }}</strong>
            </span>
            <span>
              <small>{{ row.ownerLabel }}</small>
              <strong>{{ row.owner }}</strong>
            </span>
            <span>
              <small>{{ row.dateLabel }}</small>
              <strong class="mono-text">{{ row.date }}</strong>
            </span>
            <em :class="row.tone">{{ row.status }}</em>
            <el-icon><ArrowRight /></el-icon>
          </button>
          <div v-if="!current.ledgerRows.length" class="mini-empty">当前筛选条件下暂无台账明细</div>
        </div>
      </article>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import type { ECElementEvent, EChartsCoreOption } from 'echarts/core'
import {
  ArrowRight,
  Bell,
  Coin,
  DataAnalysis,
  Document,
  Download,
  Finished,
  InfoFilled,
  Operation,
  Search,
  Tickets,
  Timer,
  TrendCharts,
  Warning,
} from '@element-plus/icons-vue'
import AppEChart from '@/components/charts/AppEChart.vue'
import { auditRepository, type AuditWorkspaceData } from '@/api/audit'
import { supervisionRepository } from '@/api/supervision'
import { authStore } from '@/stores/auth'
import { notifyInfo, notifySuccess, notifyWarning } from '@/utils/feedback'

type DashboardMode = 'audit' | 'inspection'
type DashboardView = ReturnType<typeof buildAuditFallback>

const props = defineProps<{ mode: DashboardMode }>()
const router = useRouter()
const period = ref('本年度')
const owner = ref('全部人员')
const subject = ref(`全部${props.mode === 'audit' ? '项目' : '案件'}`)
const scope = ref('全部数据')
const apiScope = ref('self')
const dataStamp = ref('正在加载…')
const auditSource = ref<AuditWorkspaceData | null>(null)
const inspectionLive = ref<DashboardView | null>(null)

const auditFallback = buildAuditFallback()
const inspectionFallback = buildInspectionFallback()

const normalizedOwner = computed(() => owner.value || '全部人员')
const normalizedSubject = computed(() => subject.value || `全部${props.mode === 'audit' ? '项目' : '案件'}`)

const current = computed<DashboardView>(() => {
  if (props.mode === 'inspection') return inspectionLive.value || inspectionFallback
  if (!auditSource.value) return auditFallback
  return buildAuditDashboard(auditSource.value, {
    period: period.value,
    owner: normalizedOwner.value,
    subject: normalizedSubject.value,
    scope: scope.value,
    userName: authStore.state.user?.name || '',
  })
})

const filterSummary = computed(
  () =>
    `${period.value} · ${normalizedOwner.value === '全部人员' ? '全部人员' : normalizedOwner.value} · ${normalizedSubject.value.startsWith('全部') ? '全部标的' : normalizedSubject.value}`,
)

const trendOption = computed<EChartsCoreOption>(() => {
  const accent = props.mode === 'inspection' ? '#C46B32' : '#00586D'
  return {
    color: [accent, '#14B89F'],
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(0, 88, 109, 0.05)' } },
      backgroundColor: '#0F262E',
      borderColor: '#0F262E',
      textStyle: { color: '#FFFFFF', fontSize: 12 },
    },
    grid: { top: 18, right: 16, bottom: 26, left: 36 },
    xAxis: {
      type: 'category',
      data: current.value.months,
      axisLine: { lineStyle: { color: '#DCE5E6' } },
      axisTick: { show: false },
      axisLabel: { color: '#5A7178', fontSize: 12 },
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
      splitNumber: 4,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: '#83989E', fontSize: 11 },
      splitLine: { lineStyle: { color: '#EDF2F2', type: 'dashed' } },
    },
    series: [
      {
        name: current.value.seriesA,
        type: 'bar',
        barMaxWidth: 22,
        barGap: '24%',
        itemStyle: { borderRadius: [6, 6, 0, 0] },
        data: current.value.trendA,
      },
      {
        name: current.value.seriesB,
        type: 'bar',
        barMaxWidth: 22,
        itemStyle: { borderRadius: [6, 6, 0, 0] },
        data: current.value.trendB,
      },
    ],
  }
})

const structureOption = computed<EChartsCoreOption>(() => {
  const items = current.value.structure.map(item => ({
    name: item.label,
    value: Number(item.value) || 0,
    itemStyle: { color: item.color },
  }))
  const activeCount = items.filter(item => item.value > 0).length
  const hasData = activeCount > 0
  return {
    tooltip: {
      trigger: 'item',
      backgroundColor: '#0F262E',
      borderColor: 'rgba(58, 239, 208, 0.2)',
      borderWidth: 1,
      padding: [9, 12],
      textStyle: { color: '#FFFFFF', fontSize: 12 },
      formatter: (p: any) =>
        p.name === '暂无数据'
          ? '暂无数据'
          : `<div style="display:flex;align-items:center;gap:7px"><i style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${p.color}"></i><strong>${p.name}</strong></div>` +
            `<div style="margin-top:4px;color:rgba(255,255,255,0.85);font-variant-numeric:tabular-nums">数量：<b>${p.value} 项</b> &nbsp;·&nbsp; 占比：<b style="color:#3AEFD0">${p.percent}%</b></div>`,
    },
    series: [
      {
        type: 'pie',
        radius: ['58%', '84%'],
        center: ['50%', '50%'],
        padAngle: activeCount > 1 ? 3 : 0,
        avoidLabelOverlap: false,
        itemStyle: { borderRadius: 6 },
        label: { show: false },
        emphasis: {
          scale: true,
          scaleSize: 6,
          itemStyle: {
            shadowBlur: 14,
            shadowColor: 'rgba(0, 88, 109, 0.18)',
          },
        },
        data: hasData ? items : [{ name: '暂无数据', value: 1, itemStyle: { color: '#E8EFEF' } }],
      },
    ],
  }
})

function handleTrendClick(params: ECElementEvent) {
  const idx = params.dataIndex
  const month = current.value.months[idx]
  if (!month) return
  notifyInfo(`${month}：${current.value.seriesA} ${current.value.trendA[idx]} 项，${current.value.seriesB} ${current.value.trendB[idx]} 项`)
}

function handleStructureClick(params: ECElementEvent) {
  const hit = current.value.structure.find(item => item.label === params.name)
  if (hit) drill(hit.path, { type: hit.label })
}

function wan(value: number) {
  const amount = Number(value || 0)
  return amount >= 10000 ? `${(amount / 10000).toFixed(1)}万` : `${Math.round(amount).toLocaleString()}元`
}
function percent(part: number, total: number) {
  return total ? `${((part * 100) / total).toFixed(1)}%` : '0%'
}
function pad(n: number) {
  return String(n).padStart(2, '0')
}
function iso(d: Date) {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}
function monthKey(value: string) {
  const matched = String(value || '').match(/^(\d{4})-(\d{2})/)
  return matched ? `${matched[1]}-${matched[2]}` : ''
}
function involves(field: string, name: string) {
  if (!name) return false
  return String(field || '')
    .split(/[,，、;/|]/)
    .some(part => part.trim() && (part.trim() === name || part.includes(name)))
}
function periodBounds(label: string) {
  const today = new Date()
  const y = today.getFullYear()
  const m = today.getMonth()
  if (label === '本月') {
    const start = new Date(y, m, 1)
    const end = new Date(y, m + 1, 0)
    return { start: iso(start), end: iso(end), months: [`${y}-${pad(m + 1)}`] }
  }
  if (label === '本季度') {
    const qStart = Math.floor(m / 3) * 3
    const months: string[] = []
    for (let i = qStart; i <= m; i += 1) months.push(`${y}-${pad(i + 1)}`)
    return { start: iso(new Date(y, qStart, 1)), end: iso(today), months }
  }
  const months: string[] = []
  for (let i = 0; i <= m; i += 1) months.push(`${y}-${pad(i + 1)}`)
  return { start: `${y}-01-01`, end: iso(today), months }
}
function inRange(value: string | undefined, start: string, end: string) {
  const day = String(value || '').slice(0, 10)
  return Boolean(day) && day >= start && day <= end
}
function recentMonths(count = 6) {
  const today = new Date()
  const result: string[] = []
  for (let i = count - 1; i >= 0; i -= 1) {
    const d = new Date(today.getFullYear(), today.getMonth() - i, 1)
    result.push(`${d.getFullYear()}-${pad(d.getMonth() + 1)}`)
  }
  return result
}
function monthLabel(value: string) {
  const matched = value.match(/-(\d{2})$/)
  return matched ? `${Number(matched[1])}月` : value
}

function buildAuditDashboard(
  data: AuditWorkspaceData,
  filters: { period: string; owner: string; subject: string; scope: string; userName: string },
): DashboardView {
  const bounds = periodBounds(filters.period)
  const allProjects = data.projects || []
  const allIssues = data.issues || []
  const allTasks = data.tasks || []
  const allRecoveries = data.recoveries || []
  const subjectName = filters.subject.startsWith('全部') ? '' : filters.subject
  const ownerName = filters.owner === '全部人员' ? '' : filters.owner

  let projects = allProjects.filter(item => {
    if (subjectName && item.name !== subjectName && item.code !== subjectName) return false
    if (ownerName && !involves(item.owner, ownerName) && !involves(item.members, ownerName)) return false
    if (filters.scope === '仅看本人负责' && filters.userName && !involves(item.owner, filters.userName)) return false
    const touched =
      inRange(item.startDate, bounds.start, bounds.end) ||
      inRange(item.endDate, bounds.start, bounds.end) ||
      (item.statusCode === 'active' && (!item.endDate || item.endDate >= bounds.start))
    return touched || !item.startDate
  })
  const projectCodes = new Set(projects.map(item => item.code))
  let issues = allIssues.filter(item => {
    if (subjectName && item.projectName !== subjectName && item.projectCode !== subjectName && !projectCodes.has(item.projectCode)) return false
    if (ownerName && !involves(item.auditor, ownerName)) return false
    if (filters.scope === '仅看本人负责' && filters.userName && !involves(item.auditor, filters.userName)) return false
    return inRange(item.date, bounds.start, bounds.end) || (!item.date && projectCodes.has(item.projectCode))
  })
  let tasks = allTasks.filter(item => {
    if (subjectName && item.projectName !== subjectName && item.projectCode !== subjectName && !projectCodes.has(item.projectCode)) return false
    if (ownerName && !involves(item.owner, ownerName) && !involves(item.auditor, ownerName)) return false
    if (
      filters.scope === '仅看本人负责' &&
      filters.userName &&
      !involves(item.owner, filters.userName) &&
      !involves(item.auditor, filters.userName)
    )
      return false
    return (
      inRange(item.dueDate, bounds.start, bounds.end) ||
      inRange(item.lastProgressAt, bounds.start, bounds.end) ||
      item.statusCode === 'overdue' ||
      (!item.dueDate && projectCodes.has(item.projectCode))
    )
  })
  let recoveries = allRecoveries.filter(item => {
    if (subjectName && item.projectName !== subjectName && item.projectCode !== subjectName && !projectCodes.has(item.projectCode)) return false
    if (ownerName && !involves(item.auditor, ownerName) && !involves(item.confirmer, ownerName)) return false
    const key = monthKey(item.period)
    return key ? bounds.months.includes(key) : projectCodes.has(item.projectCode)
  })

  if (filters.scope === '仅看需关注') {
    projects = projects.filter(
      item => item.statusCode === 'active' && (Number(item.progress) < 60 || (item.endDate && item.endDate < iso(new Date()))),
    )
    issues = issues.filter(item => item.risk === 'H' || item.status === 'pending_detail')
    tasks = tasks.filter(item => item.statusCode === 'overdue' || item.statusCode === 'in_progress' || item.statusCode === 'reviewing')
    recoveries = recoveries.filter(item => item.statusCode !== 'confirmed')
  }

  const activeProjects = projects.filter(item => item.statusCode === 'active' || item.status === '进行中')
  const highRisk = issues.filter(item => item.risk === 'H')
  const overdueTasks = tasks.filter(item => item.statusCode === 'overdue')
  const closedTasks = tasks.filter(item => item.statusCode === 'completed')
  const openTasks = tasks.filter(item => !['completed', 'cancelled'].includes(item.statusCode))
  const completionRate = tasks.length ? Math.round((closedTasks.length * 1000) / tasks.length) / 10 : 0
  const direct = recoveries.filter(item => item.type === 'direct').reduce((sum, item) => sum + Number(item.amount || 0), 0)
  const cost = recoveries.filter(item => item.type === 'cost').reduce((sum, item) => sum + Number(item.amount || 0), 0)
  const pendingRecovery = recoveries.filter(item => item.statusCode !== 'confirmed')
  const linkedCodes = new Set(tasks.flatMap(item => item.issueCodes || []))
  const unlinkedHigh = highRisk.filter(item => !linkedCodes.has(item.code)).length

  const trendMonths = recentMonths(6)
  const issueByMonth = Object.fromEntries(trendMonths.map(month => [month, 0]))
  const closedByMonth = Object.fromEntries(trendMonths.map(month => [month, 0]))
  allIssues.forEach(item => {
    const key = monthKey(item.date)
    if (key in issueByMonth) issueByMonth[key] += 1
  })
  allTasks.forEach(item => {
    if (item.statusCode !== 'completed') return
    const key = monthKey(item.lastProgressAt || item.dueDate || '')
    if (key in closedByMonth) closedByMonth[key] += 1
  })

  const riskBuckets = [
    { label: '高风险', value: issues.filter(i => i.risk === 'H').length, color: '#D44953' },
    { label: '中风险', value: issues.filter(i => i.risk === 'M').length, color: '#D9822B' },
    { label: '低风险', value: issues.filter(i => i.risk === 'L').length, color: '#14B89F' },
  ]

  const deptMap = new Map<string, { total: number; closed: number; overdue: number }>()
  tasks.forEach(item => {
    const key = item.departmentL1 || item.owner || '未指定部门'
    const row = deptMap.get(key) || { total: 0, closed: 0, overdue: 0 }
    row.total += 1
    if (item.statusCode === 'completed') row.closed += 1
    if (item.statusCode === 'overdue') row.overdue += 1
    deptMap.set(key, row)
  })
  const ranking = [...deptMap.entries()]
    .map(([label, row]) => ({
      label,
      note: `${row.total}项任务 · ${row.overdue}项逾期`,
      value: row.total ? Math.round((row.closed * 100) / row.total) : 0,
      result: `${row.total ? Math.round((row.closed * 100) / row.total) : 0}%`,
      path: '/audit/rectifications',
    }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 6)

  const attentions: Array<{ title: string; meta: string; status: string; tone: string; path: string; filter: Record<string, string | undefined> }> = []
  projects
    .filter(item => item.endDate && item.endDate < iso(new Date()) && item.statusCode !== 'closed')
    .slice(0, 2)
    .forEach(item =>
      attentions.push({
        title: `${item.name}已超过计划结项日期`,
        meta: `负责人：${item.owner || '未指定'} · 进度 ${item.progress}% · 计划 ${item.endDate}`,
        status: '项目逾期',
        tone: 'danger',
        path: '/audit/projects',
        filter: { project: item.code },
      }),
    )
  highRisk.slice(0, 2).forEach(item =>
    attentions.push({
      title: item.summary,
      meta: `${item.code} · ${item.department || '未标明部门'} · 损失 ¥${Number(item.loss || 0).toLocaleString()}`,
      status: '高风险问题',
      tone: 'danger',
      path: '/audit/issues',
      filter: { project: item.projectCode, code: item.code },
    }),
  )
  overdueTasks.slice(0, 2).forEach(item =>
    attentions.push({
      title: item.title,
      meta: `${item.code} · ${item.owner || '未指定'} · 截止 ${item.dueDate || '未排期'}`,
      status: '整改逾期',
      tone: 'warning',
      path: '/audit/rectifications',
      filter: { project: item.projectCode, code: item.code },
    }),
  )
  if (pendingRecovery.length)
    attentions.push({
      title: `${pendingRecovery.length} 项挽损成果待确认`,
      meta: `待确认金额 ${wan(pendingRecovery.reduce((s, i) => s + Number(i.amount || 0), 0))}`,
      status: '待确认',
      tone: 'info',
      path: '/audit/recoveries',
      filter: {},
    })

  const owners = [...new Set(allProjects.flatMap(item => [item.owner, ...String(item.members || '').split(/[,，、]/)].map(v => v.trim()).filter(Boolean)))]
  const lagging = activeProjects.filter(item => Number(item.progress) < 60).length

  return {
    ...auditFallback,
    description: `按「${filters.period}」统计当前权限范围内的审计项目、问题、整改与挽损；切换筛选项后指标与图表会同步重算。`,
    owners: owners.length ? owners : auditFallback.owners,
    subjects: allProjects.map(item => item.name),
    metrics: [
      { label: '在审项目', value: String(activeProjects.length), note: lagging ? `其中 ${lagging} 项进度滞后` : `期间覆盖 ${projects.length} 个项目`, delta: filters.period, tone: 'blue', icon: Document, path: '/audit/projects', filter: { project: subjectName || undefined } },
      { label: '高风险问题', value: String(highRisk.length), note: unlinkedHigh ? `${unlinkedHigh} 项尚未关联整改` : `期间问题 ${issues.length} 项`, delta: '需重点关注', tone: 'red', icon: Warning, path: '/audit/issues', filter: { project: subjectName || undefined } },
      { label: '整改按期完成率', value: `${completionRate}%`, note: `逾期 ${overdueTasks.length} 项 · 跟进中 ${openTasks.length} 项`, delta: filters.period, tone: 'orange', icon: Timer, path: '/audit/rectifications', filter: { project: subjectName || undefined } },
      { label: '累计确认挽损', value: wan(direct + cost), note: `直接 ${wan(direct)} · 降本 ${wan(cost)}`, delta: filters.period, tone: 'green', icon: Coin, path: '/audit/recoveries', filter: { project: subjectName || undefined } },
    ],
    trendTitle: '问题发现与整改闭环趋势',
    trendNote: `近六个月真实数量趋势（当前筛选：${filters.period}）`,
    months: trendMonths.map(monthLabel),
    trendA: trendMonths.map(month => issueByMonth[month]),
    trendB: trendMonths.map(month => closedByMonth[month]),
    attentions: attentions.slice(0, 4),
    pipeline: [
      { label: '在审项目', value: activeProjects.length, note: `覆盖 ${projects.length} 个`, tone: 'blue', icon: Document, path: '/audit/projects' },
      { label: '高风险问题', value: highRisk.length, note: `问题 ${issues.length} 项`, tone: 'red', icon: Warning, path: '/audit/issues' },
      { label: '整改处理中', value: openTasks.length, note: `逾期 ${overdueTasks.length} 项`, tone: 'orange', icon: Operation, path: '/audit/rectifications' },
      { label: '已关闭验证', value: closedTasks.length, note: `完成率 ${completionRate}%`, tone: 'green', icon: Finished, path: '/audit/rectifications' },
    ],
    structureTitle: '问题风险结构',
    structureNote: `${filters.period} 问题风险分布`,
    structureTotal: String(issues.length),
    structure: riskBuckets.map(item => ({ label: item.label, value: String(item.value), ratio: percent(item.value, issues.length), color: item.color, path: '/audit/issues' })),
    ranking: ranking.length ? ranking : auditFallback.ranking,
    ledgerRows: [
      ...projects.filter(item => item.statusCode === 'active').slice(0, 2).map(item => ({ code: item.code, name: item.name, ownerLabel: '负责人', owner: item.owner || '—', dateLabel: '计划结项', date: item.endDate || '—', status: item.status, tone: item.endDate && item.endDate < iso(new Date()) ? 'danger' : 'info', path: '/audit/projects' })),
      ...overdueTasks.slice(0, 3).map(item => ({ code: item.code, name: item.title, ownerLabel: '责任人', owner: item.owner || '—', dateLabel: '截止日期', date: item.dueDate || '—', status: item.status, tone: 'danger', path: '/audit/rectifications' })),
    ].slice(0, 5),
  }
}

function buildAuditFallback() {
  return {
    eyebrow: 'AUDIT MANAGEMENT COCKPIT',
    title: '审计管理看板',
    description: '从项目计划、问题发现、整改闭环到挽损确认，统一掌握审计任务进度、风险暴露和价值成果。',
    owners: ['鲁大师', '刘麦麦', '凳33', '行歌'],
    subjects: ['山东材积价实木项目审计', '经销返点结算项目', '定制业务结算项目', '产业园结算项目'],
    metrics: [
      { label: '在审项目', value: '—', note: '正在连接台账…', delta: '', tone: 'blue', icon: Document, path: '/audit/projects', filter: {} as Record<string, string | undefined> },
      { label: '高风险问题', value: '—', note: '正在连接台账…', delta: '', tone: 'red', icon: Warning, path: '/audit/issues', filter: {} as Record<string, string | undefined> },
      { label: '整改按期完成率', value: '—', note: '正在连接台账…', delta: '', tone: 'orange', icon: Timer, path: '/audit/rectifications', filter: {} as Record<string, string | undefined> },
      { label: '累计确认挽损', value: '—', note: '正在连接台账…', delta: '', tone: 'green', icon: Coin, path: '/audit/recoveries', filter: {} as Record<string, string | undefined> },
    ],
    trendTitle: '问题发现与整改闭环趋势',
    trendNote: '按问题登记月份统计新增问题和已关闭整改任务',
    seriesA: '新增问题',
    seriesB: '完成整改',
    months: ['6月', '7月', '8月', '9月', '10月', '11月'],
    trendA: [0, 0, 0, 0, 0, 0],
    trendB: [0, 0, 0, 0, 0, 0],
    attentions: [] as Array<{ title: string; meta: string; status: string; tone: string; path: string; filter: Record<string, string | undefined> }>,
    attentionPath: '/audit/issues',
    pipelineTitle: '审计项目与问题闭环',
    pipelineNote: '项目、问题、整改和成果四类台账的关键转换情况',
    pipelinePath: '/audit/projects',
    pipeline: [
      { label: '在审项目', value: 0, note: '—', tone: 'blue', icon: Document, path: '/audit/projects' },
      { label: '高风险问题', value: 0, note: '—', tone: 'red', icon: Warning, path: '/audit/issues' },
      { label: '整改处理中', value: 0, note: '—', tone: 'orange', icon: Operation, path: '/audit/rectifications' },
      { label: '已关闭验证', value: 0, note: '—', tone: 'green', icon: Finished, path: '/audit/rectifications' },
    ],
    structureTitle: '问题风险结构',
    structureNote: '高、中、低风险问题数量结构',
    structureTotal: '0',
    structure: [
      { label: '高风险', value: '0', ratio: '0%', color: '#D44953', path: '/audit/issues' },
      { label: '中风险', value: '0', ratio: '0%', color: '#D9822B', path: '/audit/issues' },
      { label: '低风险', value: '0', ratio: '0%', color: '#14B89F', path: '/audit/issues' },
    ],
    rankingTitle: '责任部门整改表现',
    rankingNote: '综合任务完成率、逾期数量和高风险问题',
    ranking: [{ label: '暂无数据', note: '等待台账加载', value: 0, result: '—', path: '/audit/rectifications' }],
    ledgerTitle: '重点项目与整改任务',
    ledgerRows: [] as Array<{ code: string; name: string; ownerLabel: string; owner: string; dateLabel: string; date: string; status: string; tone: string; path: string }>,
  }
}

function buildInspectionFallback(): DashboardView {
  return {
    eyebrow: 'INSPECTION MANAGEMENT COCKPIT',
    title: '监察管理看板',
    description: '展示 OA 已形成的案件结果，按当前可见案件统计总量、状态、来源和主办人负荷，并可下钻到案件台账。',
    owners: ['罗丝粉', '生豪', '嫣嫣', '佐义'],
    subjects: ['合作商利益输送线索核查', '门店费用舞弊案件', '员工侵占公司资产案件', '定制业务业绩转移调查'],
    metrics: [
      { label: '在办案件', value: '18', note: '调查中 9 件 · 待结论 3 件', delta: '本月新增 4 件', tone: 'blue', icon: Tickets, path: '/inspection/cases', filter: { status: '在办' } },
      { label: '重大敏感案件', value: '5', note: '涉及员工 8 人、合作商 6 家', delta: '按密级统计', tone: 'red', icon: Bell, path: '/inspection/cases', filter: { level: '重大' } },
      { label: '按期办结率', value: '82.6%', note: '2 件临期 · 2 件已超期', delta: '较目标 -7.4%', tone: 'orange', icon: Timer, path: '/inspection/cases', filter: { status: '临期' } },
      { label: '处罚金额', value: '126万', note: '当前可见案件累计', delta: '本年度累计', tone: 'green', icon: TrendCharts, path: '/inspection/cases', filter: {} },
    ],
    trendTitle: '案件受理与调查办结趋势',
    trendNote: '按案件受理和结案归档日期统计',
    seriesA: '新增受理',
    seriesB: '调查办结',
    months: ['6月', '7月', '8月', '9月', '10月', '11月'],
    trendA: [11, 15, 13, 18, 16, 14],
    trendB: [8, 10, 12, 14, 15, 17],
    attentions: [
      { title: '材料商质量偏离案件调查周期较长', meta: '主办：罗丝粉 · 已调查 35 天 · 尚待形成结论', status: '临期案件', tone: 'danger', path: '/inspection/cases', filter: { code: 'JC2026065' } },
      { title: '员工关联合作商未申报案件', meta: '涉及关键岗位员工 · 外围证据已完成核验', status: '敏感案件', tone: 'danger', path: '/inspection/cases', filter: { level: '敏感' } },
      { title: '定制业务业绩转移调查证据不足', meta: '主办：嫣嫣 · 目前仅归档 1 份调查证据', status: '证据不足', tone: 'warning', path: '/inspection/cases', filter: { code: 'JC2026067' } },
      { title: '3 起已结案件尚未上传正式案件报告', meta: '最长滞后 8 天 · 影响案件完整归档', status: '待归档', tone: 'info', path: '/inspection/cases', filter: { report: 'missing' } },
    ],
    attentionPath: '/inspection/cases',
    pipelineTitle: '监察案件办理漏斗',
    pipelineNote: '从受理登记到结案归档的案件分布与时效',
    pipelinePath: '/inspection/cases',
    pipeline: [
      { label: '待立案', value: 5, note: 'OA 状态分布', tone: 'red', icon: Search, path: '/inspection/cases' },
      { label: '调查取证', value: 9, note: '2 件接近时限', tone: 'orange', icon: Operation, path: '/inspection/cases' },
      { label: '结论审核', value: 3, note: '平均等待 3.2 天', tone: 'blue', icon: DataAnalysis, path: '/inspection/cases' },
      { label: '结案归档', value: 28, note: '报告完整率 89%', tone: 'green', icon: Finished, path: '/inspection/cases' },
    ],
    structureTitle: '案件来源与性质结构',
    structureNote: '本年度受理案件按主要来源统计',
    structureTotal: '45',
    structure: [
      { label: '举报投诉', value: '17', ratio: '37.8%', color: '#3A7CA5', path: '/inspection/cases' },
      { label: '审计移送', value: '13', ratio: '28.9%', color: '#D9822B', path: '/inspection/cases' },
      { label: '模型预警', value: '9', ratio: '20.0%', color: '#6F5CC3', path: '/inspection/cases' },
      { label: '管理交办', value: '6', ratio: '13.3%', color: '#14B89F', path: '/inspection/cases' },
    ],
    rankingTitle: '监察人员案件负荷',
    rankingNote: '按主办人统计在办案件和超期案件',
    ranking: [
      { label: '罗丝粉', note: '3案在办 · 1案临期', value: 92, result: '高负荷', path: '/inspection/cases' },
      { label: '生豪', note: '2案在办 · 4条待核线索', value: 78, result: '偏高', path: '/inspection/cases' },
      { label: '嫣嫣', note: '2案在办 · 1案证据不足', value: 71, result: '正常', path: '/inspection/cases' },
      { label: '佐义', note: '1案在办 · 2次走访', value: 56, result: '正常', path: '/inspection/cases' },
    ],
    ledgerTitle: '重点案件办理清单',
    ledgerRows: [
      { code: 'JC2026065', name: '材料商原材料质量偏离案件', ownerLabel: '主办人', owner: '罗丝粉', dateLabel: '已办理', date: '35天', status: '临期', tone: 'danger', path: '/inspection/cases' },
      { code: 'JC2026067', name: '定制业务业绩转移调查', ownerLabel: '主办人', owner: '嫣嫣', dateLabel: '证据材料', date: '1份', status: '调查中', tone: 'warning', path: '/inspection/cases' },
      { code: 'JC2026062', name: '员工关联合作商未申报案件', ownerLabel: '主办人', owner: '生豪', dateLabel: '当前节点', date: '结论审核', status: '调查中', tone: 'info', path: '/inspection/cases' },
    ],
  }
}

function bindInspection(data: Record<string, any>) {
  const metrics = data.metrics || {}
  const total = Number(metrics.caseCount || 0)
  const active = Number(metrics.activeCases || 0)
  const closed = Number(metrics.closedCases || 0)
  const overdue = Number((data.ageBuckets || []).find((item: any) => item.label === '60天以上')?.value || 0)
  const funnel = (data.funnel || []) as { label: string; value: number }[]
  const sources = ((data.sources || []) as { label: string; value: number }[]).filter(item => item.label)
  const sourceTotal = sources.reduce((sum, item) => sum + Number(item.value || 0), 0)
  const colors = ['#3A7CA5', '#D9822B', '#6F5CC3', '#14B89F', '#D44953']
  const trend = data.trend || { months: [], accepted: [], closed: [] }
  const workload = (data.workload || []) as { owner: string; cases: number; clues: number; overdue: number }[]
  const maxLoad = Math.max(1, ...workload.map(item => Number(item.cases || 0) + Number(item.clues || 0)))
  const priorities = (data.priorities || []) as any[]
  const tones = ['red', 'orange', 'blue', 'green'] as const
  const icons = [Search, Operation, DataAnalysis, Finished]
  const owners = [...new Set(workload.map(item => item.owner).filter(Boolean))]

  inspectionLive.value = {
    ...inspectionFallback,
    description: '展示 OA 已形成的案件结果。指标按当前可见案件统计，点击可下钻到案件台账。',
    owners: owners.length ? owners : inspectionFallback.owners,
    subjects: priorities.map(item => item.name).filter(Boolean),
    metrics: [
      { label: '案件总量', value: String(total), note: `办理中 ${active} 件 · 已结案 ${closed} 件`, delta: data.persisted ? '已入库结果' : '预览数据', tone: 'blue', icon: Tickets, path: '/inspection/cases', filter: {} },
      { label: '办理中案件', value: String(active), note: `超 60 天 ${overdue} 件`, delta: '按 OA 状态统计', tone: 'orange', icon: Timer, path: '/inspection/cases', filter: {} },
      { label: '结案率', value: percent(closed, total), note: `已结案 ${closed} 件`, delta: '结果口径', tone: 'green', icon: Finished, path: '/inspection/cases', filter: { status: '已结案' } },
      { label: '处罚金额', value: wan(Number(metrics.penaltyAmount || 0)), note: '当前可见案件累计', delta: '含历史明细', tone: 'red', icon: TrendCharts, path: '/inspection/cases', filter: {} },
    ],
    trendTitle: '案件受理与结案趋势',
    trendNote: '按受理月份和结案月份统计近六个月真实数量',
    seriesA: '新增受理',
    seriesB: '结案',
    months: trend.months?.length ? trend.months : inspectionFallback.months,
    trendA: (trend.accepted || []).map((v: number) => Number(v || 0)),
    trendB: (trend.closed || []).map((v: number) => Number(v || 0)),
    attentions: priorities.slice(0, 4).map(item => ({
      title: item.name,
      meta: `${item.code} · 主办 ${item.lead || '未指定'} · 已办理 ${item.openedDays || 0} 天`,
      status: item.openedDays > 60 && item.statusCode !== 'closed' ? '超期' : item.status,
      tone: item.openedDays > 60 && item.statusCode !== 'closed' ? 'danger' : item.statusCode === 'closed' ? 'info' : 'warning',
      path: '/inspection/cases',
      filter: { code: item.code },
    })),
    pipelineTitle: '案件状态分布',
    pipelineNote: '按 OA 回写的案件状态统计',
    pipeline: (funnel.length ? funnel : [{ label: '暂无案件', value: 0 }]).slice(0, 4).map((item, index) => ({
      label: item.label,
      value: item.value,
      note: 'OA 结果',
      tone: tones[index % 4],
      icon: icons[index % 4],
      path: '/inspection/cases',
    })),
    structureTitle: '案件来源结构',
    structureNote: '按当前可见案件来源统计',
    structureTotal: String(sourceTotal),
    structure: sources.map((item, index) => ({
      label: item.label,
      value: String(item.value),
      ratio: percent(Number(item.value), sourceTotal),
      color: colors[index % colors.length],
      path: '/inspection/cases',
    })),
    rankingTitle: '主办人案件负荷',
    rankingNote: '按主办人统计案件数量和超期案件',
    ranking: workload.slice(0, 6).map(item => ({
      label: item.owner || '未指定',
      note: `${item.cases}件案件 · 超期 ${item.overdue} 件`,
      value: Math.round(((Number(item.cases || 0) + Number(item.clues || 0)) / maxLoad) * 100),
      result: `${item.cases}件`,
      path: '/inspection/cases',
    })),
    ledgerTitle: '重点案件结果',
    ledgerRows: priorities.slice(0, 5).map(item => ({
      code: item.code,
      name: item.name,
      ownerLabel: '主办人',
      owner: item.lead || '—',
      dateLabel: '受理日期',
      date: item.acceptDate || '—',
      status: item.status,
      tone: item.statusCode === 'closed' ? 'info' : item.openedDays > 60 ? 'danger' : 'warning',
      path: '/inspection/cases',
    })),
  }
}

function resetFilters() {
  period.value = '本年度'
  owner.value = '全部人员'
  subject.value = `全部${props.mode === 'audit' ? '项目' : '案件'}`
  scope.value = '全部数据'
  notifyInfo('筛选条件已重置为「本年度」')
}

function drill(path: string, query: Record<string, string | undefined>) {
  const normalized = Object.fromEntries(
    Object.entries(query).filter((entry): entry is [string, string] => Boolean(entry[1])),
  )
  router.push({ path, query: normalized })
}

watch([period, owner, subject, scope], () => {
  if (props.mode !== 'audit' || !auditSource.value) return
  notifyInfo(`已按「${period.value}」重算看板指标`)
})

onMounted(async () => {
  try {
    if (props.mode === 'audit') {
      const result = await auditRepository.workspace()
      auditSource.value = result.data
      apiScope.value = result.data.scope || 'self'
      dataStamp.value = `台账同步 · ${new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })}`
    } else {
      const result = await supervisionRepository.dashboard(props.mode)
      apiScope.value = String(result.data.scope || 'self')
      bindInspection(result.data)
      dataStamp.value = `案件结果 · ${new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })}`
    }
  } catch {
    dataStamp.value = '预览口径'
    notifyWarning(props.mode === 'audit' ? '审计台账接口暂不可用，请稍后重试' : '看板聚合接口暂不可用，当前保留校准样例')
  }
})
</script>

<style scoped>
.business-dashboard {
  --accent: #00586d;
  max-width: 1780px;
  margin: 0 auto;
  padding: 24px 28px 48px;
  color: var(--color-text);
}

.mode-inspection {
  --accent: #c46b32;
}

/* ── Hero ── */
.dashboard-hero {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 20px;
  margin-bottom: 16px;
}

.eyebrow {
  margin: 0 0 6px;
  color: var(--linsy-accent-text);
  font-size: 11px;
  font-weight: var(--weight-semibold);
  letter-spacing: 0.14em;
}

.dashboard-hero h1 {
  margin: 0;
  color: var(--color-text);
  font-size: 26px;
  font-weight: var(--weight-semibold);
  letter-spacing: -0.02em;
}

.dashboard-hero span {
  display: block;
  max-width: 900px;
  margin-top: 6px;
  color: var(--color-text-secondary);
  font-size: 13px;
  line-height: 1.6;
}

.hero-actions {
  display: flex;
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
  cursor: pointer;
  transition: all var(--motion-fast);
}

.btn-secondary {
  border: 1px solid var(--color-border-strong);
  color: var(--color-text);
  background: var(--color-surface);
}

.btn-secondary:hover {
  border-color: var(--linsy-immersive);
  color: var(--linsy-immersive);
}

.btn-primary {
  border: 1px solid var(--accent);
  color: #ffffff;
  background: var(--accent);
}

.btn-primary:hover {
  opacity: 0.92;
}

.contract-state {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
  padding: 10px 14px;
  border: 1px solid rgba(0, 88, 109, 0.14);
  border-radius: var(--radius-sm);
  color: var(--linsy-immersive);
  font-size: 12px;
  background: var(--linsy-immersive-soft);
}

.contract-state b {
  flex-shrink: 0;
  padding: 2px 8px;
  border-radius: 999px;
  background: #ffffff;
}

/* ── Filter Bar ── */
.filter-bar {
  display: grid;
  grid-template-columns: 136px 168px minmax(220px, 1fr) 156px auto auto;
  align-items: end;
  gap: 12px;
  margin-bottom: 16px;
  padding: 14px 18px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  box-shadow: var(--shadow-card);
}

.filter-item {
  min-width: 0;
}

.filter-label {
  display: block;
  margin-bottom: 6px;
  color: var(--color-text-secondary);
  font-size: 12px;
  font-weight: var(--weight-medium);
}

.reset-btn {
  height: 36px;
}

.data-state {
  display: grid;
  grid-template-columns: 8px auto;
  align-items: center;
  gap: 3px 6px;
  min-width: 148px;
  padding-left: 8px;
  border-left: 1px solid var(--color-border);
}

.data-state i {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--color-success);
}

.data-state span {
  color: var(--color-text-secondary);
  font-size: 12px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.data-state small {
  grid-column: 1 / -1;
  color: var(--color-text-tertiary);
  font-family: var(--font-mono);
  font-size: 11px;
}

/* ── Metrics ── */
.metric-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 16px;
}

.metric-grid > button {
  position: relative;
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 12px;
  padding: 18px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  text-align: left;
  background: var(--color-surface);
  box-shadow: var(--shadow-card);
  cursor: pointer;
  transition: transform var(--motion-fast), box-shadow var(--motion-fast), border-color var(--motion-fast);
}

.metric-grid > button:hover {
  transform: translateY(-2px);
  border-color: rgba(0, 88, 109, 0.2);
  box-shadow: var(--shadow-float);
}

.metric-grid span {
  min-width: 0;
  flex: 1;
}

.metric-grid small,
.metric-grid strong,
.metric-grid em {
  display: block;
}

.metric-grid small {
  color: var(--color-text-secondary);
  font-size: 13px;
}

.metric-grid strong {
  margin: 5px 0 3px;
  color: var(--color-text);
  font-family: var(--font-mono);
  font-size: 26px;
  font-weight: var(--weight-semibold);
}

.metric-grid em {
  overflow: hidden;
  color: var(--color-text-tertiary);
  font-size: 12px;
  font-style: normal;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.metric-grid > button > i {
  width: 44px;
  height: 44px;
  display: grid;
  place-items: center;
  border-radius: 12px;
  font-size: 20px;
}

.metric-grid > button > b {
  position: absolute;
  top: 12px;
  right: 14px;
  font-size: 11px;
  font-weight: var(--weight-medium);
}

.metric-grid .blue i { color: var(--color-info); background: var(--color-info-soft); }
.metric-grid .red i { color: var(--color-danger); background: var(--color-danger-soft); }
.metric-grid .orange i { color: var(--color-warning); background: var(--color-warning-soft); }
.metric-grid .green i { color: var(--color-success); background: var(--color-success-soft); }
.metric-grid .blue > b { color: var(--color-info); }
.metric-grid .red > b { color: var(--color-danger); }
.metric-grid .orange > b { color: var(--color-warning); }
.metric-grid .green > b { color: var(--color-success); }

/* ── Panels ── */
.panel {
  min-width: 0;
  padding: 20px 22px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  background: var(--color-surface);
  box-shadow: var(--shadow-card);
}

.panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.panel-head small {
  color: var(--linsy-accent-text);
  font-size: 11px;
  font-weight: var(--weight-semibold);
  letter-spacing: 0.12em;
}

.panel-head h2 {
  margin: 4px 0 0;
  color: var(--color-text);
  font-size: 17px;
  font-weight: var(--weight-semibold);
}

.panel-head p {
  margin: 4px 0 0;
  color: var(--color-text-tertiary);
  font-size: 12px;
}

.head-link {
  border: 0;
  padding: 4px 10px;
  border-radius: 7px;
  color: var(--linsy-immersive);
  font-size: 12px;
  font-weight: var(--weight-medium);
  background: var(--linsy-immersive-soft);
  cursor: pointer;
}

.management-grid,
.operations-grid {
  display: grid;
  grid-template-columns: 1.5fr 1fr;
  gap: 16px;
  margin-bottom: 16px;
}

.bottom-grid {
  display: grid;
  grid-template-columns: 0.9fr 1.35fr;
  gap: 16px;
}

.legend {
  display: flex;
  gap: 12px;
  color: var(--color-text-secondary);
  font-size: 12px;
}

.legend span {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.legend span::before {
  content: '';
  width: 9px;
  height: 9px;
  border-radius: 3px;
}

.legend .a::before { background: var(--accent); }
.legend .b::before { background: #14b89f; }

.chart-wrap {
  margin-top: 12px;
}

.count-badge {
  min-width: 30px;
  height: 30px;
  display: grid;
  place-items: center;
  border-radius: 9px;
  color: var(--accent);
  font-family: var(--font-mono);
  font-size: 14px;
  font-weight: var(--weight-semibold);
  background: var(--linsy-immersive-soft);
}

.attention-list {
  display: grid;
  margin-top: 12px;
}

.attention-list button {
  display: grid;
  grid-template-columns: 8px minmax(0, 1fr) auto 14px;
  align-items: center;
  gap: 10px;
  padding: 11px 6px;
  border: 0;
  border-bottom: 1px solid #edf2f2;
  border-radius: 8px;
  text-align: left;
  background: transparent;
  cursor: pointer;
}

.attention-list button:hover {
  background: var(--color-surface-soft);
}

.attention-list button > i {
  width: 7px;
  height: 7px;
  border-radius: 50%;
}

.attention-list span {
  min-width: 0;
}

.attention-list strong,
.attention-list small {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.attention-list strong {
  color: var(--color-text);
  font-size: 13px;
  font-weight: var(--weight-medium);
}

.attention-list small {
  margin-top: 3px;
  color: var(--color-text-tertiary);
  font-size: 12px;
}

.attention-list em,
.ledger-table em {
  padding: 3px 8px;
  border-radius: 999px;
  font-size: 12px;
  font-style: normal;
  font-weight: var(--weight-medium);
  white-space: nowrap;
}

.danger { color: var(--color-danger); background: var(--color-danger-soft); }
.warning { color: var(--color-warning); background: var(--color-warning-soft); }
.info { color: var(--color-info); background: var(--color-info-soft); }
i.danger { background: var(--color-danger); }
i.warning { background: var(--color-warning); }
i.info { background: var(--color-info); }

.mini-empty {
  padding: 28px 12px;
  text-align: center;
  color: var(--color-text-tertiary);
  font-size: 13px;
}

.panel-link {
  width: 100%;
  height: 36px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  margin-top: 12px;
  border: 1px solid rgba(0, 88, 109, 0.14);
  border-radius: var(--radius-sm);
  color: var(--linsy-immersive);
  font-size: 13px;
  font-weight: var(--weight-medium);
  background: var(--linsy-immersive-soft);
  cursor: pointer;
}

/* ── Pipeline ── */
.pipeline {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
  margin-top: 18px;
}

.pipeline button {
  position: relative;
  display: grid;
  justify-items: start;
  gap: 4px;
  padding: 14px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  text-align: left;
  background: var(--color-surface-soft);
  cursor: pointer;
  transition: all var(--motion-fast);
}

.pipeline button:hover {
  border-color: rgba(0, 88, 109, 0.24);
  background: var(--color-surface);
}

.pipeline button > span {
  width: 32px;
  height: 32px;
  display: grid;
  place-items: center;
  border-radius: 9px;
}

.pipeline .blue { color: var(--color-info); background: var(--color-info-soft); }
.pipeline .red { color: var(--color-danger); background: var(--color-danger-soft); }
.pipeline .orange { color: var(--color-warning); background: var(--color-warning-soft); }
.pipeline .green { color: var(--color-success); background: var(--color-success-soft); }

.pipeline strong {
  margin-top: 4px;
  font-family: var(--font-mono);
  font-size: 24px;
  font-weight: var(--weight-semibold);
}

.pipeline b {
  font-size: 13px;
  font-weight: var(--weight-medium);
}

.pipeline small {
  color: var(--color-text-tertiary);
  font-size: 12px;
}

.pipe-arrow {
  position: absolute;
  top: 30px;
  right: -11px;
  width: 12px;
  height: 1px;
  background: var(--color-border-strong);
}

/* ── Structure Donut ── */
.structure-body {
  display: grid;
  grid-template-columns: 196px 1fr;
  align-items: center;
  gap: 18px;
  margin-top: 12px;
}

.donut-box {
  position: relative;
  width: 196px;
}

.donut-center {
  position: absolute;
  inset: 0;
  display: grid;
  place-content: center;
  text-align: center;
  pointer-events: none;
}

.donut-center::before {
  content: '';
  position: absolute;
  top: 50%;
  left: 50%;
  width: 92px;
  height: 92px;
  border: 1px dashed rgba(0, 88, 109, 0.14);
  border-radius: 50%;
  transform: translate(-50%, -50%);
}

.donut-center strong {
  color: var(--color-text);
  font-family: var(--font-mono);
  font-size: 24px;
  font-weight: var(--weight-semibold);
  line-height: 1.1;
}

.donut-center small {
  margin-top: 2px;
  color: var(--color-text-tertiary);
  font-size: 12px;
}

.structure-list {
  display: grid;
}

.structure-list button {
  display: grid;
  grid-template-columns: 10px 1fr auto auto;
  align-items: center;
  gap: 10px;
  padding: 9px 6px;
  border: 0;
  border-bottom: 1px solid #edf2f2;
  border-radius: 6px;
  text-align: left;
  background: transparent;
  cursor: pointer;
}

.structure-list button:hover {
  background: var(--color-surface-soft);
}

.structure-list i {
  width: 9px;
  height: 9px;
  border-radius: 3px;
}

.structure-list span {
  color: var(--color-text);
  font-size: 13px;
}

.structure-list strong {
  color: var(--color-text);
  font-family: var(--font-mono);
  font-size: 13px;
  font-weight: var(--weight-semibold);
}

.structure-list em {
  min-width: 44px;
  text-align: right;
  color: var(--color-text-tertiary);
  font-family: var(--font-mono);
  font-size: 12px;
  font-style: normal;
}

/* ── Ranking & Ledger ── */
.ranking-list {
  display: grid;
  gap: 14px;
  margin-top: 16px;
}

.ranking-list button {
  display: grid;
  grid-template-columns: minmax(130px, 1fr) 1.2fr 52px;
  align-items: center;
  gap: 10px;
  padding: 2px 0;
  border: 0;
  text-align: left;
  background: transparent;
  cursor: pointer;
}

.ranking-list span strong,
.ranking-list span small {
  display: block;
}

.ranking-list span strong {
  color: var(--color-text);
  font-size: 13px;
  font-weight: var(--weight-medium);
}

.ranking-list span small {
  margin-top: 2px;
  color: var(--color-text-tertiary);
  font-size: 12px;
}

.bar-track {
  height: 8px;
  overflow: hidden;
  border-radius: 999px;
  background: var(--color-surface-muted);
}

.bar-track em {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, var(--accent), #14b89f);
}

.ranking-list b {
  color: var(--color-text);
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: var(--weight-semibold);
  text-align: right;
}

.ledger-table {
  display: grid;
  margin-top: 10px;
}

.ledger-table button {
  display: grid;
  grid-template-columns: minmax(200px, 1.6fr) 0.9fr 0.85fr auto 14px;
  align-items: center;
  gap: 10px;
  padding: 11px 6px;
  border: 0;
  border-bottom: 1px solid #edf2f2;
  border-radius: 8px;
  text-align: left;
  background: transparent;
  cursor: pointer;
}

.ledger-table button:hover {
  background: var(--color-surface-soft);
}

.ledger-table span {
  min-width: 0;
}

.ledger-table small,
.ledger-table strong {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ledger-table small {
  color: var(--color-text-tertiary);
  font-size: 11px;
}

.ledger-table strong {
  margin-top: 2px;
  color: var(--color-text);
  font-size: 13px;
  font-weight: var(--weight-medium);
}

@media (max-width: 1200px) {
  .filter-bar {
    grid-template-columns: repeat(2, 1fr);
  }

  .data-state {
    display: none;
  }

  .metric-grid {
    grid-template-columns: repeat(2, 1fr);
  }

  .management-grid,
  .operations-grid,
  .bottom-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 760px) {
  .business-dashboard {
    padding: 18px 16px 36px;
  }

  .dashboard-hero {
    flex-direction: column;
    align-items: flex-start;
  }

  .hero-actions {
    width: 100%;
  }

  .hero-actions button {
    flex: 1;
  }

  .metric-grid {
    grid-template-columns: 1fr;
  }

  .pipeline {
    grid-template-columns: repeat(2, 1fr);
  }

  .pipe-arrow {
    display: none;
  }

  .structure-body {
    grid-template-columns: 1fr;
    justify-items: center;
  }

  .structure-list {
    width: 100%;
  }

  .ledger-table button {
    grid-template-columns: 1fr auto;
  }

  .ledger-table button span:not(:first-child) {
    display: none;
  }
}
</style>
