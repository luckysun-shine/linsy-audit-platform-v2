<template>
  <section class="ui-page ui-stack partner-page">
    <PartnerModuleNav />
    <header class="page-hero">
      <div>
        <p class="ui-eyebrow">PARTNER QUERY LIBRARY</p>
        <h1>合作商查询库 <span class="ui-status ui-status--info">在库 {{ summary.totalPartners.toLocaleString('zh-CN') }} 家</span></h1>
        <span>融合合作商库、自建爬虫工商库与业务体量数据，提供检索、画像、关联穿透和异常规则命中查询。</span>
      </div>
      <div class="partner-hero-actions">
        <div class="partner-tabs">
          <button :class="{ active: view === 'overview' }" type="button" @click="view = 'overview'">分析总览</button>
          <button :class="{ active: view === 'directory' }" type="button" @click="view = 'directory'">全部合作商 {{ summary.totalPartners.toLocaleString('zh-CN') }}</button>
        </div>
        <button type="button" @click="notify('已刷新分析视图（演示数据）')">刷新分析</button>
      </div>
    </header>

    <PartnerDemoNotice />

    <section class="partner-kpi-grid">
      <button class="ui-card partner-kpi" type="button" @click="jumpDirectory()">
        <div class="partner-kpi-head"><small>合作商总数</small><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 14V5.5L8 2l5 3.5V14H9.5V9h-3v5H3z" fill="currentColor"/></svg></div>
        <strong class="ui-kpi-value">{{ summary.totalPartners.toLocaleString('zh-CN') }}</strong>
        <em>合作中 {{ summary.activePartners.toLocaleString('zh-CN') }} 家</em>
      </button>
      <button class="ui-card partner-kpi is-high" type="button" @click="jumpDirectory({ risk: '高风险' })">
        <div class="partner-kpi-head"><small>高风险合作商</small><span class="ui-status ui-status--danger">+4 本周</span></div>
        <strong class="ui-kpi-value" style="color: var(--color-danger)">{{ summary.highRiskCount }}</strong>
        <em>中风险 {{ summary.midRiskCount }} · 占比 1.35%</em>
      </button>
      <button class="ui-card partner-kpi" type="button" @click="jumpDirectory({ risk: '中风险' })">
        <div class="partner-kpi-head"><small>中风险合作商</small><svg viewBox="0 0 16 16" aria-hidden="true" style="color:var(--color-warning)"><path d="M8 1.6 15 14H1L8 1.6zm0 4.2v3.8m0 2.2v.8" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/></svg></div>
        <strong class="ui-kpi-value" style="color: var(--color-warning)">{{ summary.midRiskCount }}</strong>
        <em>低风险 {{ summary.lowRiskCount.toLocaleString('zh-CN') }} 家</em>
      </button>
      <button class="ui-card partner-kpi" type="button" @click="jumpDirectory({ risk: '高风险' })">
        <div class="partner-kpi-head"><small>涉险合作体量</small><svg viewBox="0 0 16 16" aria-hidden="true" style="color:var(--color-warning)"><ellipse cx="8" cy="4.2" rx="5" ry="2" fill="none" stroke="currentColor" stroke-width="1.3"/><path d="M3 4.2v3.4c0 1.1 2.2 2 5 2s5-.9 5-2V4.2M3 7.6V11c0 1.1 2.2 2 5 2s5-.9 5-2V7.6" fill="none" stroke="currentColor" stroke-width="1.3"/></svg></div>
        <strong class="ui-kpi-value">{{ formatWan(summary.exposedVolumeWan) }}</strong>
        <em>占近12月总体量 2.6%</em>
      </button>
      <button class="ui-card partner-kpi" type="button" @click="router.push('/supervision/partners/clusters')">
        <div class="partner-kpi-head"><small>高风险关联团伙</small><svg viewBox="0 0 16 16" aria-hidden="true" style="color:#6b5ed1"><circle cx="4" cy="5" r="2" fill="currentColor"/><circle cx="12" cy="5" r="2" fill="currentColor"/><circle cx="8" cy="12" r="2" fill="currentColor"/><path d="M5.6 6.2 7 10.2M10.4 6.2 9 10.2M6 5h4" fill="none" stroke="currentColor" stroke-width="1.2"/></svg></div>
        <strong class="ui-kpi-value">{{ summary.highRiskClusters }}<small> 个</small></strong>
        <em>累计识别团伙 {{ summary.totalClusters }} 个</em>
      </button>
      <button class="ui-card partner-kpi" type="button" @click="router.push('/system/data-sync?tab=partner-align')">
        <div class="partner-kpi-head"><small>三库对齐率</small><svg viewBox="0 0 16 16" aria-hidden="true" style="color:var(--color-success)"><circle cx="8" cy="8" r="6.2" fill="none" stroke="currentColor" stroke-width="1.3"/><path d="m5 8.1 2 2 4-4.2" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/></svg></div>
        <strong class="ui-kpi-value" style="color: var(--color-success)">{{ summary.alignRate }}%</strong>
        <em>待人工核对 {{ summary.unmatchedCount }} 家</em>
      </button>
    </section>

    <template v-if="view === 'overview'">
      <section class="partner-shortcuts">
        <button class="ui-card partner-shortcut" type="button" @click="router.push('/supervision/partners/relation-graph?mode=path')">
          <i>路</i>
          <span><strong>两点路径查询（围标排查）</strong><small>输入任意两家企业，挖掘 1–4 跳最短关联路径</small></span>
          <b>→</b>
        </button>
        <button class="ui-card partner-shortcut tone-person" type="button" @click="router.push('/supervision/partners/person-search')">
          <i>人</i>
          <span><strong>自然人反查（含同名消歧）</strong><small>按姓名/手机号查名下所有任职、持股合作商与体量</small></span>
          <b>→</b>
        </button>
        <button class="ui-card partner-shortcut tone-cluster" type="button" @click="router.push('/supervision/partners/clusters')">
          <i>系</i>
          <span><strong>关联团伙合并体量</strong><small>识别「XX系」马甲公司群组，防止拆单规避阈值</small></span>
          <b>→</b>
        </button>
      </section>

      <section class="partner-overview-grid">
        <article class="ui-card partner-card">
          <div class="ui-toolbar">
            <div>
              <p class="ui-eyebrow">RISK × VOLUME MATRIX</p>
              <h2 class="ui-section-title">体量 × 风险四象限靶区图（重点样本）</h2>
              <p class="partner-muted">横轴按体量对数铺开，避免头部大额合作商把其余点挤到左侧；右上角为「高体量 × 高风险」关注区。气泡大小代表命中规则数，点击直达合作商画像</p>
            </div>
            <div class="partner-legend">
              <span><i style="background:#d44953"></i>高风险</span>
              <span><i style="background:#c87b16"></i>中风险</span>
              <span><i style="background:#0f8a74"></i>低风险</span>
            </div>
          </div>
          <div class="partner-chart-fill" style="--chart-min: 380px">
            <AppEChart :option="matrixOption" height="100%" @chart-click="onMatrixClick" />
          </div>
        </article>
        <article class="ui-card partner-card">
          <div class="ui-toolbar">
            <div>
              <p class="ui-eyebrow">HIGH RISK DIRECTORY</p>
              <h2 class="ui-section-title">高风险合作商速查（Top 5）</h2>
              <p class="partner-muted">按风险评分与近 12 月体量排序，点击进入全面画像</p>
            </div>
            <button type="button" @click="jumpDirectory({ risk: '高风险' })">查看全部 →</button>
          </div>
          <div class="partner-focus-list">
            <button v-for="item in highRiskTop" :key="item.id" type="button" @click="openPartner(item.id)">
              <b class="partner-score" :class="riskTone(item.riskLevel)">{{ item.riskScore }}</b>
              <span>
                <strong>{{ item.name }}</strong>
                <span v-if="item.icStatus.includes('吊销')" class="ui-status ui-status--danger">{{ item.icStatus }}</span>
                <small>{{ item.evidence[0]?.title || '查看工商、体量与关联画像' }}</small>
                <em>{{ formatWan(item.volume12m) }} · {{ item.department }} · {{ item.hitRules.join(' / ') || '无命中规则' }}</em>
              </span>
              <i>→</i>
            </button>
          </div>
        </article>
      </section>

      <section class="partner-trend-grid">
        <article class="ui-card partner-card">
          <div class="ui-toolbar">
            <div>
              <p class="ui-eyebrow">RISK TREND</p>
              <h2 class="ui-section-title">风险对象与规则命中趋势</h2>
            </div>
            <div class="partner-tabs">
              <button :class="{ active: trendRange === '6m' }" type="button" @click="trendRange = '6m'">近6月</button>
              <button :class="{ active: trendRange === '12m' }" type="button" @click="trendRange = '12m'">近12月</button>
            </div>
          </div>
          <div class="partner-chart-fill"><AppEChart :option="trendOption" height="100%" /></div>
        </article>
        <article class="ui-card partner-card">
          <p class="ui-eyebrow">RULE DISTRIBUTION</p>
          <h2 class="ui-section-title">异常规则类别命中分布</h2>
          <div class="partner-chart-fill"><AppEChart :option="ruleOption" height="100%" /></div>
        </article>
        <article class="ui-card partner-card">
          <p class="ui-eyebrow">DEPARTMENT EXPOSURE</p>
          <h2 class="ui-section-title">归口部门涉险体量排行</h2>
          <p class="partner-muted">点击部门下钻筛选对应合作商</p>
          <div class="partner-rank">
            <button v-for="item in departments" :key="item.name" type="button" @click="jumpDirectory({ risk: '高风险', department: item.name })">
              <div class="partner-rank-head"><span>{{ item.name }} <small class="partner-muted">({{ item.highRisk }}家高危)</small></span><b>{{ formatWan(item.exposedWan) }}</b></div>
              <i><em :style="{ width: `${Math.round(item.exposedWan / deptMax * 100)}%` }"></em></i>
            </button>
          </div>
        </article>
      </section>
    </template>

    <template v-else>
      <section class="ui-card partner-filter-bar">
        <el-input v-model="keyword" clearable placeholder="搜索公司名、信用代码、法人、手机号、收款账号..." style="flex: 1; min-width: 240px" />
        <el-select v-model="risk" style="width: 140px">
          <el-option label="全部风险等级" value="全部" />
          <el-option label="高风险" value="高风险" />
          <el-option label="中风险" value="中风险" />
          <el-option label="低风险" value="低风险" />
        </el-select>
        <el-select v-model="department" style="width: 160px">
          <el-option label="全部归口部门" value="全部" />
          <el-option v-for="item in departments" :key="item.name" :label="item.name" :value="item.name" />
        </el-select>
        <el-select v-model="icStatus" style="width: 150px">
          <el-option label="全部工商状态" value="全部" />
          <el-option label="存续/在业" value="存续" />
          <el-option label="异常/吊销" value="吊销，未注销" />
        </el-select>
        <el-select v-model="sort" style="width: 170px">
          <el-option label="按风险评分降序" value="score_desc" />
          <el-option label="按近12月体量降序" value="vol_desc" />
          <el-option label="按命中规则数降序" value="rules_desc" />
        </el-select>
        <button type="button" @click="resetFilters">重置</button>
        <button class="primary" type="button" @click="notify('导出仅作演示，正式环境将带水印并记审计日志')">导出</button>
      </section>
      <section class="ui-card">
        <div class="ui-toolbar" style="padding: 12px 16px">
          <span>当前展示精选样本 <strong>{{ filtered.length }}</strong> 家（全库共 {{ summary.totalPartners.toLocaleString('zh-CN') }} 家，支持按任意条件组合检索）</span>
          <span class="partner-muted">敏感字段默认脱敏，点击眼睛图标显隐将记录操作日志</span>
        </div>
        <div class="partner-table-wrap">
          <table class="partner-table">
            <thead>
              <tr>
                <th>评分</th><th>合作商名称 / 信用代码</th><th>归口部门 / 品类</th><th>近12月体量</th>
                <th>工商状态</th><th>实缴 / 参保</th><th>法人</th><th>命中规则 / 团伙</th><th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="!filtered.length"><td colspan="9" class="ui-empty">没有符合筛选条件的合作商</td></tr>
              <tr v-for="item in filtered" :key="item.id" class="is-clickable" @click="openPartner(item.id)">
                <td><b class="partner-score" :class="riskTone(item.riskLevel)">{{ item.riskScore }}</b></td>
                <td>
                  <a href="#" @click.prevent.stop="openPartner(item.id)">{{ item.name }}</a>
                  <div class="partner-muted">{{ item.creditCode }} · {{ item.id }}</div>
                </td>
                <td>{{ item.department }}<div class="partner-muted">{{ item.category }}</div></td>
                <td>{{ formatWan(item.volume12m) }}<div class="partner-muted">{{ item.orderCount12m }} 笔</div></td>
                <td><span class="ui-status" :class="item.icStatus.includes('吊销') ? 'ui-status--danger' : 'ui-status--success'">{{ item.icStatus }}</span></td>
                <td>
                  <div>实缴：{{ item.paidCapital.replace('人民币', '') }}</div>
                  <div :style="{ color: item.insuredCount <= 1 && item.volume12m >= 100 ? 'var(--color-danger)' : 'var(--color-text-secondary)' }">参保：{{ item.insuredCount }} 人</div>
                </td>
                <td><a href="#" @click.prevent.stop="openPerson(item)">{{ item.legalPerson }}</a></td>
                <td>
                  <div class="partner-chip-row">
                    <span v-for="rule in item.hitRules" :key="rule" class="partner-tag">{{ rule }}</span>
                    <span v-if="item.clusterName" class="ui-status ui-status--info">{{ item.clusterName }}</span>
                    <span v-for="tag in item.listTags" :key="tag" class="ui-status" :class="tag === '黑名单' ? 'ui-status--danger' : tag === '白名单' ? 'ui-status--success' : 'ui-status--warning'">{{ tag }}</span>
                  </div>
                </td>
                <td>
                  <div class="partner-row-actions">
                    <button type="button" @click.stop="openPartner(item.id)">档案</button>
                    <button type="button" @click.stop="router.push(`/supervision/partners/relation-graph?id=${item.id}`)">图谱</button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>
    <div v-if="toast" class="partner-notice">{{ toast }}</div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import type { ECElementEvent, EChartsCoreOption } from 'echarts/core'
import AppEChart from '@/components/charts/AppEChart.vue'
import PartnerDemoNotice from './PartnerDemoNotice.vue'
import PartnerModuleNav from './PartnerModuleNav.vue'
import { formatWan, partnerQuery, riskTone, type PartnerRecord, type PartnerSort } from '@/api/partnerQuery'
import './partner.css'

const route = useRoute()
const router = useRouter()
const summary = partnerQuery.summary
const departments = partnerQuery.departments
const view = ref<'overview' | 'directory'>(route.query.tab === 'directory' ? 'directory' : 'overview')
const trendRange = ref<'6m' | '12m'>('6m')
const keyword = ref('')
const risk = ref('全部')
const department = ref('全部')
const icStatus = ref('全部')
const sort = ref<PartnerSort>('score_desc')
const toast = ref('')
let timer: number | undefined

const filtered = computed(() => partnerQuery.listPartners({
  keyword: keyword.value, risk: risk.value, department: department.value, icStatus: icStatus.value, sort: sort.value,
}))
const highRiskTop = computed(() => partnerQuery.listPartners({ risk: '高风险', sort: 'score_desc' }).slice(0, 5))
const deptMax = computed(() => Math.max(...departments.map((item) => item.exposedWan)))

const matrixOption = computed<EChartsCoreOption>(() => {
  const partners = partnerQuery.getPartners().filter((item) => item.volume12m > 0)
  return {
    grid: { top: 28, right: 18, bottom: 42, left: 12, containLabel: true },
    tooltip: {
      backgroundColor: '#0f2c33',
      borderWidth: 0,
      textStyle: { color: '#fff', fontSize: 12 },
      formatter: (params: { data?: { partner?: PartnerRecord } }) => {
        const partner = params.data?.partner
        if (!partner) return ''
        return `${partner.name}<br/>风险评分：${partner.riskScore}（${partner.riskLevel}）<br/>近12月体量：¥${partner.volume12m}万<br/>命中规则：${partner.hitRules.join(', ') || '无'}`
      },
    },
    xAxis: { name: '近12月体量(万，对数刻度)', type: 'log', logBase: 10, min: 80, max: 4000, splitLine: { lineStyle: { color: '#eef3f2', type: 'dashed' } } },
    yAxis: { name: '风险分', type: 'value', min: 0, max: 108, splitLine: { lineStyle: { color: '#eef3f2', type: 'dashed' } } },
    series: [{
      type: 'scatter',
      symbolSize: (val: number[]) => 16 + val[2] * 6,
      data: partners.map((partner) => ({
        name: partner.short,
        value: [partner.volume12m, partner.riskScore, Math.max(1, partner.hitRules.length)],
        partner,
        itemStyle: { color: partner.riskLevel === '高风险' ? 'rgba(212,73,83,0.82)' : partner.riskLevel === '中风险' ? 'rgba(200,123,22,0.78)' : 'rgba(15,138,116,0.72)' },
      })),
      label: { show: true, position: 'top', formatter: '{b}', fontSize: 11, color: '#102a30' },
      labelLayout: { hideOverlap: true },
      markArea: { silent: true, itemStyle: { color: 'rgba(212,73,83,0.07)' }, label: { show: true, position: 'insideTopRight', formatter: '高体量高风险区', color: 'rgba(212,73,83,0.7)', fontSize: 11 }, data: [[{ xAxis: 300, yAxis: 70 }, { xAxis: 4000, yAxis: 108 }]] },
      markLine: { silent: true, symbol: 'none', lineStyle: { color: '#cad8d5', type: 'dashed' }, data: [{ yAxis: 70 }, { xAxis: 300 }] },
    }],
  }
})

const trendOption = computed<EChartsCoreOption>(() => {
  const trend = partnerQuery.trends[trendRange.value]
  return {
    tooltip: { trigger: 'axis' },
    legend: { top: 0, right: 0 },
    grid: { top: 32, right: 12, bottom: 24, left: 32 },
    xAxis: { type: 'category', data: trend.labels },
    yAxis: { type: 'value' },
    series: [
      { name: '规则命中次数', type: 'bar', data: trend.newAlerts, itemStyle: { color: '#00586d' } },
      { name: '中风险对象', type: 'bar', data: trend.closedAlerts, itemStyle: { color: '#3aefd0' } },
      { name: '高风险对象', type: 'line', data: trend.highAlerts, itemStyle: { color: '#d44953' } },
    ],
  }
})

const ruleOption = computed<EChartsCoreOption>(() => ({
  tooltip: { trigger: 'item' },
  legend: { bottom: 0 },
  series: [{ type: 'pie', radius: ['46%', '70%'], center: ['50%', '42%'], label: { show: false }, data: partnerQuery.ruleHitStats.map((item) => ({ value: item.count, name: item.category, itemStyle: { color: item.color } })) }],
}))

function notify(message: string) {
  toast.value = message
  window.clearTimeout(timer)
  timer = window.setTimeout(() => { toast.value = '' }, 2400)
}
function openPartner(id: string) { router.push(`/supervision/partners/${id}`) }
function openPerson(item: PartnerRecord) { router.push({ path: '/supervision/partners/person-search', query: { q: item.legalPerson, key: item.personKey } }) }
function jumpDirectory(payload: { risk?: string; department?: string } = {}) {
  if (payload.risk) risk.value = payload.risk
  if (payload.department) department.value = payload.department
  view.value = 'directory'
}
function resetFilters() {
  keyword.value = ''
  risk.value = '全部'
  department.value = '全部'
  icStatus.value = '全部'
  sort.value = 'score_desc'
}
function onMatrixClick(params: ECElementEvent) {
  const partner = (params.data as { partner?: PartnerRecord } | undefined)?.partner
  if (partner) openPartner(partner.id)
}
onMounted(() => {
  if (route.query.risk) jumpDirectory({ risk: String(route.query.risk) })
})
</script>
