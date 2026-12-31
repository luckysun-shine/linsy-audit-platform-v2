<template>
  <section class="ui-page employee-page portrait-home">
    <header class="home-head">
      <div>
        <p class="ui-eyebrow">EMPLOYEE PORTRAIT</p>
        <h1>员工画像</h1>
        <p class="desc">先看授权范围内这批人的整体情况，再打开一个人的八组全景。演示数据全部虚构。</p>
      </div>
      <div class="home-head-side">
        <div class="batch-pill">{{ employeePortrait.seed.batch }} · {{ windowLabel }}</div>
        <p class="home-filter-note">
          {{ filterNote }}
          <button v-if="hasNarrow" type="button" class="row-link" @click="resetHome">清除</button>
        </p>
      </div>
    </header>

    <EmployeeDemoNotice />

    <section class="home-stats" aria-label="名单统计">
      <button
        v-for="item in stats"
        :key="item.label"
        class="home-stat"
        :class="{ 'is-on': item.active }"
        type="button"
        :title="item.note"
        @click="applyStat(item)"
      >
        <small>{{ item.label }}</small>
        <strong>{{ item.value }}</strong>
        <span>{{ item.note }}</span>
      </button>
    </section>

    <section class="dash">
      <article class="ui-card dash-card dash-radar">
        <header class="dash-head">
          <div>
            <p class="ui-eyebrow">SIX RISK DIMENSIONS</p>
            <h2>员工六大风险维度雷达</h2>
          </div>
          <p class="employee-muted">本期与上期基线对照。分数只用于检索，不能单独作为处分依据。</p>
        </header>
        <div class="radar-split">
          <AppEChart :option="radarOption" :height="300" @chart-click="onRadarClick" />
          <aside class="radar-read">
            <div class="radar-read-head">
              <div>
                <small>当前维度解读</small>
                <strong>{{ homeDim }}</strong>
              </div>
              <b>{{ currentDimScore }}</b>
            </div>
            <p>主要指标：{{ dimFacts }} 上期基线 {{ prevDimScore }}，当前 {{ currentDimScore }}。</p>
            <div class="radar-dims">
              <button
                v-for="dim in HOME_DIMS"
                :key="dim[1]"
                type="button"
                :class="{ 'is-on': dim[1] === homeDim }"
                @click="homeDim = dim[1]"
              >{{ dim[1] }}</button>
            </div>
            <div class="risk-scale" aria-hidden="true"><i :style="{ left: `${currentDimScore}%` }"></i></div>
            <div class="risk-scale-labels"><span>低风险</span><span>中风险</span><span>高风险</span></div>
          </aside>
        </div>
      </article>

      <article class="ui-card dash-card dash-level">
        <header class="dash-head">
          <div>
            <p class="ui-eyebrow">STRUCTURE</p>
            <h2>员工风险等级结构</h2>
          </div>
        </header>
        <div class="donut-split">
          <div class="donut-wrap">
            <AppEChart :option="donutOption" :height="150" @chart-click="onWatchClick" />
            <div class="donut-center" aria-hidden="true">
              <b>{{ scoped.length }}</b>
              <span>人</span>
            </div>
          </div>
          <div class="donut-legend">
            <button
              v-for="item in watchLegend"
              :key="item.name"
              type="button"
              :class="{ 'is-on': homeWatch === item.name }"
              @click="homeWatch = homeWatch === item.name ? '' : item.name"
            >
              <i :style="{ background: item.color }"></i>
              <span>{{ item.name }}</span>
              <b>{{ item.count }}</b>
              <em>{{ item.pct }}%</em>
            </button>
          </div>
        </div>
        <div class="level-sub">
          <h3>岗位敏感度</h3>
          <p class="employee-muted">说明岗位能接触什么，不说明这个人已经违规。</p>
          <div class="sens-bar" aria-hidden="true">
            <i
              v-for="item in sensRows"
              :key="item.level"
              :class="`sens-${item.tone}`"
              :style="{ flex: item.count || 0 }"
            ></i>
          </div>
          <button
            v-for="item in sensRows"
            :key="item.level"
            type="button"
            class="risk-line"
            :class="{ 'is-on': riskLevel === item.level }"
            @click="riskLevel = riskLevel === item.level ? '' : item.level"
          >
            <i class="sens-dot" :class="`sens-${item.tone}`"></i>
            <span>{{ item.level }}敏感</span>
            <b>{{ item.count }} 人</b>
            <em>{{ item.posts || '—' }}</em>
          </button>
        </div>
      </article>

      <article class="ui-card dash-card dash-trend">
        <header class="dash-head">
          <div>
            <p class="ui-eyebrow">RISK TREND</p>
            <h2>员工风险信号趋势</h2>
          </div>
          <p class="employee-muted">近 6 个月，按当前名单合计。</p>
        </header>
        <div class="chart-fill" style="--chart-min: 240px">
          <AppEChart :option="trendOption" height="100%" />
        </div>
      </article>

      <article class="ui-card dash-card dash-dept">
        <header class="dash-head">
          <div>
            <p class="ui-eyebrow">MANAGEMENT VIEW</p>
            <h2>部门风险信号分布</h2>
          </div>
          <p class="employee-muted">点部门收窄名单，不给人排名。</p>
        </header>
        <div class="org-dist">
          <button
            v-for="item in deptRows"
            :key="item.org"
            type="button"
            class="dept-risk-line"
            :class="[`tone-${item.toneKey}`, { 'is-on': homeOrg === item.org }]"
            @click="homeOrg = homeOrg === item.org ? '' : item.org"
          >
            <div>
              <strong>{{ item.org }}</strong>
              <span>高敏感 {{ item.high }} 人 · 标注 {{ item.marks }} 日 · 外部关系 {{ item.rels }}</span>
            </div>
            <span class="dept-risk-track"><i :style="{ width: `${item.width}%` }"></i></span>
            <em>{{ item.count ? item.tone : '—' }}</em>
          </button>
        </div>
      </article>
    </section>

    <section class="watch-section">
      <div class="watch-section-head">
        <h2>关注人员</h2>
        <p class="list-meta">{{ watchedNote }}</p>
      </div>
      <div class="person-grid">
        <article
          v-for="emp in watched"
          :key="emp.id"
          class="person-card"
          :class="`watch-${watchCardTone(emp)}`"
        >
          <div class="person-card-head">
            <div>
              <strong>{{ emp.name }}</strong>
              <span class="employee-muted">{{ emp.id }} · {{ emp.post }}</span>
            </div>
            <span class="ui-status" :class="`ui-status--${employeePortrait.watchTone(employeePortrait.displayWatch(emp))}`">
              {{ employeePortrait.displayWatch(emp) }}
            </span>
          </div>
          <p class="person-org">{{ emp.orgPath }} · {{ emp.status }} · {{ emp.site }}</p>
          <div class="person-contact">
            <span>{{ emp.phone }}</span>
            <span>{{ emp.plateNo }}</span>
            <span>司龄 {{ emp.tenure }}</span>
          </div>
          <div class="person-hits">
            <span class="ui-status" :class="`ui-status--${employeePortrait.riskTone(emp.postRisk.level)}`">{{ emp.postRisk.level }}敏感</span>
            <span v-for="hit in emp.postRisk.hits" :key="hit" class="ui-status">{{ hit }}</span>
          </div>
          <dl class="person-facts">
            <div><dt>人日 / 标注</dt><dd>{{ emp.days }} / {{ emp.marks }}</dd></div>
            <div><dt>费用申请</dt><dd>{{ employeePortrait.money(emp.applyAmount) }}</dd></div>
            <div><dt>外部关系</dt><dd>{{ employeePortrait.relationsOf(emp).length }}</dd></div>
            <div><dt>完整度</dt><dd>{{ emp.completeness }}%</dd></div>
          </dl>
          <div class="person-card-foot">
            <span class="employee-muted">{{ emp.leaveDate ? `离职 ${emp.leaveDate}` : `入职 ${emp.hireDate}` }}</span>
            <button type="button" @click="openDetail(emp.id)">打开画像</button>
          </div>
        </article>
        <p v-if="!watched.length" class="employee-muted">还没有关注人员。</p>
      </div>
    </section>

    <section class="ui-card table-toolbar">
      <div class="table-toolbar-head">
        <div>
          <h2 class="table-title">明细表</h2>
          <p class="list-meta">这组筛选只收窄下面的表格。</p>
        </div>
        <p class="list-meta">{{ tableRows.length }} 人</p>
      </div>
      <div class="table-filters">
        <input v-model.trim="keyword" type="search" placeholder="工号、姓名或电话" aria-label="关键词" />
        <select v-model="tableOrg" aria-label="部门">
          <option value="">全部部门</option>
          <option v-for="org in orgs" :key="org" :value="org">{{ org }}</option>
        </select>
        <select v-model="tableWatch" aria-label="关注等级">
          <option value="">全部关注等级</option>
          <option>重点关注</option>
          <option>关注</option>
          <option>一般</option>
        </select>
        <select v-model="tableStatus" aria-label="在职状态">
          <option value="">全部在职状态</option>
          <option>在职</option>
          <option>离职</option>
        </select>
        <button type="button" @click="clearTable">清空</button>
      </div>
    </section>

    <div class="employee-table-wrap ledger-wrap">
      <table class="employee-table portrait-ledger">
        <thead>
          <tr>
            <th>工号</th><th>姓名</th><th>部门</th><th>岗位</th><th>岗位风险</th><th>状态</th>
            <th>人日</th><th>标注天数</th><th>费用申请金额</th><th>外部关系</th><th>完整度</th><th>关注等级</th><th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="emp in tableRows" :key="emp.id" class="is-clickable" tabindex="0" @click="openDetail(emp.id)" @keydown.enter.prevent="openDetail(emp.id)" @keydown.space.prevent="openDetail(emp.id)">
            <td>{{ emp.id }}</td>
            <td>{{ emp.name }}</td>
            <td>{{ emp.org }}</td>
            <td>{{ emp.post }}</td>
            <td><span class="ui-status" :class="`ui-status--${employeePortrait.riskTone(emp.postRisk.level)}`">{{ emp.postRisk.level }}</span></td>
            <td>{{ emp.status }}</td>
            <td class="num">{{ emp.days }}</td>
            <td class="num">{{ emp.marks }}</td>
            <td class="num">{{ employeePortrait.money(emp.applyAmount) }}</td>
            <td class="num">{{ employeePortrait.relationsOf(emp).length }}</td>
            <td>
              <div class="meter" :title="`完整度 ${emp.completeness}%`"><i :style="{ width: `${emp.completeness}%` }"></i></div>
              <span class="employee-muted">{{ emp.completeness }}%</span>
            </td>
            <td><span class="ui-status" :class="`ui-status--${employeePortrait.watchTone(emp.watch)}`">{{ emp.watch }}</span></td>
            <td><button type="button" class="row-link" @click.stop="openDetail(emp.id)">查看画像</button></td>
          </tr>
          <tr v-if="!tableRows.length"><td colspan="13" class="ui-empty">明细筛选下没有人员。试试清空明细筛选。</td></tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import type { ECElementEvent, EChartsCoreOption } from 'echarts/core'
import AppEChart from '@/components/charts/AppEChart.vue'
import { employeePortrait, HOME_DIMS } from '@/api/employeePortrait'
import EmployeeDemoNotice from './EmployeeDemoNotice.vue'
import './employee.css'

const router = useRouter()
const route = useRoute()
const employees = employeePortrait.employees()
const orgs = ['采购中心', '渠道运营中心', '财经中心']
const homeOrg = ref('')
const homeWatch = ref('')
const homeStatus = ref('')
const weakOnly = ref(false)
const markedOnly = ref(false)
const relOnly = ref(false)
const riskLevel = ref('')
const homeDim = ref('岗位风险')
const keyword = ref('')
const tableOrg = ref('')
const tableWatch = ref('')
const tableStatus = ref('')
const windowLabel = ref(sessionStorage.getItem('portrait-win') || employeePortrait.seed.windowLabel)
const WATCH_ORDER: Array<[string, string]> = [
  ['重点关注', '#b4232c'],
  ['关注', '#c56a00'],
  ['一般', '#149a86'],
]

const scoped = computed(() => employees.filter((emp) => {
  if (homeOrg.value && emp.org !== homeOrg.value) return false
  if (homeWatch.value && emp.watch !== homeWatch.value) return false
  if (homeStatus.value && emp.status !== homeStatus.value) return false
  if (weakOnly.value && emp.completeness >= 80) return false
  if (markedOnly.value && emp.marks === 0) return false
  if (relOnly.value && employeePortrait.relationsOf(emp).length === 0) return false
  if (riskLevel.value && emp.postRisk.level !== riskLevel.value) return false
  return true
}).sort((a, b) => (a.org + a.id).localeCompare(b.org + b.id, 'zh')))

const stats = computed(() => {
  const rows = scoped.value
  return [
    { key: 'all', label: '当前人数', value: rows.length, note: '按部门、工号排列', active: false },
    { key: 'status', valueKey: '在职', label: '在职', value: rows.filter((item) => item.status === '在职').length, note: '当前仍在职', active: homeStatus.value === '在职' },
    { key: 'status', valueKey: '离职', label: '离职窗口', value: rows.filter((item) => item.status === '离职').length, note: '先看资产、权限和关系', active: homeStatus.value === '离职' },
    { key: 'watch', valueKey: '重点关注', label: '重点关注', value: rows.filter((item) => item.watch === '重点关注').length, note: '点此只看重点关注', active: homeWatch.value === '重点关注' },
    { key: 'risk', valueKey: '高', label: '高敏感岗位', value: rows.filter((item) => item.postRisk.level === '高').length, note: '岗位能接触的范围', active: riskLevel.value === '高' },
    { key: 'weak', label: '证据不足', value: rows.filter((item) => item.completeness < 80).length, note: '完整度低于 80%', active: weakOnly.value },
    { key: 'mark', label: '有轨迹标注', value: rows.filter((item) => item.marks > 0).length, note: '观察窗内有标注日', active: markedOnly.value },
    { key: 'rel', label: '有外部关系', value: rows.filter((item) => employeePortrait.relationsOf(item).length > 0).length, note: '报备、录入或发现', active: relOnly.value },
  ]
})

const hasNarrow = computed(() => Boolean(homeOrg.value || homeWatch.value || homeStatus.value || weakOnly.value || markedOnly.value || relOnly.value || riskLevel.value))
const filterNote = computed(() => {
  const bits = [homeOrg.value, homeStatus.value, homeWatch.value, riskLevel.value ? `${riskLevel.value}敏感` : '', weakOnly.value ? '证据不足' : '', markedOnly.value ? '有轨迹标注' : '', relOnly.value ? '有外部关系' : ''].filter(Boolean)
  return bits.length ? `已收窄：${bits.join(' · ')}` : '当前名单：全部授权范围'
})

const tableRows = computed(() => employees.filter((emp) => {
  const hay = `${emp.id}${emp.name}${emp.phone}`
  if (keyword.value && !hay.includes(keyword.value)) return false
  if (tableOrg.value && emp.org !== tableOrg.value) return false
  if (tableWatch.value && emp.watch !== tableWatch.value) return false
  if (tableStatus.value && emp.status !== tableStatus.value) return false
  return true
}).sort((a, b) => (a.org + a.id).localeCompare(b.org + b.id, 'zh')))

const watched = computed(() => scoped.value.filter((emp) => employeePortrait.followed(emp)).sort((a, b) => {
  const rank = { 重点关注: 0, 关注: 1, 一般: 2 }
  return (rank[employeePortrait.displayWatch(a)] - rank[employeePortrait.displayWatch(b)]) || (a.org + a.id).localeCompare(b.org + b.id, 'zh')
}))
const watchedNote = computed(() => watched.value.length
  ? `${watched.value.length} 人 · 重点关注、关注，以及在详情里手工关注的人`
  : '还没有关注人员。打开一个人后可以点「关注」。')

const currentShort = computed(() => HOME_DIMS.find((item) => item[1] === homeDim.value)?.[0] || '岗位')
const currentDimScore = computed(() => employeePortrait.avgDimScore(scoped.value, currentShort.value, false))
const prevDimScore = computed(() => employeePortrait.avgDimScore(scoped.value, currentShort.value, true))
const dimFacts = computed(() => employeePortrait.dimFacts(scoped.value, currentShort.value))

const watchLegend = computed(() => WATCH_ORDER.map(([name, color]) => {
  const count = scoped.value.filter((item) => item.watch === name).length
  const pct = scoped.value.length ? Math.round(count / scoped.value.length * 100) : 0
  return { name, color, count, pct }
}))

const sensRows = computed(() => (['高', '中', '低'] as const).map((level) => {
  const people = scoped.value.filter((item) => item.postRisk.level === level)
  const tone = level === '高' ? 'danger' : level === '中' ? 'warn' : 'ok'
  return { level, count: people.length, posts: people.map((item) => item.post).join('、'), tone }
}))

const deptRows = computed(() => {
  const rows = orgs.map((org) => {
    const info = employeePortrait.deptRisk(org, scoped.value)
    return { org, ...info, count: info.group.length, toneKey: info.tone === '较高' ? 'high' : info.tone === '关注' ? 'mid' : 'ok' }
  })
  const maxScore = Math.max(...rows.map((item) => item.score), 1)
  return rows.map((item) => ({
    ...item,
    width: item.count ? Math.max(12, Math.round(item.score / maxScore * 100)) : 0,
  }))
})

const chartInk = '#15363d'
const chartMute = '#688087'
const chartLine = '#e3ecea'
const chartTeal = '#00586D'
const chartTip = { backgroundColor: '#003d4c', borderWidth: 0, padding: [8, 10] as [number, number], textStyle: { color: '#fff', fontSize: 12 } }

const radarOption = computed<EChartsCoreOption>(() => ({
  color: [chartTeal, '#9bb0b6'],
  tooltip: chartTip,
  legend: { data: ['本期风险', '上期基线'], top: 8, itemWidth: 10, itemHeight: 10, textStyle: { color: chartMute, fontSize: 12 } },
  radar: {
    indicator: HOME_DIMS.map((item) => ({ name: item[1], max: 100 })),
    radius: '62%',
    center: ['50%', '56%'],
    axisName: { color: chartInk, fontSize: 12 },
    splitNumber: 4,
    axisLine: { lineStyle: { color: '#d7e5e2' } },
    splitLine: { lineStyle: { color: chartLine } },
    splitArea: { areaStyle: { color: ['#ffffff', '#f4faf8'] } },
  },
  series: [{
    type: 'radar',
    symbol: 'circle',
    symbolSize: 6,
    data: [
      {
        name: '本期风险',
        value: HOME_DIMS.map((item) => employeePortrait.avgDimScore(scoped.value, item[0], false)),
        areaStyle: { color: 'rgba(0,88,109,0.16)' },
        lineStyle: { color: chartTeal, width: 2 },
        itemStyle: { color: chartTeal },
      },
      {
        name: '上期基线',
        value: HOME_DIMS.map((item) => employeePortrait.avgDimScore(scoped.value, item[0], true)),
        areaStyle: { color: 'rgba(155,176,182,0.08)' },
        lineStyle: { color: '#9bb0b6', width: 2, type: 'dashed' },
        itemStyle: { color: '#9bb0b6' },
      },
    ],
  }],
}))

const donutOption = computed<EChartsCoreOption>(() => ({
  tooltip: chartTip,
  series: [{
    type: 'pie',
    radius: ['62%', '82%'],
    center: ['50%', '50%'],
    label: { show: false },
    data: WATCH_ORDER.map(([name, color]) => ({
      name,
      value: scoped.value.filter((item) => item.watch === name).length,
      itemStyle: { color },
    })),
  }],
}))

const trendOption = computed<EChartsCoreOption>(() => {
  const months = employeePortrait.seed.homeRisk.months
  const marks = months.map((_, index) => scoped.value.reduce((sum, emp) => sum + (employeePortrait.seed.homeRisk.signals[emp.id]?.marks[index] || 0), 0))
  const rels = months.map((_, index) => scoped.value.reduce((sum, emp) => sum + (employeePortrait.seed.homeRisk.signals[emp.id]?.rel[index] || 0), 0))
  return {
    color: ['#5b4db3', '#149a86'],
    tooltip: { trigger: 'axis', ...chartTip },
    legend: { data: ['轨迹标注', '外部关系发现'], top: 8, itemWidth: 10, itemHeight: 10, textStyle: { color: chartMute, fontSize: 12 } },
    grid: { left: 36, right: 16, top: 44, bottom: 28 },
    xAxis: { type: 'category', data: months, axisTick: { show: false }, axisLine: { lineStyle: { color: chartLine } }, axisLabel: { color: chartMute, fontSize: 12 } },
    yAxis: { type: 'value', minInterval: 1, axisLabel: { color: chartMute, fontSize: 11 }, splitLine: { lineStyle: { color: '#eef3f2' } } },
    series: [
      { name: '轨迹标注', type: 'bar', barWidth: 12, data: marks, itemStyle: { borderRadius: [4, 4, 0, 0] } },
      { name: '外部关系发现', type: 'bar', barWidth: 12, data: rels, itemStyle: { borderRadius: [4, 4, 0, 0] } },
    ],
  }
})

onMounted(() => {
  const query = String(route.query.keyword || '').trim()
  if (query) keyword.value = query
})

function watchCardTone(emp: (typeof employees)[number]) {
  const tone = employeePortrait.watchTone(employeePortrait.displayWatch(emp))
  if (tone === 'warning') return 'warn'
  if (tone === 'success') return 'ok'
  return 'danger'
}
function applyStat(item: { key: string; valueKey?: string }) {
  if (item.key === 'all') { resetHome(); return }
  if (item.key === 'status') homeStatus.value = homeStatus.value === item.valueKey ? '' : String(item.valueKey || '')
  if (item.key === 'watch') homeWatch.value = homeWatch.value === item.valueKey ? '' : String(item.valueKey || '')
  if (item.key === 'risk') riskLevel.value = riskLevel.value === item.valueKey ? '' : String(item.valueKey || '')
  if (item.key === 'weak') weakOnly.value = !weakOnly.value
  if (item.key === 'mark') markedOnly.value = !markedOnly.value
  if (item.key === 'rel') relOnly.value = !relOnly.value
}
function resetHome() {
  homeOrg.value = ''
  homeWatch.value = ''
  homeStatus.value = ''
  weakOnly.value = false
  markedOnly.value = false
  relOnly.value = false
  riskLevel.value = ''
}
function clearTable() {
  keyword.value = ''
  tableOrg.value = ''
  tableWatch.value = ''
  tableStatus.value = ''
}
function onRadarClick(params: ECElementEvent) {
  const name = String(params.name || '')
  if (HOME_DIMS.some((item) => item[1] === name)) homeDim.value = name
}
function onWatchClick(params: ECElementEvent) {
  const name = String(params.name || '')
  if (name) homeWatch.value = homeWatch.value === name ? '' : name
}
function openDetail(id: string) {
  router.push(`/supervision/employees/${id}`)
}
</script>
