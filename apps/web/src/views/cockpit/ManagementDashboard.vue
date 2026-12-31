<template>
  <main class="dashboard-page" :class="`role-${activeRole}`">
    <header class="dashboard-head">
      <div class="title-copy">
        <p class="eyebrow">ROLE-BASED MANAGEMENT COCKPIT</p>
        <h1>{{ profile.pageTitle }}</h1>
        <span>{{ profile.description }}</span>
      </div>
      <div class="head-actions">
        <div class="period-switch" role="group" aria-label="统计周期">
          <button
            v-for="item in periods"
            :key="item"
            type="button"
            :class="{ active: period === item }"
            @click="period = item"
          >
            {{ item }}
          </button>
        </div>
      </div>
    </header>

    <section class="identity-strip">
      <div class="identity-main">
        <span class="avatar">{{ profile.user.slice(-1) }}</span>
        <div class="identity-copy">
          <small>{{ greeting }}，{{ profile.user }}</small>
          <strong>{{ profile.role }}</strong>
          <p><el-icon><Lock /></el-icon>{{ profile.scope }}</p>
        </div>
      </div>

      <div class="role-switch">
        <span>{{ liveData ? '账号权限视图' : loadError ? '数据暂不可用' : '正在加载' }}</span>
        <div class="role-pills">
          <button
            v-for="item in roleOptions"
            :key="item.key"
            type="button"
            :class="{ active: activeRole === item.key }"
            @click="activeRole = item.key"
          >
            {{ item.short }}
          </button>
        </div>
      </div>

      <div class="data-state">
        <i :class="{ warning: Boolean(loadError) }"></i>
        <span>{{ loadError ? '正式数据暂不可用' : liveData ? '数据已同步' : '正在加载' }}</span>
        <strong class="tabular-nums">{{ dataUpdatedLabel }}</strong>
      </div>
    </section>

    <section v-if="loadError" class="dashboard-warning">
      <span>{{ loadError }}</span>
      <button type="button" @click="loadDashboard">重新连接</button>
    </section>

    <section class="metric-grid" aria-label="角色关键指标">
      <button
        v-for="metric in profile.metrics"
        :key="metric.label"
        type="button"
        class="metric-card"
        :class="metric.tone"
        @click="navigate(metric.path, metric.label)"
      >
        <span class="metric-icon"><el-icon><component :is="metric.icon" /></el-icon></span>
        <span class="metric-copy">
          <small>{{ metric.label }}</small>
          <strong class="tabular-nums">{{ metric.value }}</strong>
          <em>{{ metric.note }}</em>
        </span>
        <span class="metric-delta" :class="metric.deltaTone">
          <el-icon>
            <Top v-if="metric.deltaTone === 'good'" />
            <Bottom v-else-if="metric.deltaTone === 'bad'" />
            <Minus v-else />
          </el-icon>
          {{ metric.delta }}
        </span>
      </button>
    </section>

    <section class="primary-grid">
      <article class="panel trend-panel">
        <header class="panel-head">
          <div>
            <small>{{ profile.trendEyebrow }}</small>
            <h2>{{ profile.trendTitle }}</h2>
            <p>{{ profile.trendSubtitle }}</p>
          </div>
          <div class="chart-legend">
            <span class="series-a">{{ profile.seriesA }}</span>
            <span class="series-b">{{ profile.seriesB }}</span>
          </div>
        </header>
        <div class="chart-wrap">
          <AppEChart :option="trendOption" :height="248" @chart-click="handleTrendClick" />
        </div>
      </article>

      <article class="panel attention-panel">
        <header class="panel-head">
          <div>
            <small>TODAY'S FOCUS</small>
            <h2>{{ profile.focusTitle }}</h2>
            <p>{{ profile.focusSubtitle }}</p>
          </div>
          <b class="count-badge tabular-nums">{{ profile.focus.length }}</b>
        </header>
        <div class="attention-list">
          <p v-if="!profile.focus.length" class="panel-empty">当前没有需要优先处理的事项。</p>
          <button
            v-for="item in profile.focus"
            :key="item.title"
            type="button"
            @click="navigate(item.path, item.title)"
          >
            <i :class="item.tone"></i>
            <span>
              <strong>{{ item.title }}</strong>
              <small>{{ item.meta }}</small>
            </span>
            <em :class="item.tone">{{ item.status }}</em>
            <el-icon><ArrowRight /></el-icon>
          </button>
        </div>
        <button
          class="panel-link"
          type="button"
          @click="navigate(profile.focusPath, '全部关注事项')"
        >
          <span>进入完整工作清单</span>
          <el-icon><ArrowRight /></el-icon>
        </button>
      </article>
    </section>

    <section class="secondary-grid">
      <article class="panel pipeline-panel">
        <header class="panel-head">
          <div>
            <small>WORKFLOW</small>
            <h2>{{ profile.pipelineTitle }}</h2>
            <p>{{ profile.pipelineSubtitle }}</p>
          </div>
          <button class="head-link" type="button" @click="navigate(profile.pipelinePath, profile.pipelineTitle)">
            查看台账
          </button>
        </header>
        <div class="pipeline">
          <button
            v-for="(step, index) in profile.pipeline"
            :key="step.label"
            type="button"
            @click="navigate(profile.pipelinePath, step.label)"
          >
            <span :class="step.tone"><el-icon><component :is="step.icon" /></el-icon></span>
            <strong class="tabular-nums">{{ step.count }}</strong>
            <small>{{ step.label }}</small>
            <em>{{ step.note }}</em>
            <i v-if="index < profile.pipeline.length - 1" class="pipe-arrow"></i>
          </button>
        </div>
      </article>

      <article class="panel workload-panel">
        <header class="panel-head">
          <div>
            <small>CAPACITY</small>
            <h2>{{ profile.workloadTitle }}</h2>
            <p>{{ profile.workloadSubtitle }}</p>
          </div>
          <strong class="rate-total tabular-nums">{{ profile.workloadRate }}%</strong>
        </header>
        <div class="workload-list">
          <button
            v-for="item in profile.workload"
            :key="item.label"
            type="button"
            @click="navigate(profile.focusPath, item.label)"
          >
            <span>
              <b>{{ item.label }}</b>
              <em>{{ item.note }}</em>
            </span>
            <i class="bar-track"><u :style="{ width: `${Math.min(100, item.value)}%` }"></u></i>
            <strong class="tabular-nums">{{ item.value }}%</strong>
          </button>
        </div>
      </article>
    </section>

    <section class="bottom-grid">
      <article class="panel quick-panel">
        <header class="panel-head">
          <div>
            <small>QUICK ACTIONS</small>
            <h2>常用操作</h2>
          </div>
        </header>
        <div class="quick-actions">
          <button
            v-for="item in profile.actions"
            :key="item.label"
            type="button"
            @click="navigate(item.path, item.label)"
          >
            <span :class="item.tone"><el-icon><component :is="item.icon" /></el-icon></span>
            <strong>{{ item.label }}</strong>
            <small>{{ item.note }}</small>
            <el-icon class="arrow"><ArrowRight /></el-icon>
          </button>
        </div>
      </article>

      <article class="panel briefing-panel">
        <header class="panel-head">
          <div>
            <small>INTELLIGENCE</small>
            <h2>{{ profile.briefingTitle }}</h2>
          </div>
          <button class="icon-refresh" type="button" aria-label="刷新动态" @click="loadDashboard">
            <el-icon><Refresh /></el-icon>
          </button>
        </header>
        <div class="briefing-list">
          <p v-if="!profile.briefings.length" class="panel-empty">暂无新的审监动态。关注事项请查看上方清单。</p>
          <button
            v-for="item in profile.briefings"
            :key="item.title"
            type="button"
            @click="navigate(profile.focusPath, item.title)"
          >
            <span :class="item.tone"><el-icon><component :is="item.icon" /></el-icon></span>
            <p>
              <strong>{{ item.title }}</strong>
              <small>{{ item.detail }}</small>
            </p>
            <time>{{ item.time }}</time>
          </button>
        </div>
      </article>
    </section>
  </main>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import type { ECElementEvent, EChartsCoreOption } from 'echarts/core'
import {
  ArrowRight,
  Bell,
  Bottom,
  Briefcase,
  Calendar,
  ChatLineRound,
  CircleCheck,
  DataAnalysis,
  DataBoard,
  Document,
  DocumentAdd,
  Files,
  Finished,
  Lock,
  Minus,
  Monitor,
  Operation,
  Plus,
  Refresh,
  Search,
  Setting,
  Tickets,
  Timer,
  Top,
  TrendCharts,
} from '@element-plus/icons-vue'
import AppEChart from '@/components/charts/AppEChart.vue'
import { managementRepository, type ManagementDashboardData } from '@/api/management'
import { authStore } from '@/stores/auth'
import { notifyInfo } from '@/utils/feedback'

type RoleKey = 'chief' | 'inspectionLead' | 'auditLead' | 'digitalLead' | 'inspector' | 'auditor'
type Tone = 'blue' | 'green' | 'orange' | 'purple' | 'red' | 'cyan'

interface Metric {
  label: string
  value: string
  note: string
  delta: string
  deltaTone: 'good' | 'bad' | 'neutral'
  tone: Tone
  icon: any
  path: string
}

interface RoleProfile {
  role: string
  short: string
  user: string
  pageTitle: string
  description: string
  scope: string
  metrics: Metric[]
  trendEyebrow: string
  trendTitle: string
  trendSubtitle: string
  seriesA: string
  seriesB: string
  trendLabels: string[]
  trendA: number[]
  trendB: number[]
  focusTitle: string
  focusSubtitle: string
  focusPath: string
  focus: { title: string; meta: string; status: string; tone: string; path: string }[]
  pipelineTitle: string
  pipelineSubtitle: string
  pipelinePath: string
  pipeline: { label: string; count: number; note: string; tone: string; icon: any }[]
  workloadTitle: string
  workloadSubtitle: string
  workloadRate: number
  workload: { label: string; note: string; value: number }[]
  actions: { label: string; note: string; tone: Tone; icon: any; path: string }[]
  briefingTitle: string
  briefings: { title: string; detail: string; time: string; tone: Tone; icon: any }[]
}

const m = (
  label: string,
  value: string,
  note: string,
  delta: string,
  deltaTone: Metric['deltaTone'],
  tone: Tone,
  icon: any,
  path: string,
): Metric => ({ label, value, note, delta, deltaTone, tone, icon, path })

const roleAccentMap: Record<RoleKey, string> = {
  chief: '#00586D',
  inspectionLead: '#C46B32',
  inspector: '#C46B32',
  auditLead: '#3978A8',
  auditor: '#3978A8',
  digitalLead: '#6F5CC3',
}

const profiles: Record<RoleKey, RoleProfile> = {
  chief: {
    role: '审监负责人',
    short: '审监总览',
    user: '林智远',
    pageTitle: '审监决策驾驶舱',
    description: '统筹审计、监察与数字化风险监测，聚焦重大风险、资源配置和闭环成效。',
    scope: '全公司审监业务及汇总数据',
    metrics: [
      m('重大风险事项', '8', '其中 3 项需本周决策', '2 项下降', 'good', 'red', Bell, '/risk/coverage'),
      m('审监任务闭环率', '86.7%', '本期已闭环 72 项', '5.2%', 'good', 'green', CircleCheck, '/management/department-ledger'),
      m('在办审计 / 案件', '12 / 9', '跨条线协同事项 4 项', '3 项新增', 'neutral', 'blue', Briefcase, '/audit/projects'),
      m('年度挽损及止损', '328.6万', '年度目标完成 78%', '12.8%', 'good', 'purple', TrendCharts, '/audit/recoveries'),
    ],
    trendEyebrow: 'ENTERPRISE RISK',
    trendTitle: '审监风险与闭环趋势',
    trendSubtitle: '全公司风险发现与验证关闭的月度变化',
    seriesA: '风险发现',
    seriesB: '验证关闭',
    trendLabels: ['6月', '7月', '8月', '9月', '10月', '11月'],
    trendA: [88, 79, 72, 66, 58, 51],
    trendB: [42, 49, 58, 62, 70, 76],
    focusTitle: '负责人决策事项',
    focusSubtitle: '重大、逾期及跨条线事项优先',
    focusPath: '/management/department-ledger',
    focus: [
      { title: '经销商返利核算规则执行偏差', meta: '渠道运营中心 · 涉及金额 86.4 万', status: '待决策', tone: 'danger', path: '/risk/coverage' },
      { title: '材料商质量偏离案件处理方案', meta: '产品中心 · 处罚方案待审定', status: '待审定', tone: 'warning', path: '/inspection/cases' },
      { title: '离职权限回收整改跨部门协同', meta: '数字化中心 / 人力行政中心', status: '逾期 3 天', tone: 'danger', path: '/audit/rectifications' },
      { title: '11 月审监资源冲突协调', meta: '2 个项目与 1 个案件人员重叠', status: '需协调', tone: 'info', path: '/management/monthly-plan' },
    ],
    pipelineTitle: '审监事项全景',
    pipelineSubtitle: '从风险发现到验证闭环的整体流转',
    pipelinePath: '/management/department-ledger',
    pipeline: [
      { label: '风险发现', count: 128, note: '本期 +12', tone: 'blue', icon: Search },
      { label: '核查 / 实施', count: 36, note: '正常推进', tone: 'cyan', icon: Operation },
      { label: '整改跟进', count: 21, note: '3 项逾期', tone: 'orange', icon: Timer },
      { label: '验证关闭', count: 72, note: '闭环率 86.7%', tone: 'green', icon: Finished },
    ],
    workloadTitle: '条线运行健康度',
    workloadSubtitle: '进度、质量与资源负荷综合评价',
    workloadRate: 84,
    workload: [
      { label: '审计条线', note: '6 个项目在办', value: 82 },
      { label: '监察条线', note: '9 起案件在办', value: 76 },
      { label: '数字化条线', note: '15 个模型运行', value: 91 },
    ],
    actions: [
      { label: '审阅部门周报', note: '汇总各条线重点', tone: 'green', icon: Document, path: '/management/weekly-overview' },
      { label: '查看月度计划', note: '统筹资源与节点', tone: 'blue', icon: Calendar, path: '/management/monthly-plan' },
      { label: '进入风险看板', note: '穿透重大风险', tone: 'orange', icon: DataAnalysis, path: '/risk/coverage' },
    ],
    briefingTitle: '审监动态',
    briefings: [
      { title: '新增重大风险预警', detail: '产品毛利模型发现 6 条连续异常', time: '18分钟前', tone: 'red', icon: Bell },
      { title: '审计整改完成验证', detail: '采购合规项目关闭 3 项问题', time: '42分钟前', tone: 'green', icon: CircleCheck },
      { title: '监察案件提交结论', detail: 'JC2026065 已进入结论审定', time: '1小时前', tone: 'orange', icon: Tickets },
    ],
  },
  inspectionLead: {
    role: '监察负责人',
    short: '监察负责人',
    user: '周敏',
    pageTitle: '监察指挥工作台',
    description: '掌握举报线索、案件调查、问责挽损与队伍负荷，推动重点案件及时办结。',
    scope: '监察案件、线索及画像数据',
    metrics: [
      m('待研判线索', '14', '高敏感线索 4 条', '3 条新增', 'bad', 'red', Bell, '/supervision/clues'),
      m('在办监察案件', '9', '重要紧急案件 3 起', '1 起新增', 'neutral', 'orange', Tickets, '/inspection/cases'),
      m('案件按期办结率', '81%', '2 起接近时限', '4.3%', 'good', 'green', CircleCheck, '/inspection/dashboard'),
      m('问责 / 挽损', '18人 / 126万', '本年度累计成果', '8.6%', 'good', 'purple', TrendCharts, '/inspection/dashboard'),
    ],
    trendEyebrow: 'CASE OPERATIONS',
    trendTitle: '线索转案与案件办结',
    trendSubtitle: '监察业务近六个月受理及办结情况',
    seriesA: '新增受理',
    seriesB: '调查办结',
    trendLabels: ['6月', '7月', '8月', '9月', '10月', '11月'],
    trendA: [11, 15, 13, 18, 16, 14],
    trendB: [8, 9, 12, 13, 15, 12],
    focusTitle: '重点案件与线索',
    focusSubtitle: '按敏感程度和办理时限排序',
    focusPath: '/inspection/cases',
    focus: [
      { title: '材料商原材料质量偏离案件', meta: '主办：罗丝粉 · 已调查 35 天', status: '待结论', tone: 'warning', path: '/inspection/cases' },
      { title: '经销商业绩跨区转移线索', meta: '来源：实名举报 · 可信度高', status: '待立案', tone: 'danger', path: '/supervision/clues' },
      { title: '员工关联合作商未申报', meta: '已完成外围信息核验', status: '调查中', tone: 'info', path: '/inspection/cases' },
      { title: '门店服务费虚假履约线索', meta: '模型移送 · 涉及 7 家门店', status: '待研判', tone: 'warning', path: '/supervision/clues' },
    ],
    pipelineTitle: '监察案件办理漏斗',
    pipelineSubtitle: '线索研判、立案、调查与结案状态',
    pipelinePath: '/inspection/cases',
    pipeline: [
      { label: '待研判', count: 14, note: '4 条高敏感', tone: 'red', icon: Search },
      { label: '待立案', count: 5, note: '本周需决定', tone: 'orange', icon: DocumentAdd },
      { label: '调查中', count: 9, note: '2 起临期', tone: 'blue', icon: Operation },
      { label: '待结案', count: 3, note: '结论待审定', tone: 'green', icon: Finished },
    ],
    workloadTitle: '监察人员负荷',
    workloadSubtitle: '按个人在办案件与时限综合计算',
    workloadRate: 78,
    workload: [
      { label: '罗丝粉', note: '3 案 / 1 临期', value: 92 },
      { label: '生豪', note: '2 案 / 4 线索', value: 76 },
      { label: '陈立', note: '2 案 / 2 走访', value: 68 },
    ],
    actions: [
      { label: '线索研判', note: '处理待分派线索', tone: 'red', icon: Search, path: '/supervision/clues' },
      { label: '案件审定', note: '查看待审批结论', tone: 'orange', icon: Tickets, path: '/inspection/cases' },
      { label: '监察看板', note: '分析案件成果', tone: 'green', icon: DataBoard, path: '/inspection/dashboard' },
    ],
    briefingTitle: '监察动态',
    briefings: [
      { title: '收到实名举报线索', detail: '系统已完成敏感词和关联人员识别', time: '12分钟前', tone: 'red', icon: Bell },
      { title: '案件调查进展更新', detail: 'JC2026065 新增 3 份调查证据', time: '36分钟前', tone: 'blue', icon: Files },
      { title: '走访记录已提交', detail: '华南区域门店走访完成归档', time: '2小时前', tone: 'green', icon: CircleCheck },
    ],
  },
  auditLead: {
    role: '审计负责人',
    short: '审计负责人',
    user: '何静',
    pageTitle: '审计统筹工作台',
    description: '统筹审计项目计划、问题质量、整改验证与成果转化，保障项目按计划交付。',
    scope: '全部审计项目、问题、整改与挽损数据',
    metrics: [
      m('在审项目', '6', '2 个项目进入报告阶段', '1 个新增', 'neutral', 'blue', Briefcase, '/audit/projects'),
      m('审计问题', '42', '高风险问题 8 项', '6 项新增', 'bad', 'red', Bell, '/audit/issues'),
      m('整改按期率', '88.4%', '逾期整改 5 项', '3.1%', 'good', 'green', CircleCheck, '/audit/rectifications'),
      m('确认挽损', '202.6万', '待确认金额 38 万', '15.2%', 'good', 'purple', TrendCharts, '/audit/recoveries'),
    ],
    trendEyebrow: 'AUDIT PORTFOLIO',
    trendTitle: '审计计划与交付进度',
    trendSubtitle: '项目计划节点与实际完成情况',
    seriesA: '计划完成',
    seriesB: '实际完成',
    trendLabels: ['6月', '7月', '8月', '9月', '10月', '11月'],
    trendA: [6, 8, 9, 10, 12, 11],
    trendB: [5, 7, 8, 9, 11, 8],
    focusTitle: '项目管理关注',
    focusSubtitle: '里程碑、问题质量和整改逾期',
    focusPath: '/audit/projects',
    focus: [
      { title: '渠道返利专项审计报告审核', meta: '项目负责人：何静 · 报告完成 90%', status: '待审核', tone: 'warning', path: '/audit/projects' },
      { title: '采购合规审计问题定性', meta: '8 项问题待完成风险定级', status: '待定性', tone: 'danger', path: '/audit/issues' },
      { title: '离职权限整改验证', meta: '责任部门尚未补充系统截图', status: '逾期 3 天', tone: 'danger', path: '/audit/rectifications' },
      { title: '门店费用项目资源调整', meta: '现场阶段与月度盘点冲突', status: '需协调', tone: 'info', path: '/management/monthly-plan' },
    ],
    pipelineTitle: '审计项目组合',
    pipelineSubtitle: '项目从立项到归档的阶段分布',
    pipelinePath: '/audit/projects',
    pipeline: [
      { label: '计划 / 立项', count: 3, note: '1 项待审批', tone: 'purple', icon: DocumentAdd },
      { label: '现场实施', count: 6, note: '进度正常', tone: 'blue', icon: Operation },
      { label: '报告阶段', count: 2, note: '1 份待审核', tone: 'orange', icon: Document },
      { label: '完成归档', count: 9, note: '年度累计', tone: 'green', icon: Finished },
    ],
    workloadTitle: '项目人员负荷',
    workloadSubtitle: '按项目投入和问题跟进量计算',
    workloadRate: 81,
    workload: [
      { label: '何静', note: '2 项目 / 12 问题', value: 94 },
      { label: '陈凯', note: '2 项目 / 8 问题', value: 82 },
      { label: '王倩', note: '1 项目 / 6 问题', value: 66 },
    ],
    actions: [
      { label: '项目统筹', note: '查看项目组合', tone: 'blue', icon: Briefcase, path: '/audit/projects' },
      { label: '问题复核', note: '审核风险定性', tone: 'red', icon: Bell, path: '/audit/issues' },
      { label: '整改验证', note: '处理待验证事项', tone: 'green', icon: CircleCheck, path: '/audit/rectifications' },
    ],
    briefingTitle: '审计动态',
    briefings: [
      { title: '专项审计报告待审核', detail: '渠道返利项目已提交报告初稿', time: '20分钟前', tone: 'orange', icon: Document },
      { title: '新增审计问题 3 项', detail: '采购合规项目完成问题确认', time: '1小时前', tone: 'red', icon: Bell },
      { title: '整改验证通过', detail: '财务中心关闭 2 项整改任务', time: '2小时前', tone: 'green', icon: CircleCheck },
    ],
  },
  digitalLead: {
    role: '数字化负责人',
    short: '数字化负责人',
    user: '阿元',
    pageTitle: '审监数字化运营台',
    description: '监控模型运行、数据质量、需求交付和风险预警，保障数字化审监能力稳定运行。',
    scope: '模型项目、数据需求、执行记录及预警数据',
    metrics: [
      m('运行中模型', '15', '覆盖 8 个业务域', '2 个新增', 'good', 'blue', Monitor, '/models/projects'),
      m('今日模型成功率', '96.8%', '31 次成功 / 1 次失败', '1.2%', 'bad', 'green', CircleCheck, '/models/projects'),
      m('待交付数据需求', '8', '其中 3 项本周到期', '2 项新增', 'bad', 'orange', Tickets, '/models/data-requirements'),
      m('有效风险预警', '23', '高优先级预警 6 条', '4 条新增', 'neutral', 'red', Bell, '/risk/coverage'),
    ],
    trendEyebrow: 'MODEL OPERATIONS',
    trendTitle: '模型执行与有效预警',
    trendSubtitle: '近六个月模型执行量及有效风险命中',
    seriesA: '执行批次',
    seriesB: '有效预警',
    trendLabels: ['6月', '7月', '8月', '9月', '10月', '11月'],
    trendA: [62, 71, 76, 84, 92, 96],
    trendB: [18, 21, 25, 23, 31, 28],
    focusTitle: '数字化运行异常',
    focusSubtitle: '失败任务、数据质量与交付风险',
    focusPath: '/models/projects',
    focus: [
      { title: '发票红冲校验模型执行失败', meta: '数据接口超时 · 已重试 2 次', status: '需处理', tone: 'danger', path: '/models/projects' },
      { title: '产品毛利模型规则待补充', meta: '新品类规则缺失影响 6 条预警', status: '待配置', tone: 'warning', path: '/models/projects' },
      { title: '经销商补贴数据需求临期', meta: '需求人：何静 · 11月6日到期', status: '剩余 2 天', tone: 'warning', path: '/models/data-requirements' },
      { title: '合作商主数据匹配率下降', meta: '当前 94.2% · 目标不低于 98%', status: '质量异常', tone: 'danger', path: '/models/projects' },
    ],
    pipelineTitle: '模型与需求运行链路',
    pipelineSubtitle: '从需求受理到模型稳定运行',
    pipelinePath: '/models/projects',
    pipeline: [
      { label: '需求排队', count: 8, note: '3 项临期', tone: 'orange', icon: Tickets },
      { label: '开发配置', count: 4, note: '2 项待联调', tone: 'purple', icon: Setting },
      { label: '测试验证', count: 3, note: '通过率 87%', tone: 'blue', icon: Operation },
      { label: '稳定运行', count: 15, note: '成功率 96.8%', tone: 'green', icon: Monitor },
    ],
    workloadTitle: '数字化服务健康度',
    workloadSubtitle: '模型、数据与需求交付综合状态',
    workloadRate: 88,
    workload: [
      { label: '模型运行', note: '15 个生产模型', value: 97 },
      { label: '数据质量', note: '3 个质量告警', value: 86 },
      { label: '需求交付', note: '8 项待交付', value: 78 },
    ],
    actions: [
      { label: '模型运行中心', note: '维护逻辑与周期', tone: 'blue', icon: Monitor, path: '/models/projects' },
      { label: '数据需求池', note: '跟踪交付进展', tone: 'orange', icon: Tickets, path: '/models/data-requirements' },
      { label: '风险预警分析', note: '复核有效命中', tone: 'red', icon: DataAnalysis, path: '/risk/coverage' },
    ],
    briefingTitle: '数字化动态',
    briefings: [
      { title: '模型执行失败', detail: '发票红冲校验任务接口超时', time: '8分钟前', tone: 'red', icon: Bell },
      { title: '模型版本发布', detail: '产品毛利监测已升级至 V2.3', time: '46分钟前', tone: 'blue', icon: Monitor },
      { title: '数据需求已交付', detail: '员工外出分析明细完成验收', time: '2小时前', tone: 'green', icon: CircleCheck },
    ],
  },
  inspector: {
    role: '监察人员',
    short: '监察人员',
    user: '罗丝粉',
    pageTitle: '我的监察工作台',
    description: '聚焦本人承办案件、待研判线索、调查任务和走访计划，减少跨页面查找。',
    scope: '本人承办及协办的监察业务数据',
    metrics: [
      m('我的在办案件', '3', '1 起重要紧急案件', '1 起临期', 'bad', 'orange', Tickets, '/inspection/cases'),
      m('待研判线索', '5', '高可信线索 2 条', '2 条新增', 'bad', 'red', Search, '/supervision/clues'),
      m('本周调查任务', '8', '已完成 5 项', '62.5%', 'good', 'blue', Operation, '/inspection/cases'),
      m('待提交材料', '4', '结论 1 / 证据 3', '1 项减少', 'good', 'purple', Files, '/inspection/cases'),
    ],
    trendEyebrow: 'MY CASELOAD',
    trendTitle: '我的案件办理节奏',
    trendSubtitle: '近六周任务计划与实际完成情况',
    seriesA: '计划任务',
    seriesB: '已完成',
    trendLabels: ['第1周', '第2周', '第3周', '第4周', '本周', '下周'],
    trendA: [6, 7, 5, 8, 8, 6],
    trendB: [5, 7, 5, 6, 5, 0],
    focusTitle: '我的今日待办',
    focusSubtitle: '按时限与案件优先级排序',
    focusPath: '/inspection/cases',
    focus: [
      { title: '完成质量偏离案件调查结论', meta: 'JC2026065 · 今日 17:00 前', status: '今天到期', tone: 'danger', path: '/inspection/cases' },
      { title: '研判经销商业绩转移线索', meta: '实名举报 · 已等待 2 天', status: '待研判', tone: 'warning', path: '/supervision/clues' },
      { title: '补充供应商访谈证据', meta: 'JC2026065 · 缺少签字确认', status: '待补充', tone: 'info', path: '/inspection/cases' },
      { title: '提交华南门店走访记录', meta: '3 家门店 · 资料已上传', status: '待提交', tone: 'success', path: '/inspection/visits' },
    ],
    pipelineTitle: '我的案件进度',
    pipelineSubtitle: '本人主办与协办案件的当前阶段',
    pipelinePath: '/inspection/cases',
    pipeline: [
      { label: '待研判', count: 5, note: '2 条高可信', tone: 'red', icon: Search },
      { label: '调查准备', count: 1, note: '待制定方案', tone: 'purple', icon: DocumentAdd },
      { label: '调查执行', count: 2, note: '1 起临期', tone: 'blue', icon: Operation },
      { label: '结论提交', count: 1, note: '今日到期', tone: 'orange', icon: Document },
    ],
    workloadTitle: '本周任务完成度',
    workloadSubtitle: '按调查、取证、访谈与材料分类',
    workloadRate: 63,
    workload: [
      { label: '调查取证', note: '3 / 5 项', value: 60 },
      { label: '人员访谈', note: '2 / 2 项', value: 100 },
      { label: '报告材料', note: '1 / 3 项', value: 33 },
    ],
    actions: [
      { label: '登记案件进展', note: '更新调查与证据', tone: 'blue', icon: DocumentAdd, path: '/inspection/cases' },
      { label: '研判举报线索', note: '处理待办线索', tone: 'red', icon: Search, path: '/supervision/clues' },
      { label: '新增走访记录', note: '记录外出情况', tone: 'green', icon: Plus, path: '/inspection/visits' },
    ],
    briefingTitle: '与我相关',
    briefings: [
      { title: '负责人添加审核意见', detail: '质量偏离案件结论需补充制度依据', time: '15分钟前', tone: 'orange', icon: ChatLineRound },
      { title: '新增协办任务', detail: '经销商线索分派一项数据核查', time: '38分钟前', tone: 'blue', icon: Bell },
      { title: '证据材料上传成功', detail: '供应商访谈记录已归档', time: '1小时前', tone: 'green', icon: Files },
    ],
  },
  auditor: {
    role: '审计人员',
    short: '审计人员',
    user: '陈凯',
    pageTitle: '我的审计工作台',
    description: '集中展示本人项目、审计程序、问题底稿与整改验证任务，突出节点和交付。',
    scope: '本人负责或参与的审计项目数据',
    metrics: [
      m('参与项目', '2', '1 个项目处于现场阶段', '进度正常', 'neutral', 'blue', Briefcase, '/audit/projects'),
      m('待完善问题', '6', '高风险问题 2 项', '2 项新增', 'bad', 'red', Bell, '/audit/issues'),
      m('待验证整改', '4', '其中 1 项已逾期', '1 项减少', 'good', 'orange', Timer, '/audit/rectifications'),
      m('本周底稿完成率', '75%', '已完成 9 / 12 份', '8.3%', 'good', 'green', CircleCheck, '/audit/projects'),
    ],
    trendEyebrow: 'MY AUDIT PLAN',
    trendTitle: '我的审计任务完成情况',
    trendSubtitle: '近六周计划任务与实际交付',
    seriesA: '计划任务',
    seriesB: '完成任务',
    trendLabels: ['第1周', '第2周', '第3周', '第4周', '本周', '下周'],
    trendA: [8, 7, 9, 8, 12, 7],
    trendB: [8, 6, 8, 8, 9, 0],
    focusTitle: '我的交付清单',
    focusSubtitle: '底稿、问题与整改验证集中处理',
    focusPath: '/audit/projects',
    focus: [
      { title: '完成采购询比价穿行测试底稿', meta: '采购合规审计 · 今日 18:00 前', status: '今天到期', tone: 'danger', path: '/audit/projects' },
      { title: '补充返利问题金额测算依据', meta: '问题 AI-2026-018 · 负责人退回', status: '待完善', tone: 'warning', path: '/audit/issues' },
      { title: '验证离职权限回收整改', meta: '数字化中心 · 已逾期 1 天', status: '已逾期', tone: 'danger', path: '/audit/rectifications' },
      { title: '确认门店费用抽样清单', meta: '共 36 个样本 · 已确认 28 个', status: '进行中', tone: 'info', path: '/audit/projects' },
    ],
    pipelineTitle: '我的审计任务',
    pipelineSubtitle: '本人工作项按交付类型分布',
    pipelinePath: '/audit/projects',
    pipeline: [
      { label: '审计程序', count: 12, note: '完成 9 项', tone: 'blue', icon: Operation },
      { label: '审计底稿', count: 8, note: '2 份待复核', tone: 'purple', icon: Document },
      { label: '问题记录', count: 6, note: '2 项待定性', tone: 'red', icon: Bell },
      { label: '整改验证', count: 4, note: '1 项逾期', tone: 'orange', icon: CircleCheck },
    ],
    workloadTitle: '本周工作完成度',
    workloadSubtitle: '按项目任务与交付物统计',
    workloadRate: 75,
    workload: [
      { label: '采购合规审计', note: '7 / 9 项', value: 78 },
      { label: '门店费用审计', note: '4 / 6 项', value: 67 },
      { label: '整改验证任务', note: '3 / 4 项', value: 75 },
    ],
    actions: [
      { label: '更新项目底稿', note: '录入程序与结论', tone: 'blue', icon: Document, path: '/audit/projects' },
      { label: '登记审计问题', note: '补充事实与定性', tone: 'red', icon: DocumentAdd, path: '/audit/issues' },
      { label: '执行整改验证', note: '处理待验证任务', tone: 'green', icon: CircleCheck, path: '/audit/rectifications' },
    ],
    briefingTitle: '与我相关',
    briefings: [
      { title: '底稿复核意见已更新', detail: '询比价底稿需补充样本选择依据', time: '10分钟前', tone: 'orange', icon: ChatLineRound },
      { title: '整改材料已提交', detail: '数字化中心上传权限回收证明', time: '35分钟前', tone: 'blue', icon: Files },
      { title: '问题定性已通过', detail: '供应商准入问题确认为中风险', time: '2小时前', tone: 'green', icon: CircleCheck },
    ],
  },
}

const router = useRouter()
const activeRole = ref<RoleKey>('chief')
const period = ref('本月')
const periods = ['本月', '本季度', '本年度']
const liveData = ref<ManagementDashboardData | null>(null)
const loadError = ref('')
const currentPeriod = new Date().toISOString().slice(0, 7)
const scopeMap: Record<string, string> = { 本月: 'month', 本季度: 'quarter', 本年度: 'year' }

const roleOptions = computed(() => {
  const all = (Object.entries(profiles) as [RoleKey, RoleProfile][]).map(([key, item]) => ({
    key,
    short: item.short,
  }))
  return liveData.value && !liveData.value.canSwitchRole
    ? all.filter(item => item.key === activeRole.value)
    : all
})

const profile = computed<RoleProfile>(() => {
  const base = profiles[activeRole.value]
  const data = liveData.value
  if (!data || data.roleKey !== activeRole.value) {
    return {
      ...base,
      user: authStore.state.user?.name || '当前用户',
      metrics: base.metrics.map(item => ({ ...item, value: '—', note: loadError.value ? '正式数据暂不可用' : '正在加载正式数据', delta: '', deltaTone: 'neutral' })),
      trendA: base.trendA.map(() => 0),
      trendB: base.trendB.map(() => 0),
      focus: [],
      pipeline: base.pipeline.map(item => ({ ...item, count: 0, note: '—' })),
      workloadTitle: '承办人事项量',
      workloadSubtitle: '按本统计周期承办事项数，相对最高承办人折算',
      workload: [],
      workloadRate: 0,
      briefings: [],
    }
  }
  return {
    ...base,
    role: data.roleName,
    user: data.user,
    scope: data.scope,
    metrics: base.metrics.map((item, index) =>
      data.metrics[index]
        ? { ...item, ...data.metrics[index], tone: data.metrics[index].tone as Tone, delta: '实时', deltaTone: 'neutral' }
        : item,
    ),
    trendTitle: data.trend.title,
    trendSubtitle: `${data.trend.seriesA}与${data.trend.seriesB}的月度数量`,
    seriesA: data.trend.seriesA,
    seriesB: data.trend.seriesB,
    trendLabels: data.trend.labels,
    trendA: data.trend.a,
    trendB: data.trend.b,
    focus: data.focus,
    pipeline: base.pipeline.map((item, index) => (data.pipeline[index] ? { ...item, ...data.pipeline[index] } : item)),
    workloadTitle: '承办人事项量',
    workloadSubtitle: '按本统计周期承办事项数，相对最高承办人折算',
    workload: data.workload,
    briefings: [],
    workloadRate: data.workload.length
      ? Math.round(data.workload.reduce((sum, item) => sum + item.value, 0) / data.workload.length)
      : base.workloadRate,
  }
})

const greeting = computed(() =>
  new Date().getHours() < 12 ? '上午好' : new Date().getHours() < 18 ? '下午好' : '晚上好',
)
const dataUpdatedLabel = computed(() =>
  liveData.value
    ? new Date(liveData.value.updatedAt).toLocaleString('zh-CN', {
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
      })
    : '等待正式数据',
)

const trendOption = computed<EChartsCoreOption>(() => {
  const accent = roleAccentMap[activeRole.value] || '#00586D'
  return {
    color: [accent, '#14B89F'],
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(0, 88, 109, 0.05)' } },
      backgroundColor: '#0F262E',
      borderColor: '#0F262E',
      textStyle: { color: '#FFFFFF', fontSize: 12 },
    },
    grid: { top: 18, right: 16, bottom: 26, left: 38, containLabel: false },
    xAxis: {
      type: 'category',
      data: profile.value.trendLabels,
      axisLine: { lineStyle: { color: '#DCE5E6' } },
      axisTick: { show: false },
      axisLabel: { color: '#5A7178', fontSize: 12 },
    },
    yAxis: {
      type: 'value',
      splitNumber: 4,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: '#83989E', fontSize: 11 },
      splitLine: { lineStyle: { color: '#EDF2F2', type: 'dashed' } },
    },
    series: [
      {
        name: profile.value.seriesA,
        type: 'bar',
        barMaxWidth: 22,
        barGap: '24%',
        itemStyle: { borderRadius: [6, 6, 0, 0] },
        data: profile.value.trendA,
      },
      {
        name: profile.value.seriesB,
        type: 'bar',
        barMaxWidth: 22,
        itemStyle: { borderRadius: [6, 6, 0, 0] },
        data: profile.value.trendB,
      },
    ],
  }
})

function handleTrendClick(params: ECElementEvent) {
  const idx = params.dataIndex
  const label = profile.value.trendLabels[idx]
  if (!label) return
  notifyInfo(`${label}：${profile.value.seriesA} ${profile.value.trendA[idx]}，${profile.value.seriesB} ${profile.value.trendB[idx]}`)
}

function navigate(path: string, label: string) {
  if (path) router.push(path)
  else notifyInfo(`已打开：${label}`)
}

async function loadDashboard() {
  loadError.value = ''
  try {
    const result = await managementRepository.dashboard(currentPeriod, activeRole.value, scopeMap[period.value])
    liveData.value = result.data
    if (activeRole.value !== result.data.roleKey) activeRole.value = result.data.roleKey
  } catch {
    liveData.value = null
    loadError.value = '管理看板暂时无法加载，请稍后重试。当前没有展示预览样例。'
  }
}

watch([activeRole, period], loadDashboard)
onMounted(loadDashboard)
</script>

<style scoped>
.dashboard-page {
  --role-accent: #00586d;
  display: block !important;
  max-width: 1780px;
  margin: 0 auto;
  padding: 24px 28px 48px;
  color: var(--color-text);
}

.role-inspectionLead,
.role-inspector {
  --role-accent: #c46b32;
}

.role-auditLead,
.role-auditor {
  --role-accent: #3978a8;
}

.role-digitalLead {
  --role-accent: #6f5cc3;
}

/* ── Header ── */
.dashboard-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 20px;
  margin-bottom: 18px;
}

.eyebrow {
  margin: 0 0 6px;
  color: var(--linsy-accent-text);
  font-size: 12px;
  font-weight: var(--weight-semibold);
  letter-spacing: 0.14em;
}

.title-copy h1 {
  margin: 0;
  color: var(--color-text);
  font-size: 26px;
  font-weight: var(--weight-semibold);
  letter-spacing: -0.02em;
}

.title-copy > span {
  display: block;
  margin-top: 6px;
  color: var(--color-text-secondary);
  font-size: 13px;
}

.head-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}

.period-switch {
  display: flex;
  padding: 3px;
  border: 1px solid var(--color-border-strong);
  border-radius: 10px;
  background: var(--color-surface);
}

.period-switch button {
  height: 30px;
  padding: 0 12px;
  border: 0;
  border-radius: 7px;
  color: var(--color-text-secondary);
  font-size: 13px;
  font-weight: var(--weight-medium);
  background: transparent;
  cursor: pointer;
  transition: background-color var(--motion-fast), color var(--motion-fast);
}

.period-switch button.active {
  color: #ffffff;
  background: var(--role-accent);
}

.export-btn {
  height: 38px;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 0 14px;
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-sm);
  color: var(--linsy-immersive);
  font-size: 13px;
  font-weight: var(--weight-medium);
  background: var(--color-surface);
  cursor: pointer;
  transition: border-color var(--motion-fast), background-color var(--motion-fast);
}

.export-btn:hover {
  border-color: var(--linsy-immersive);
  background: var(--linsy-immersive-soft);
}

/* ── Identity Strip ── */
.identity-strip {
  display: grid;
  grid-template-columns: auto 1fr auto;
  align-items: center;
  gap: 24px;
  margin-bottom: 14px;
  padding: 14px 18px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  background: linear-gradient(105deg, #ffffff 0%, #f4faf9 100%);
  box-shadow: var(--shadow-card);
}

.identity-main {
  display: flex;
  align-items: center;
  gap: 12px;
}

.avatar {
  width: 44px;
  height: 44px;
  display: grid;
  place-items: center;
  border-radius: 12px;
  color: #ffffff;
  font-size: 16px;
  font-weight: var(--weight-semibold);
  background: linear-gradient(145deg, var(--role-accent), #14b89f);
}

.identity-copy small,
.identity-copy strong,
.identity-copy p {
  display: block;
  margin: 0;
}

.identity-copy small {
  color: var(--color-text-secondary);
  font-size: 12px;
}

.identity-copy strong {
  margin-top: 2px;
  color: var(--color-text);
  font-size: 15px;
  font-weight: var(--weight-semibold);
}

.identity-copy p {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-top: 2px;
  color: var(--color-text-tertiary);
  font-size: 12px;
}

.role-switch {
  min-width: 0;
  text-align: center;
}

.role-switch > span {
  display: block;
  margin-bottom: 6px;
  color: var(--color-text-tertiary);
  font-size: 12px;
}

.role-pills {
  display: flex;
  justify-content: center;
  gap: 6px;
  overflow-x: auto;
  scrollbar-width: none;
}

.role-pills button {
  flex: 0 0 auto;
  height: 30px;
  padding: 0 11px;
  border: 1px solid transparent;
  border-radius: 8px;
  color: var(--color-text-secondary);
  font-size: 12px;
  font-weight: var(--weight-medium);
  background: var(--color-surface-muted);
  cursor: pointer;
  transition: all var(--motion-fast);
}

.role-pills button:hover {
  color: var(--color-text);
}

.role-pills button.active {
  border-color: rgba(0, 88, 109, 0.2);
  color: var(--role-accent);
  font-weight: var(--weight-semibold);
  background: var(--color-surface);
  box-shadow: var(--shadow-subtle);
}

.data-state {
  display: grid;
  grid-template-columns: 8px auto;
  align-items: center;
  gap: 4px 6px;
  text-align: right;
}

.data-state i {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--color-success);
  box-shadow: 0 0 0 4px rgba(13, 138, 114, 0.14);
}

.data-state i.warning {
  background: var(--color-warning);
  box-shadow: 0 0 0 4px rgba(217, 130, 43, 0.16);
}

.data-state span {
  color: var(--color-text-secondary);
  font-size: 12px;
}

.data-state strong {
  grid-column: 1 / -1;
  color: var(--color-text-tertiary);
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: var(--weight-medium);
}

.dashboard-warning {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 14px;
  padding: 10px 14px;
  border: 1px solid rgba(217, 130, 43, 0.3);
  border-radius: var(--radius-sm);
  color: #8a5315;
  font-size: 13px;
  background: var(--color-warning-soft);
}

.dashboard-warning button {
  height: 30px;
  padding: 0 12px;
  border: 1px solid rgba(217, 130, 43, 0.4);
  border-radius: 7px;
  color: #8a5315;
  font-size: 12px;
  background: #ffffff;
  cursor: pointer;
}

/* ── KPI Metric Grid ── */
.metric-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 200px), 1fr));
  gap: 14px;
  margin-bottom: 16px;
}

.metric-card {
  position: relative;
  min-width: 0;
  display: grid;
  grid-template-columns: auto 1fr auto;
  align-items: start;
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

.metric-card:hover {
  transform: translateY(-2px);
  border-color: rgba(0, 88, 109, 0.2);
  box-shadow: var(--shadow-float);
}

.metric-icon {
  width: 42px;
  height: 42px;
  display: grid;
  place-items: center;
  border-radius: 12px;
  font-size: 20px;
}

.metric-copy small,
.metric-copy strong,
.metric-copy em {
  display: block;
}

.metric-copy small {
  color: var(--color-text-secondary);
  font-size: 13px;
}

.metric-copy strong {
  margin: 5px 0 3px;
  color: var(--color-text);
  font-family: var(--font-mono);
  font-size: 26px;
  font-weight: var(--weight-semibold);
  line-height: 1.15;
}

.metric-copy em {
  color: var(--color-text-tertiary);
  font-size: 12px;
  font-style: normal;
}

.metric-delta {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 3px 7px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: var(--weight-medium);
  white-space: nowrap;
}

.metric-delta.good {
  color: var(--color-success);
  background: var(--color-success-soft);
}

.metric-delta.bad {
  color: var(--color-danger);
  background: var(--color-danger-soft);
}

.metric-delta.neutral {
  color: var(--color-text-secondary);
  background: var(--color-surface-muted);
}

.blue .metric-icon,
.quick-actions .blue,
.pipeline .blue,
.briefing-list .blue {
  color: var(--color-info);
  background: var(--color-info-soft);
}

.green .metric-icon,
.quick-actions .green,
.pipeline .green,
.briefing-list .green {
  color: var(--color-success);
  background: var(--color-success-soft);
}

.orange .metric-icon,
.quick-actions .orange,
.pipeline .orange,
.briefing-list .orange {
  color: var(--color-warning);
  background: var(--color-warning-soft);
}

.purple .metric-icon,
.quick-actions .purple,
.pipeline .purple,
.briefing-list .purple {
  color: var(--color-purple);
  background: var(--color-purple-soft);
}

.red .metric-icon,
.quick-actions .red,
.pipeline .red,
.briefing-list .red {
  color: var(--color-danger);
  background: var(--color-danger-soft);
}

.cyan .metric-icon,
.quick-actions .cyan,
.pipeline .cyan,
.briefing-list .cyan {
  color: var(--linsy-immersive);
  background: var(--linsy-immersive-soft);
}

/* ── Panels Grid ── */
.primary-grid,
.secondary-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 320px), 1fr));
  gap: 16px;
  margin-bottom: 16px;
}

.bottom-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 320px), 1fr));
  gap: 16px;
}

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
  font-size: 12px;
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
  padding: 4px 8px;
  border-radius: 6px;
  color: var(--linsy-immersive);
  font-size: 12px;
  font-weight: var(--weight-medium);
  background: var(--linsy-immersive-soft);
  cursor: pointer;
}

.icon-refresh {
  width: 32px;
  height: 32px;
  display: grid;
  place-items: center;
  border: 1px solid var(--color-border);
  border-radius: 8px;
  color: var(--color-text-secondary);
  background: var(--color-surface-soft);
  cursor: pointer;
}

.icon-refresh:hover {
  border-color: var(--linsy-immersive);
  color: var(--linsy-immersive);
}

.chart-legend {
  display: flex;
  align-items: center;
  gap: 14px;
  color: var(--color-text-secondary);
  font-size: 12px;
}

.chart-legend span {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.chart-legend span::before {
  content: '';
  width: 9px;
  height: 9px;
  border-radius: 3px;
}

.series-a::before {
  background: var(--role-accent);
}

.series-b::before {
  background: #14b89f;
}

.chart-wrap {
  margin-top: 12px;
}

/* ── Attention List ── */
.count-badge {
  min-width: 30px;
  height: 30px;
  display: grid;
  place-items: center;
  border-radius: 9px;
  color: var(--role-accent);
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
  grid-template-columns: 8px minmax(0, 1fr) auto 16px;
  align-items: center;
  gap: 10px;
  padding: 11px 6px;
  border: 0;
  border-bottom: 1px solid #edf2f2;
  border-radius: 8px;
  text-align: left;
  background: transparent;
  cursor: pointer;
  transition: background-color var(--motion-fast);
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

.attention-list em {
  padding: 3px 8px;
  border-radius: 999px;
  font-size: 12px;
  font-style: normal;
  font-weight: var(--weight-medium);
  white-space: nowrap;
}

.attention-list .el-icon {
  color: var(--color-text-tertiary);
}

.danger {
  color: var(--color-danger);
  background: var(--color-danger-soft);
}

.warning {
  color: var(--color-warning);
  background: var(--color-warning-soft);
}

.info {
  color: var(--color-info);
  background: var(--color-info-soft);
}

.success {
  color: var(--color-success);
  background: var(--color-success-soft);
}

i.danger {
  background: var(--color-danger);
}

i.warning {
  background: var(--color-warning);
}

i.info {
  background: var(--color-info);
}

i.success {
  background: var(--color-success);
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
  transition: background-color var(--motion-fast), border-color var(--motion-fast);
}

.panel-link:hover {
  border-color: var(--linsy-immersive);
  background: #dfeff1;
}

/* ── Pipeline ── */
.pipeline {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-top: 18px;
}

.pipeline button {
  position: relative;
  display: grid;
  justify-items: start;
  gap: 4px;
  padding: 15px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  text-align: left;
  background: var(--color-surface-soft);
  cursor: pointer;
  transition: border-color var(--motion-fast), background-color var(--motion-fast), transform var(--motion-fast);
}

.pipeline button:hover {
  border-color: rgba(0, 88, 109, 0.24);
  background: var(--color-surface);
  transform: translateY(-1px);
}

.pipeline button > span {
  width: 34px;
  height: 34px;
  display: grid;
  place-items: center;
  border-radius: 10px;
  font-size: 16px;
}

.pipeline button > strong {
  margin-top: 4px;
  color: var(--color-text);
  font-family: var(--font-mono);
  font-size: 24px;
  font-weight: var(--weight-semibold);
}

.pipeline button > small {
  color: var(--color-text);
  font-size: 13px;
  font-weight: var(--weight-medium);
}

.pipeline button > em {
  color: var(--color-text-tertiary);
  font-size: 12px;
  font-style: normal;
}

.pipe-arrow {
  position: absolute;
  top: 32px;
  right: -13px;
  width: 14px;
  height: 1px;
  background: var(--color-border-strong);
}

/* ── Workload ── */
.rate-total {
  color: var(--role-accent);
  font-family: var(--font-mono);
  font-size: 26px;
  font-weight: var(--weight-semibold);
}

.workload-list {
  display: grid;
  gap: 14px;
  margin-top: 18px;
}

.workload-list button {
  display: grid;
  grid-template-columns: minmax(110px, 1fr) 1.35fr 46px;
  align-items: center;
  gap: 12px;
  padding: 4px 2px;
  border: 0;
  text-align: left;
  background: transparent;
  cursor: pointer;
}

.workload-list span b,
.workload-list span em {
  display: block;
}

.workload-list b {
  color: var(--color-text);
  font-size: 13px;
  font-weight: var(--weight-medium);
}

.workload-list em {
  margin-top: 2px;
  color: var(--color-text-tertiary);
  font-size: 12px;
  font-style: normal;
}

.bar-track {
  height: 8px;
  overflow: hidden;
  border-radius: 999px;
  background: var(--color-surface-muted);
}

.bar-track u {
  display: block;
  height: 100%;
  border-radius: inherit;
  text-decoration: none;
  background: linear-gradient(90deg, var(--role-accent), #14b89f);
}

.workload-list > button > strong {
  color: var(--color-text);
  font-family: var(--font-mono);
  font-size: 13px;
  font-weight: var(--weight-semibold);
  text-align: right;
}

/* ── Quick Actions & Briefings ── */
.quick-actions {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  margin-top: 14px;
}

.quick-actions button {
  position: relative;
  min-width: 0;
  display: grid;
  grid-template-columns: 40px minmax(0, 1fr);
  gap: 2px 10px;
  padding: 14px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  text-align: left;
  background: var(--color-surface-soft);
  cursor: pointer;
  transition: border-color var(--motion-fast), background-color var(--motion-fast), transform var(--motion-fast);
}

.quick-actions button:hover {
  border-color: rgba(0, 88, 109, 0.24);
  background: var(--color-surface);
  transform: translateY(-1px);
}

.quick-actions button > span {
  grid-row: 1 / 3;
  width: 40px;
  height: 40px;
  display: grid;
  place-items: center;
  border-radius: 11px;
  font-size: 18px;
}

.quick-actions strong,
.quick-actions small {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.quick-actions strong {
  color: var(--color-text);
  font-size: 13px;
  font-weight: var(--weight-semibold);
}

.quick-actions small {
  color: var(--color-text-tertiary);
  font-size: 12px;
}

.quick-actions .arrow {
  position: absolute;
  top: 10px;
  right: 10px;
  color: var(--color-text-tertiary);
  font-size: 12px;
}

.briefing-list {
  display: grid;
  margin-top: 10px;
}

.briefing-list button {
  display: grid;
  grid-template-columns: 34px minmax(0, 1fr) auto;
  align-items: center;
  gap: 10px;
  padding: 10px 6px;
  border: 0;
  border-bottom: 1px solid #edf2f2;
  border-radius: 8px;
  text-align: left;
  background: transparent;
  cursor: pointer;
}

.briefing-list button:hover {
  background: var(--color-surface-soft);
}

.briefing-list button > span {
  width: 34px;
  height: 34px;
  display: grid;
  place-items: center;
  border-radius: 10px;
  font-size: 16px;
}

.briefing-list p {
  min-width: 0;
  margin: 0;
}

.briefing-list strong,
.briefing-list small {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.briefing-list strong {
  color: var(--color-text);
  font-size: 13px;
  font-weight: var(--weight-medium);
}

.briefing-list small {
  margin-top: 2px;
  color: var(--color-text-tertiary);
  font-size: 12px;
}

.briefing-list time {
  color: var(--color-text-tertiary);
  font-size: 12px;
  white-space: nowrap;
}

@media (max-width: 1180px) {
  .identity-strip {
    grid-template-columns: auto 1fr;
  }

  .data-state {
    display: none;
  }
}

@media (max-width: 860px) {
  .dashboard-head {
    flex-direction: column;
    align-items: flex-start;
  }

  .primary-grid,
  .secondary-grid,
  .bottom-grid {
    grid-template-columns: 1fr;
  }

  .identity-strip {
    grid-template-columns: 1fr;
  }

  .role-switch {
    text-align: left;
  }

  .role-pills {
    justify-content: flex-start;
  }

  .pipeline {
    grid-template-columns: repeat(2, 1fr);
  }

  .pipe-arrow {
    display: none;
  }
}

@media (max-width: 640px) {
  .dashboard-page {
    padding: 18px 16px 36px;
  }

  .head-actions {
    width: 100%;
    flex-direction: column;
    align-items: stretch;
  }

  .metric-grid,
  .pipeline,
  .quick-actions {
    grid-template-columns: 1fr;
  }
}
</style>
