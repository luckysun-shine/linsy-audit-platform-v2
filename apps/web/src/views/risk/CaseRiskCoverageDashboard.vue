<template>
  <div class="coverage-page">
    <header class="page-hero">
      <div>
        <p class="eyebrow">CASE LIBRARY RISK COVERAGE</p>
        <h1>案例风险覆盖看板</h1>
        <span>基于审计项目、监察案件与内控项目案例，分析风险发现、部门覆盖和整改闭环情况。</span>
      </div>
      <div class="hero-actions">
        <button class="btn-secondary" type="button" @click="createCoverageSnapshot">
          <el-icon><DataAnalysis /></el-icon>
          <span>生成口径快照</span>
        </button>
        <button class="btn-secondary" type="button" @click="exportData">
          <el-icon><Download /></el-icon>
          <span>导出分析</span>
        </button>
        <button class="btn-primary" type="button" @click="jumpToIssues">
          <el-icon><List /></el-icon>
          <span>查看案例明细</span>
        </button>
      </div>
    </header>

    <section class="filter-panel">
      <div class="filter-item">
        <span class="filter-label">风险来源组别</span>
        <el-select
          v-model="filters.source"
          filterable
          clearable
          placeholder="全部风险来源"
          style="width: 176px"
        >
          <el-option label="审计项目" value="审计项目" />
          <el-option label="监察案件" value="监察案件" />
          <el-option label="内控项目" value="内控项目" />
        </el-select>
      </div>

      <div class="filter-item">
        <span class="filter-label">开始月份</span>
        <el-date-picker
          v-model="filters.startMonth"
          type="month"
          value-format="YYYY-MM"
          placeholder="选择开始月份"
          style="width: 150px"
        />
      </div>

      <span class="range-sep">至</span>

      <div class="filter-item">
        <span class="filter-label">结束月份</span>
        <el-date-picker
          v-model="filters.endMonth"
          type="month"
          value-format="YYYY-MM"
          placeholder="选择结束月份"
          style="width: 150px"
        />
      </div>

      <button class="btn-primary" type="button" @click="applyFilters">
        <el-icon><Search /></el-icon>
        <span>查询</span>
      </button>
      <button class="btn-secondary" type="button" @click="resetFilters">
        <el-icon><Refresh /></el-icon>
        <span>重置</span>
      </button>

      <div class="snapshot-meta">
        <span>{{ apiCoverage ? `口径 ${apiCoverage.snapshot.formulaVersion}` : '案例库数据更新时间' }}</span>
        <strong class="tabular-nums">{{ apiCoverage?.snapshot.asOf || '今天 09:30' }}</strong>
        <small v-if="apiCoverage?.snapshot.lastSavedAt">最近快照 {{ apiCoverage.snapshot.lastSavedAt }} · {{ apiCoverage.snapshot.lastSavedBy || '系统' }}</small>
      </div>
    </section>

    <section class="kpi-grid" aria-label="案例库风险指标">
      <article
        v-for="(item, index) in kpis"
        :key="item.label"
        :class="item.tone"
        @click="handleKpi(item.key)"
      >
        <div>
          <span>{{ item.label }}</span>
          <strong class="tabular-nums">{{ item.value }}<small v-if="item.unit">{{ item.unit }}</small></strong>
          <em>{{ item.note }}</em>
        </div>
        <i><el-icon><component :is="kpiIcons[index]" /></el-icon></i>
      </article>
    </section>

    <section class="insight-strip">
      <div class="insight-copy">
        <el-icon><DataAnalysis /></el-icon>
        <span>
          <strong>{{ periodLabel }}</strong>共发现 <b>{{ filteredIssues.length }}</b> 起风险事项，形成
          <b>{{ filteredRectifications.length }}</b> 项整改任务；风险主要集中在<strong>{{ topRiskNames }}</strong>，问题发生较多的部门为<strong>{{ topDepartmentNames }}</strong>。
        </span>
      </div>
      <button class="copy-btn" type="button" @click="copyInsightSummary">复制摘要</button>
    </section>

    <section class="chart-grid">
      <article class="panel department-chart">
        <header class="panel-head">
          <div>
            <h2>风险部门分布</h2>
            <p>一级部门汇总，点击条形可下钻</p>
          </div>
          <div class="legend">
            <span><i class="audit"></i>审计项目</span>
            <span><i class="control"></i>内控项目</span>
            <span><i class="supervision"></i>监察案件</span>
          </div>
        </header>
        <div v-if="departmentDistribution.length" class="chart-wrap">
          <AppEChart
            :option="deptChartOption"
            :height="deptChartHeight"
            role="img"
            aria-label="一级部门风险发现横向堆叠条形图"
            @chart-click="handleDeptChartClick"
          />
        </div>
        <div v-else class="chart-empty">
          <strong>暂无部门分布数据</strong>
          <span>调整来源或月份后重新查询。</span>
        </div>
      </article>

      <article class="panel distribution-card">
        <header class="panel-head">
          <div>
            <h2>风险类型分布</h2>
            <p>一级风险占比，点击扇区可下钻</p>
          </div>
          <button class="head-link" type="button" @click="activeTab = 'department-issue'">查看明细</button>
        </header>
        <div v-if="riskDistribution.length" class="distribution-body">
          <AppEChart
            :option="riskChartOption"
              :height="328"
              role="img"
              aria-label="一级风险类型环图"
            @chart-click="handleRiskChartClick"
          />
        </div>
        <div v-else class="chart-empty">
          <strong>暂无风险类型数据</strong>
          <span>当前筛选条件下没有可统计的风险事项。</span>
        </div>
      </article>

      <article class="panel distribution-card">
        <header class="panel-head">
          <div>
            <h2>整改类型分布</h2>
            <p>整改任务占比，点击扇区可下钻</p>
          </div>
          <button class="head-link" type="button" @click="activeTab = 'department-rectification'">查看明细</button>
        </header>
        <div v-if="rectificationDistribution.length" class="distribution-body">
          <AppEChart
            :option="rectificationChartOption"
            :height="328"
            role="img"
            aria-label="整改类型环图"
            @chart-click="handleRectChartClick"
          />
        </div>
        <div v-else class="chart-empty">
          <strong>暂无整改类型数据</strong>
          <span>当前筛选条件下没有可统计的整改任务。</span>
        </div>
      </article>
    </section>

    <section ref="detailSectionRef" class="detail-panel">
      <header class="detail-head">
        <div>
          <h2>案例库明细分析</h2>
          <p>从汇总指标下钻至风险与整改记录，支持按分类、来源和部门多维筛选。</p>
        </div>
        <button class="btn-secondary" type="button" @click="exportData">
          <el-icon><Download /></el-icon>
          <span>导出当前明细</span>
        </button>
      </header>

      <nav class="detail-tabs" role="tablist" aria-label="案例库明细视图">
        <button
          v-for="tab in tabs"
          :key="tab.value"
          type="button"
          :class="{ active: activeTab === tab.value }"
          @click="activeTab = tab.value"
        >
          <el-icon><component :is="tab.icon" /></el-icon>
          <span>{{ tab.label }}</span>
          <b class="tabular-nums">{{ tabCount(tab.value) }}</b>
        </button>
      </nav>

      <div class="detail-toolbar">
        <el-input
          v-model="detailKeyword"
          class="detail-search"
          :prefix-icon="Search"
          :placeholder="detailPlaceholder"
          clearable
        />
        <el-select
          v-model="detailRisk"
          filterable
          clearable
          placeholder="全部一级风险"
          style="width: 176px"
        >
          <el-option v-for="item in riskNames" :key="item" :label="item" :value="item" />
        </el-select>
        <el-select
          v-model="detailDepartment"
          filterable
          clearable
          placeholder="全部一级部门"
          style="width: 196px"
        >
          <el-option v-for="item in departmentNames" :key="item" :label="item" :value="item" />
        </el-select>
        <button class="btn-secondary" type="button" @click="clearDetailFilters">
          <el-icon><Refresh /></el-icon>
          <span>清除筛选</span>
        </button>
      </div>

      <div class="detail-table">
        <table v-if="activeTab === 'department-issue'">
          <thead>
            <tr>
              <th>一级风险类型</th>
              <th>二级风险类型</th>
              <th>三级风险类型</th>
              <th class="num-col">内控项目</th>
              <th class="num-col">审计项目</th>
              <th class="num-col">监察案件</th>
              <th class="num-col">风险总数</th>
              <th class="num-col">覆盖部门</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in issueAggregation" :key="row.level3" class="is-clickable" tabindex="0" @click="drillRisk(row.level1)" @keydown.enter.prevent="drillRisk(row.level1)" @keydown.space.prevent="drillRisk(row.level1)">
              <td><span class="risk-name">{{ row.level1 }}</span></td>
              <td>{{ row.level2 }}</td>
              <td><strong>{{ row.level3 }}</strong></td>
              <td class="num-col tabular-nums">{{ row.control }}</td>
              <td class="num-col tabular-nums">{{ row.audit }}</td>
              <td class="num-col tabular-nums">{{ row.supervision }}</td>
              <td class="num-col"><b class="number tabular-nums">{{ row.total }}</b></td>
              <td class="num-col tabular-nums">{{ row.departments }} 个</td>
            </tr>
          </tbody>
        </table>

        <table v-else-if="activeTab === 'department-rectification'">
          <thead>
            <tr>
              <th>整改分类</th>
              <th class="num-col">内控项目</th>
              <th class="num-col">审计项目</th>
              <th class="num-col">监察案件</th>
              <th class="num-col">跟进中</th>
              <th class="num-col">已关闭</th>
              <th class="num-col">不纳入统计</th>
              <th class="num-col">整改总数</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in rectificationAggregation" :key="row.category">
              <td><strong>{{ row.category }}</strong></td>
              <td class="num-col tabular-nums">{{ row.control }}</td>
              <td class="num-col tabular-nums">{{ row.audit }}</td>
              <td class="num-col tabular-nums">{{ row.supervision }}</td>
              <td class="num-col"><span class="status running tabular-nums">{{ row.running }}</span></td>
              <td class="num-col"><span class="status closed tabular-nums">{{ row.closed }}</span></td>
              <td class="num-col tabular-nums">{{ row.excluded }}</td>
              <td class="num-col"><b class="number tabular-nums">{{ row.total }}</b></td>
            </tr>
          </tbody>
        </table>

        <table v-else-if="activeTab === 'issue-detail'">
          <thead>
            <tr>
              <th>风险描述</th>
              <th>发生日期</th>
              <th>风险来源</th>
              <th>一级风险</th>
              <th>二级风险</th>
              <th>三级风险</th>
              <th>涉及一级部门</th>
              <th>状态</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in visibleIssues" :key="row.id" class="is-clickable" tabindex="0" @click="openIssue(row)" @keydown.enter.prevent="openIssue(row)" @keydown.space.prevent="openIssue(row)">
              <td><strong>{{ row.description }}</strong></td>
              <td class="mono-text">{{ row.date }}</td>
              <td><span class="source" :class="sourceClass(row.source)">{{ row.source }}</span></td>
              <td>{{ row.level1 }}</td>
              <td>{{ row.level2 }}</td>
              <td>{{ row.level3 }}</td>
              <td>{{ row.department }}</td>
              <td><span class="status" :class="row.status === '已关闭' ? 'closed' : 'running'">{{ row.status }}</span></td>
            </tr>
          </tbody>
        </table>

        <table v-else>
          <thead>
            <tr>
              <th>整改建议</th>
              <th>报告日期</th>
              <th>风险来源</th>
              <th>整改分类</th>
              <th>责任部门</th>
              <th>计划完成日期</th>
              <th>处理状态</th>
              <th>负责人</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in visibleRectifications" :key="row.id">
              <td><strong>{{ row.suggestion }}</strong></td>
              <td class="mono-text">{{ row.reportDate }}</td>
              <td><span class="source" :class="sourceClass(row.source)">{{ row.source }}</span></td>
              <td>{{ row.category }}</td>
              <td>{{ row.department }}</td>
              <td class="mono-text">{{ row.dueDate }}</td>
              <td><span class="status" :class="row.status === '已关闭' ? 'closed' : 'running'">{{ row.status }}</span></td>
              <td>{{ row.owner }}</td>
            </tr>
          </tbody>
        </table>

        <div v-if="currentTableEmpty" class="empty">
          <el-icon :size="28"><DocumentDelete /></el-icon>
          <strong>没有匹配的案例记录</strong>
          <span>请调整筛选条件后重试。</span>
        </div>
      </div>

      <footer class="detail-footer">
        <span class="tabular-nums">当前显示 <strong>{{ currentVisibleCount }}</strong> 条记录 · 数据来源：案例库</span>
      </footer>
    </section>

    <el-dialog v-model="issueVisible" title="风险案例详情" width="720px">
      <div v-if="selectedIssue" class="issue-detail">
        <header>
          <span class="source" :class="sourceClass(selectedIssue.source)">{{ selectedIssue.source }}</span>
          <span class="status" :class="selectedIssue.status === '已关闭' ? 'closed' : 'running'">{{ selectedIssue.status }}</span>
        </header>
        <h2>{{ selectedIssue.description }}</h2>
        <dl>
          <div><dt>发生日期</dt><dd class="mono-text">{{ selectedIssue.date }}</dd></div>
          <div><dt>涉及部门</dt><dd>{{ selectedIssue.department }}</dd></div>
          <div><dt>一级风险</dt><dd>{{ selectedIssue.level1 }}</dd></div>
          <div><dt>风险路径</dt><dd>{{ selectedIssue.level2 }} / {{ selectedIssue.level3 }}</dd></div>
        </dl>
        <section>
          <span>风险事实与影响</span>
          <p>{{ selectedIssue.detail }}</p>
        </section>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, shallowRef } from 'vue'
import type { ECElementEvent, EChartsCoreOption } from 'echarts/core'
import {
  CircleCheck,
  DataAnalysis,
  DocumentDelete,
  Download,
  Files,
  Grid,
  List,
  OfficeBuilding,
  PieChart,
  Refresh,
  Search,
  Timer,
  TrendCharts,
  Warning,
} from '@element-plus/icons-vue'
import AppEChart from '@/components/charts/AppEChart.vue'
import { riskGovernanceRepository, type CoverageWorkspace } from '@/api/riskGovernance'
import { notifyError, notifyInfo, notifySuccess, notifyWarning } from '@/utils/feedback'

type DetailTab = 'department-issue' | 'department-rectification' | 'issue-detail' | 'rectification-detail'
interface IssueRecord {
  id: number
  description: string
  date: string
  source: string
  level1: string
  level2: string
  level3: string
  department: string
  status: string
  detail: string
}
interface RectificationRecord {
  id: number
  suggestion: string
  reportDate: string
  source: string
  category: string
  department: string
  dueDate: string
  status: string
  owner: string
}

const sampleIssues: IssueRecord[] = [
  { id: 1, description: '经销商业绩跨区域转移，影响区域经营数据真实性', date: '2026-10-18', source: '监察案件', level1: '经营管理风险', level2: '渠道管理', level3: '业绩归属不真实', department: '大家居新零售事业部', status: '跟进中', detail: '通过调整客户和订单归属实现跨区域业绩转移，影响区域经营考核及补贴计算。' },
  { id: 2, description: '采购项目询比价资料不完整，供应商选择依据不足', date: '2026-10-12', source: '审计项目', level1: '经营管理风险', level2: '采购管理', level3: '询比价过程不充分', department: '产品中心', status: '已关闭', detail: '抽查项目缺少有效比价记录，定标依据未形成完整审批链路。' },
  { id: 3, description: '员工使用个人网盘传输敏感经营报表', date: '2026-09-28', source: '监察案件', level1: '信息安全风险', level2: '数据安全', level3: '敏感数据违规外传', department: '数字化中心', status: '已关闭', detail: '敏感经营数据经个人网盘对外传输，未履行数据审批和脱敏流程。' },
  { id: 4, description: '差旅报销行程与考勤记录不一致', date: '2026-09-21', source: '内控项目', level1: '财务合规风险', level2: '费用真实性', level3: '虚假费用报销', department: '供应链中心', status: '跟进中', detail: '报销附件、出行轨迹及考勤记录存在明显冲突，需要进一步核实业务真实性。' },
  { id: 5, description: '合作商准入环节未完整披露员工关联关系', date: '2026-08-16', source: '审计项目', level1: '廉洁风险', level2: '利益冲突', level3: '关联关系未申报', department: '供应链中心', status: '已关闭', detail: '合作商实际控制人与业务员工存在亲属关系，准入阶段未完成关联关系申报。' },
  { id: 6, description: '经销商补贴计算口径与制度规定不一致', date: '2026-10-25', source: '审计项目', level1: '财务合规风险', level2: '资金安全', level3: '补贴结算口径异常', department: '财经中心', status: '跟进中', detail: '部分补贴项目未按最新制度口径计算，存在多结算风险。' },
  { id: 7, description: '离职人员系统权限未在规定时限内回收', date: '2026-10-30', source: '内控项目', level1: '信息安全风险', level2: '账号权限', level3: '离职权限回收不及时', department: '人力行政中心', status: '跟进中', detail: '离职人员仍可访问部分内部系统，权限回收流程缺少自动校验。' },
  { id: 8, description: '供应商通过礼品卡影响业务人员采购决策', date: '2026-07-14', source: '监察案件', level1: '廉洁风险', level2: '商业贿赂', level3: '收受不当利益', department: '产品中心', status: '已关闭', detail: '供应商向相关业务人员提供购物卡，影响采购决策独立性。' },
  { id: 9, description: '门店安装服务未实际履约仍予结算', date: '2026-10-05', source: '监察案件', level1: '经营管理风险', level2: '服务商管理', level3: '服务履约验收失真', department: '用户服务中心', status: '跟进中', detail: '安装服务缺少有效履约证明，但相关费用已进入结算流程。' },
  { id: 10, description: '备用金长期挂账且缺少业务凭证', date: '2026-06-22', source: '内控项目', level1: '财务合规风险', level2: '资金安全', level3: '备用金管理异常', department: '财经中心', status: '已关闭', detail: '备用金超过规定期限未核销，部分业务凭证缺失。' },
  { id: 11, description: '促销活动审批完成前已对外发布', date: '2026-09-11', source: '审计项目', level1: '经营管理风险', level2: '营销管理', level3: '活动审批流程倒置', department: '品牌市场中心', status: '跟进中', detail: '营销活动在审批完成前已对外发布，存在价格与宣传合规风险。' },
  { id: 12, description: '员工隐瞒与经销商的投资关系', date: '2026-08-08', source: '监察案件', level1: '廉洁风险', level2: '利益冲突', level3: '对外投资未申报', department: '大家居新零售事业部', status: '已关闭', detail: '员工持有合作经销商权益，未按照制度履行申报与回避程序。' },
]

const sampleRectifications: RectificationRecord[] = [
  { id: 1, suggestion: '完善订单业绩归属校验规则', reportDate: '2026-10-20', source: '监察案件', category: '流程优化', department: '大家居新零售事业部', dueDate: '2026-11-30', status: '跟进中', owner: '林智远' },
  { id: 2, suggestion: '补齐采购询比价与定标审批资料', reportDate: '2026-10-15', source: '审计项目', category: '制度完善', department: '产品中心', dueDate: '2026-10-31', status: '已关闭', owner: '何静' },
  { id: 3, suggestion: '上线敏感数据外发审批与水印策略', reportDate: '2026-10-01', source: '监察案件', category: '系统控制', department: '数字化中心', dueDate: '2026-10-30', status: '已关闭', owner: '阿元' },
  { id: 4, suggestion: '建立差旅、考勤与报销数据交叉校验', reportDate: '2026-09-25', source: '内控项目', category: '模型监测', department: '财经中心', dueDate: '2026-12-15', status: '跟进中', owner: '陈凯' },
  { id: 5, suggestion: '修订合作商关联关系申报机制', reportDate: '2026-08-20', source: '审计项目', category: '制度完善', department: '供应链中心', dueDate: '2026-09-30', status: '已关闭', owner: '何静' },
  { id: 6, suggestion: '统一经销商补贴计算口径并追溯差异', reportDate: '2026-10-28', source: '审计项目', category: '流程优化', department: '财经中心', dueDate: '2026-11-25', status: '跟进中', owner: '陈凯' },
  { id: 7, suggestion: '离职流程自动触发系统权限回收', reportDate: '2026-11-01', source: '内控项目', category: '系统控制', department: '人力行政中心', dueDate: '2026-11-20', status: '跟进中', owner: '阿元' },
  { id: 8, suggestion: '完善服务商履约影像与验收机制', reportDate: '2026-10-08', source: '监察案件', category: '流程优化', department: '用户服务中心', dueDate: '2026-12-01', status: '跟进中', owner: '林智远' },
  { id: 9, suggestion: '对营销活动建立发布前置校验', reportDate: '2026-09-14', source: '审计项目', category: '系统控制', department: '品牌市场中心', dueDate: '2026-11-30', status: '不纳入闭环统计', owner: '何静' },
]

const issues = ref<IssueRecord[]>(sampleIssues)
const rectifications = ref<RectificationRecord[]>(sampleRectifications)

const detailSectionRef = ref<HTMLElement | null>(null)
const filters = reactive({ source: '', startMonth: '2026-06', endMonth: '2026-11' })
const applied = reactive({ ...filters })
const activeTab = ref<DetailTab>('department-issue')
const detailKeyword = ref('')
const detailRisk = ref('')
const detailDepartment = ref('')
const issueVisible = ref(false)
const selectedIssue = ref<IssueRecord | null>(null)
const apiCoverage = ref<CoverageWorkspace | null>(null)

const chartColors = ['#00586D', '#14B89F', '#3A7CA5', '#D9822B', '#6F5CC3', '#D44953']
const sourceColors = { audit: '#3A7CA5', control: '#D9822B', supervision: '#14B89F' }
const chartTooltip = {
  backgroundColor: '#0F262E',
  borderColor: 'rgba(58, 239, 208, 0.2)',
  borderWidth: 1,
  padding: [10, 12] as [number, number],
  textStyle: { color: '#FFFFFF', fontSize: 12 },
}

function primaryDepartment(name: string) {
  const text = String(name || '').trim()
  if (!text) return '未归口部门'
  const head = text.split(/[、,，;；|/]/)[0]?.trim() || text
  return head.split('-')[0]?.trim() || '未归口部门'
}

function departmentMatches(itemDepartment: string, selected: string) {
  if (!selected) return true
  return itemDepartment === selected || primaryDepartment(itemDepartment) === selected
}

const tabs = shallowRef([
  { label: '部门问题发现详情', value: 'department-issue' as DetailTab, icon: Grid },
  { label: '部门整改详情', value: 'department-rectification' as DetailTab, icon: Files },
  { label: '问题发生明细', value: 'issue-detail' as DetailTab, icon: Warning },
  { label: '整改发生明细', value: 'rectification-detail' as DetailTab, icon: CircleCheck },
])
const kpiIcons = shallowRef([Warning, List, Timer, CircleCheck, TrendCharts, PieChart, OfficeBuilding, DataAnalysis])

const inPeriod = (date: string) =>
  (!applied.startMonth || date.slice(0, 7) >= applied.startMonth) &&
  (!applied.endMonth || date.slice(0, 7) <= applied.endMonth)

const filteredIssues = computed(() =>
  issues.value.filter(item => (!applied.source || item.source === applied.source) && inPeriod(item.date)),
)
const filteredRectifications = computed(() =>
  rectifications.value.filter(item => (!applied.source || item.source === applied.source) && inPeriod(item.reportDate)),
)
const riskNames = computed(() => [...new Set(filteredIssues.value.map(item => item.level1))])
const departmentNames = computed(() => [...new Set(filteredIssues.value.map(item => primaryDepartment(item.department)))])
const riskTotal = computed(() => Number(apiCoverage.value?.summary?.riskTotal || 4))
const departmentBase = computed(() => Number(apiCoverage.value?.summary?.departmentBase || 10))

const coverageRate = computed(() => Math.round((riskNames.value.length / Math.max(riskTotal.value, 1)) * 100))
const departmentCoverage = computed(() => Math.round((departmentNames.value.length / Math.max(departmentBase.value, 1)) * 100))
const closedCount = computed(() => filteredRectifications.value.filter(item => item.status === '已关闭').length)
const dueCount = computed(
  () => filteredRectifications.value.filter(item => item.dueDate <= '2026-11-03' && item.status !== '不纳入闭环统计').length,
)
const monthlyClosure = computed(() => {
  const denom = filteredRectifications.value.filter(item => item.status !== '不纳入闭环统计').length
  return denom ? Math.round((closedCount.value / denom) * 100) : 0
})
const historicalClosure = computed(() =>
  Math.round((issues.value.filter(item => item.status === '已关闭').length / Math.max(issues.value.length, 1)) * 100),
)

const kpis = computed(() => [
  { key: 'issues', label: '风险发生数量', value: filteredIssues.value.length, note: apiCoverage.value?.persisted ? '台账风险事项' : '案例库风险事项', tone: 'red' },
  { key: 'rectifications', label: '整改任务数量', value: filteredRectifications.value.length, note: '已形成整改建议', tone: 'blue' },
  { key: 'due', label: '应整改任务数量', value: dueCount.value, note: '截至当前应完成', tone: 'orange' },
  { key: 'closed', label: '整改关闭任务数', value: closedCount.value, note: '已验证关闭', tone: 'green' },
  { key: 'monthly', label: '月度风险关闭率', value: monthlyClosure.value, unit: '%', note: '当前筛选期间', tone: 'cyan' },
  { key: 'riskCoverage', label: '一级风险覆盖率', value: coverageRate.value, unit: '%', note: `覆盖 ${riskNames.value.length}/${riskTotal.value} 类`, tone: 'purple' },
  { key: 'deptCoverage', label: '一级部门覆盖率', value: departmentCoverage.value, unit: '%', note: `覆盖 ${departmentNames.value.length}/${departmentBase.value} 个部门`, tone: 'yellow' },
  { key: 'history', label: '历史风险关闭率', value: historicalClosure.value, unit: '%', note: apiCoverage.value?.persisted ? '台账全量口径' : '案例库全量口径', tone: 'teal' },
])

const departmentDistribution = computed(() =>
  departmentNames.value
    .map(name => {
      const rows = filteredIssues.value.filter(item => primaryDepartment(item.department) === name)
      const audit = rows.filter(item => item.source === '审计项目').length
      const supervision = rows.filter(item => item.source === '监察案件').length
      const control = rows.filter(item => item.source === '内控项目').length
      return { name, audit, supervision, control, total: rows.length }
    })
    .sort((a, b) => b.total - a.total || a.name.localeCompare(b.name, 'zh-CN'))
    .slice(0, 8),
)

const deptChartHeight = computed(() => Math.max(248, departmentDistribution.value.length * 34 + 20))

const riskDistribution = computed(() =>
  riskNames.value
    .map(name => {
      const value = filteredIssues.value.filter(item => item.level1 === name).length
      return { name, value, percentage: Math.round((value / Math.max(1, filteredIssues.value.length)) * 100) }
    })
    .sort((a, b) => b.value - a.value),
)

const rectificationDistribution = computed(() =>
  [...new Set(filteredRectifications.value.map(item => item.category))]
    .map(name => {
      const value = filteredRectifications.value.filter(item => item.category === name).length
      return { name, value, percentage: Math.round((value / Math.max(1, filteredRectifications.value.length)) * 100) }
    })
    .sort((a, b) => b.value - a.value),
)

const deptChartOption = computed<EChartsCoreOption>(() => {
  const depts = departmentDistribution.value
  const makeStackedData = (key: 'audit' | 'control' | 'supervision') =>
    depts.map(d => {
      const value = d[key]
      const isEnd =
        key === 'supervision' ||
        (key === 'control' && d.supervision === 0) ||
        (key === 'audit' && d.control === 0 && d.supervision === 0)
      return {
        value,
        itemStyle: {
          borderRadius: isEnd ? [0, 6, 6, 0] : [0, 0, 0, 0],
        },
        label: isEnd
          ? { show: true, position: 'right', color: '#4E6870', fontSize: 11, formatter: `${d.total}` }
          : { show: false },
      }
    })

  return {
    color: [sourceColors.audit, sourceColors.control, sourceColors.supervision],
    tooltip: {
      ...chartTooltip,
      trigger: 'axis',
      axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(0, 88, 109, 0.05)' } },
      formatter: (params: any) => {
        const list = Array.isArray(params) ? params : [params]
        const title = list[0]?.axisValueLabel || list[0]?.name || ''
        const active = list.filter((p: any) => Number(p.value) > 0)
        const total = active.reduce((sum: number, p: any) => sum + Number(p.value || 0), 0)
        const rows = active
          .map(
            (p: any) =>
              `<div style="display:flex;align-items:center;justify-content:space-between;gap:14px;margin-top:4px">` +
              `<span style="display:inline-flex;align-items:center;gap:6px"><i style="display:inline-block;width:8px;height:8px;border-radius:2px;background:${p.color}"></i>${p.seriesName}</span>` +
              `<strong style="font-variant-numeric:tabular-nums">${p.value} 项</strong></div>`,
          )
          .join('')
        return `<div style="font-weight:600;margin-bottom:4px">${title} <span style="color:#3AEFD0;margin-left:6px">共 ${total} 项</span></div>${rows}`
      },
    },
    grid: { top: 8, right: 36, bottom: 8, left: 8, containLabel: true },
    xAxis: {
      type: 'value',
      minInterval: 1,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: '#83989E', fontSize: 11 },
      splitLine: { lineStyle: { color: '#EDF2F2', type: 'dashed' } },
    },
    yAxis: {
      type: 'category',
      inverse: true,
      data: depts.map(d => d.name),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: {
        color: '#4E6870',
        fontSize: 12,
        width: 118,
        overflow: 'truncate',
      },
    },
    series: [
      { name: '审计项目', type: 'bar', stack: 'total', barMaxWidth: 18, emphasis: { focus: 'series' }, data: makeStackedData('audit') },
      { name: '内控项目', type: 'bar', stack: 'total', barMaxWidth: 18, emphasis: { focus: 'series' }, data: makeStackedData('control') },
      { name: '监察案件', type: 'bar', stack: 'total', barMaxWidth: 18, emphasis: { focus: 'series' }, data: makeStackedData('supervision') },
    ],
  }
})

function buildDonutOption(data: { name: string; value: number }[], total: number, subtitle: string): EChartsCoreOption {
  const slices = data
  const hasData = slices.length > 0 && slices.some(d => d.value > 0)
  return {
    color: chartColors,
    tooltip: {
      ...chartTooltip,
      trigger: 'item',
      formatter: (p: any) =>
        p.name === '暂无数据'
          ? '暂无数据'
          : `<div style="display:flex;align-items:center;gap:7px"><i style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${p.color}"></i><strong>${p.name}</strong></div>` +
            `<div style="margin-top:4px;color:rgba(255,255,255,0.85);font-variant-numeric:tabular-nums">数量：<b>${p.value} 项</b> &nbsp;·&nbsp; 占比：<b style="color:#3AEFD0">${p.percent}%</b></div>`,
    },
    graphic: [
      {
        type: 'text',
        left: 'center',
        top: '42%',
        style: {
          text: String(total),
          fill: '#102A30',
          fontSize: 26,
          fontWeight: 600,
          fontFamily: 'DIN Alternate, SFMono-Regular, ui-monospace, Menlo, monospace',
          align: 'center',
        },
      },
      {
        type: 'text',
        left: 'center',
        top: '58%',
        style: {
          text: subtitle,
          fill: '#758E95',
          fontSize: 12,
          align: 'center',
        },
      },
    ],
    series: [
      {
        type: 'pie',
        radius: ['40%', '60%'],
        center: ['50%', '52%'],
        padAngle: hasData && slices.length > 1 ? 2 : 0,
        minShowLabelAngle: 0,
        avoidLabelOverlap: true,
        percentPrecision: 0,
        itemStyle: { borderRadius: 6, borderColor: '#FFFFFF', borderWidth: 2 },
        label: {
          show: hasData,
          alignTo: 'edge',
          edgeDistance: 10,
          bleedMargin: 4,
          formatter: (p: { name: string; percent: number }) => `${p.name}: ${Math.round(p.percent)}%`,
          color: '#4E6870',
          fontSize: 11,
          lineHeight: 16,
        },
        labelLine: {
          show: hasData,
          length: 14,
          length2: 8,
          smooth: false,
          lineStyle: { color: '#C5D4D2', width: 1 },
        },
        labelLayout: {
          moveOverlap: 'shiftY',
          hideOverlap: false,
        },
        emphasis: {
          scale: true,
          scaleSize: 5,
          itemStyle: {
            shadowBlur: 12,
            shadowColor: 'rgba(0, 88, 109, 0.16)',
          },
        },
        data: hasData
          ? slices.map((item, index) => ({
              ...item,
              itemStyle: { color: item.name === '其他' ? '#8AA0A6' : chartColors[index % chartColors.length] },
            }))
          : [{ name: '暂无数据', value: 1, itemStyle: { color: '#E8EFEF' } }],
      },
    ],
  }
}

const riskChartOption = computed(() => buildDonutOption(riskDistribution.value, filteredIssues.value.length, '风险事项'))
const rectificationChartOption = computed(() =>
  buildDonutOption(rectificationDistribution.value, filteredRectifications.value.length, '整改任务'),
)

const topRiskNames = computed(() => riskDistribution.value.slice(0, 2).map(item => item.name).join('、') || '暂无数据')
const topDepartmentNames = computed(
  () => departmentDistribution.value.slice(0, 2).map(item => item.name).join('、') || '暂无数据',
)
const periodLabel = computed(
  () => `${(applied.startMonth || '2026-01').replace('-', '年')}月至${(applied.endMonth || '2026-12').replace('-', '年')}月期间`,
)
const detailPlaceholder = computed(() =>
  activeTab.value.includes('rectification') ? '搜索整改建议、分类或负责人' : '搜索风险描述或三级风险类型',
)

const detailIssues = computed(() =>
  filteredIssues.value.filter(
    item =>
      (!detailRisk.value || item.level1 === detailRisk.value) &&
      departmentMatches(item.department, detailDepartment.value) &&
      (!detailKeyword.value ||
        [item.description, item.level1, item.level2, item.level3, item.department].some(value =>
          value.includes(detailKeyword.value),
        )),
  ),
)
const visibleIssues = computed(() => detailIssues.value)
const visibleRectifications = computed(() =>
  filteredRectifications.value.filter(
    item =>
      departmentMatches(item.department, detailDepartment.value) &&
      (!detailKeyword.value ||
        [item.suggestion, item.category, item.department, item.owner].some(value =>
          value.includes(detailKeyword.value),
        )),
  ),
)

const issueAggregation = computed(() => {
  const map = new Map<string, any>()
  detailIssues.value.forEach(item => {
    const key = `${item.level1}/${item.level2}/${item.level3}`
    const row = map.get(key) || { level1: item.level1, level2: item.level2, level3: item.level3, audit: 0, supervision: 0, control: 0, total: 0, depts: new Set<string>() }
    if (item.source === '审计项目') row.audit++
    if (item.source === '监察案件') row.supervision++
    if (item.source === '内控项目') row.control++
    row.total++
    row.depts.add(item.department)
    map.set(key, row)
  })
  return [...map.values()].map(row => ({ ...row, departments: row.depts.size }))
})

const rectificationAggregation = computed(() => {
  const map = new Map<string, any>()
  visibleRectifications.value.forEach(item => {
    const row = map.get(item.category) || { category: item.category, audit: 0, supervision: 0, control: 0, running: 0, closed: 0, excluded: 0, total: 0 }
    if (item.source === '审计项目') row.audit++
    if (item.source === '监察案件') row.supervision++
    if (item.source === '内控项目') row.control++
    if (item.status === '已关闭') row.closed++
    else if (item.status === '不纳入闭环统计') row.excluded++
    else row.running++
    row.total++
    map.set(item.category, row)
  })
  return [...map.values()]
})

const currentVisibleCount = computed(() =>
  activeTab.value === 'department-issue'
    ? issueAggregation.value.length
    : activeTab.value === 'department-rectification'
      ? rectificationAggregation.value.length
      : activeTab.value === 'issue-detail'
        ? visibleIssues.value.length
        : visibleRectifications.value.length,
)
const currentTableEmpty = computed(() => currentVisibleCount.value === 0)

function chartItemName(params: ECElementEvent) {
  const data = params.data as { name?: string } | string | number | undefined
  if (params.name) return String(params.name)
  if (data && typeof data === 'object' && data.name) return String(data.name)
  return ''
}

function handleDeptChartClick(params: ECElementEvent) {
  const name = chartItemName(params)
  if (name) drillDepartment(name)
}
function handleRiskChartClick(params: ECElementEvent) {
  const name = chartItemName(params)
  if (!name || name === '暂无数据') return
  if (name === '其他') {
    activeTab.value = 'department-issue'
    detailSectionRef.value?.scrollIntoView({ behavior: 'smooth' })
    notifyInfo('其余风险类型已在下方排行和明细中列出')
    return
  }
  drillRisk(name)
}
function handleRectChartClick(params: ECElementEvent) {
  const name = chartItemName(params)
  if (!name || name === '暂无数据') return
  if (name === '其他') {
    activeTab.value = 'department-rectification'
    detailSectionRef.value?.scrollIntoView({ behavior: 'smooth' })
    notifyInfo('其余整改类型已在下方排行和明细中列出')
    return
  }
  drillRectification(name)
}

function jumpToIssues() {
  activeTab.value = 'issue-detail'
  detailSectionRef.value?.scrollIntoView({ behavior: 'smooth' })
}

function applyFilters() {
  Object.assign(applied, filters)
  clearDetailFilters()
  notifySuccess('案例库看板已按筛选条件更新')
}

function resetFilters() {
  Object.assign(filters, { source: '', startMonth: '2026-06', endMonth: '2026-11' })
  applyFilters()
}

function clearDetailFilters() {
  detailKeyword.value = ''
  detailRisk.value = ''
  detailDepartment.value = ''
}

function handleKpi(key: string) {
  activeTab.value = key === 'rectifications' || key === 'due' || key === 'closed' ? 'rectification-detail' : 'issue-detail'
  detailSectionRef.value?.scrollIntoView({ behavior: 'smooth' })
}

async function drillDepartment(name: string) {
  detailDepartment.value = name
  activeTab.value = 'issue-detail'
  detailSectionRef.value?.scrollIntoView({ behavior: 'smooth' })
  const localCount = filteredIssues.value.filter(item => departmentMatches(item.department, name)).length
  try {
    await riskGovernanceRepository.drilldown('department', name)
    notifyInfo(`已按一级部门「${name}」下钻：当前 ${localCount} 条记录`)
  } catch {
    notifyInfo(`已按一级部门「${name}」筛选当前页面明细`)
  }
}

async function drillRisk(name: string) {
  detailRisk.value = name
  activeTab.value = 'issue-detail'
  detailSectionRef.value?.scrollIntoView({ behavior: 'smooth' })
  try {
    const result = await riskGovernanceRepository.drilldown('risk', name)
    notifyInfo(`已按「${name}」下钻：返回 ${result.data.count} 条记录`)
  } catch {
    notifyInfo(`已按「${name}」筛选当前页面明细`)
  }
}

function drillRectification(name: string) {
  detailKeyword.value = name
  activeTab.value = 'rectification-detail'
  detailSectionRef.value?.scrollIntoView({ behavior: 'smooth' })
}

function sourceClass(source: string) {
  return source === '审计项目' ? 'audit' : source === '监察案件' ? 'supervision' : 'control'
}

function tabCount(tab: DetailTab) {
  return tab === 'department-issue'
    ? issueAggregation.value.length
    : tab === 'department-rectification'
      ? rectificationAggregation.value.length
      : tab === 'issue-detail'
        ? visibleIssues.value.length
        : visibleRectifications.value.length
}

function openIssue(row: IssueRecord) {
  selectedIssue.value = row
  issueVisible.value = true
}

function exportData() {
  notifySuccess('当前筛选口径的案例库分析已生成导出任务')
}

async function copyInsightSummary() {
  const text = `${periodLabel.value}共发现 ${filteredIssues.value.length} 起风险事项，形成 ${filteredRectifications.value.length} 项整改任务；风险主要集中在${topRiskNames.value}，问题发生较多的部门为${topDepartmentNames.value}。`
  try {
    await navigator.clipboard.writeText(text)
    notifySuccess('分析摘要已复制到剪贴板')
  } catch {
    notifyInfo('分析摘要已准备就绪')
  }
}

async function createCoverageSnapshot() {
  try {
    const result = await riskGovernanceRepository.createSnapshot({
      period: `${filters.startMonth}~${filters.endMonth}`,
      formulaVersion: apiCoverage.value?.snapshot.formulaVersion || 'COV-2.1',
    })
    if (apiCoverage.value) {
      apiCoverage.value.snapshot = {
        ...apiCoverage.value.snapshot,
        ...result.data.snapshot,
        lastSavedCode: result.data.snapshot.code,
        lastSavedPeriod: result.data.snapshot.period,
        lastSavedFormulaVersion: result.data.snapshot.formulaVersion,
        lastSavedAt: result.data.snapshot.asOf,
        lastSavedBy: result.data.record?.createdBy || result.data.snapshot.lastSavedBy,
      }
      apiCoverage.value.latestSnapshot = result.data.record
      apiCoverage.value.snapshotPersisted = true
    }
    notifySuccess(result.data.persisted ? '覆盖率口径快照已保存' : '覆盖率口径快照已生成预览')
  } catch (error: any) {
    notifyError(error?.response?.data?.message || '快照生成失败')
  }
}

function bindCoverage(data: CoverageWorkspace) {
  apiCoverage.value = data
  const nextIssues = (data.cases || []).map((item, index) => ({
    id: Number(item.id || index + 1),
    description: String(item.description || ''),
    date: String(item.date || ''),
    source: String(item.source || ''),
    level1: String(item.level1 || ''),
    level2: String(item.level2 || ''),
    level3: String(item.level3 || ''),
    department: String(item.department || ''),
    status: String(item.status || ''),
    detail: String(item.detail || item.description || ''),
  })).filter(item => item.description)
  const nextRects = (data.rectifications || []).map((item, index) => ({
    id: Number(item.id || index + 1),
    suggestion: String(item.suggestion || ''),
    reportDate: String(item.reportDate || item.dueDate || ''),
    source: String(item.source || ''),
    category: String(item.category || '流程优化'),
    department: String(item.department || ''),
    dueDate: String(item.dueDate || ''),
    status: String(item.status || ''),
    owner: String(item.owner || ''),
  })).filter(item => item.suggestion)
  if (nextIssues.length) issues.value = nextIssues
  if (nextRects.length) rectifications.value = nextRects
}

onMounted(async () => {
  try {
    const result = await riskGovernanceRepository.coverage()
    bindCoverage(result.data)
  } catch {
    notifyWarning('覆盖率数据暂时无法加载，当前展示页面已有内容')
  }
})
</script>

<style scoped>
.coverage-page {
  max-width: 1760px;
  margin: 0 auto;
  padding: 20px 24px 40px;
  color: var(--color-text);
}

.page-hero {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 20px;
  margin-bottom: 16px;
}

.eyebrow {
  margin: 0 0 6px;
  color: var(--linsy-accent-text);
  font-size: 12px;
  font-weight: var(--weight-semibold);
  letter-spacing: 0.14em;
}

.page-hero h1 {
  margin: 0;
  color: var(--color-text);
  font-size: 26px;
  font-weight: var(--weight-semibold);
  letter-spacing: -0.02em;
}

.page-hero span {
  display: block;
  margin-top: 6px;
  color: var(--color-text-secondary);
  font-size: 13px;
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
  border: 1px solid var(--linsy-immersive);
  color: #ffffff;
  background: var(--linsy-immersive);
}

.btn-primary:hover {
  background: var(--linsy-immersive-hover);
}

/* ── Filter Panel ── */
.filter-panel {
  display: flex;
  align-items: flex-end;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 16px;
  padding: 14px 18px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  box-shadow: var(--shadow-card);
}

.filter-label {
  display: block;
  margin-bottom: 6px;
  color: var(--color-text-secondary);
  font-size: 12px;
  font-weight: var(--weight-medium);
}

.range-sep {
  padding-bottom: 8px;
  color: var(--color-text-tertiary);
  font-size: 12px;
}

.snapshot-meta {
  margin-left: auto;
  text-align: right;
}

.snapshot-meta span,
.snapshot-meta strong {
  display: block;
}

.snapshot-meta span {
  color: var(--color-text-tertiary);
  font-size: 12px;
}

.snapshot-meta strong {
  margin-top: 2px;
  color: var(--color-text);
  font-family: var(--font-mono);
  font-size: 13px;
  font-weight: var(--weight-medium);
}

/* ── KPI Grid ── */
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}

.kpi-grid article {
  position: relative;
  min-height: 96px;
  padding: 14px 16px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  box-shadow: var(--shadow-card);
  cursor: pointer;
  transition: transform var(--motion-fast), box-shadow var(--motion-fast), border-color var(--motion-fast);
}

.kpi-grid article:hover {
  transform: translateY(-2px);
  border-color: rgba(0, 88, 109, 0.2);
  box-shadow: var(--shadow-float);
}

.kpi-grid span,
.kpi-grid strong,
.kpi-grid em {
  display: block;
}

.kpi-grid span {
  color: var(--color-text-secondary);
  font-size: 13px;
}

.kpi-grid strong {
  margin: 4px 0 2px;
  color: var(--color-text);
  font-family: var(--font-mono);
  font-size: 24px;
  font-weight: var(--weight-semibold);
}

.kpi-grid strong small {
  margin-left: 2px;
  font-size: 14px;
}

.kpi-grid em {
  color: var(--color-text-tertiary);
  font-size: 12px;
  font-style: normal;
}

.kpi-grid article > i {
  position: absolute;
  top: 16px;
  right: 16px;
  width: 38px;
  height: 38px;
  display: grid;
  place-items: center;
  border-radius: 11px;
  font-size: 18px;
  font-style: normal;
}

.kpi-grid .red > i { color: var(--color-danger); background: var(--color-danger-soft); }
.kpi-grid .blue > i { color: var(--color-info); background: var(--color-info-soft); }
.kpi-grid .orange > i { color: var(--color-warning); background: var(--color-warning-soft); }
.kpi-grid .green > i { color: var(--color-success); background: var(--color-success-soft); }
.kpi-grid .cyan > i { color: var(--linsy-immersive); background: var(--linsy-immersive-soft); }
.kpi-grid .purple > i { color: var(--color-purple); background: var(--color-purple-soft); }
.kpi-grid .yellow > i { color: #ad801f; background: #fff5d5; }
.kpi-grid .teal > i { color: #087f77; background: #def5ef; }

/* ── Insight Strip ── */
.insight-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
  padding: 13px 18px;
  border: 1px solid rgba(0, 88, 109, 0.16);
  border-radius: var(--radius-md);
  background: linear-gradient(90deg, #edf8f6 0%, #f8fcfb 100%);
}

.insight-copy {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  color: var(--color-text-secondary);
  font-size: 13px;
  line-height: 1.65;
}

.insight-copy .el-icon {
  margin-top: 3px;
  color: var(--linsy-immersive);
  flex-shrink: 0;
}

.insight-copy strong,
.insight-copy b {
  color: var(--linsy-immersive);
}

.copy-btn {
  flex-shrink: 0;
  height: 30px;
  padding: 0 11px;
  border: 1px solid rgba(0, 88, 109, 0.22);
  border-radius: 7px;
  color: var(--linsy-immersive);
  font-size: 12px;
  font-weight: var(--weight-medium);
  background: #ffffff;
  cursor: pointer;
}

.copy-btn:hover {
  border-color: var(--linsy-immersive);
  background: var(--linsy-immersive-soft);
}

/* ── Charts Grid ── */
.chart-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  align-items: stretch;
  gap: 14px;
  margin-bottom: 16px;
}

.department-chart {
  grid-column: 1 / -1;
}

.panel {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 100%;
  padding: 16px 18px 14px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  background: var(--color-surface);
  box-shadow: var(--shadow-card);
}

.panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  min-height: 48px;
}

.panel-head > div:first-child {
  min-width: 0;
}

.department-chart .panel-head {
  flex-wrap: nowrap;
}

.department-chart .panel-head > div:first-child {
  flex: 1 1 auto;
  min-width: 0;
}

.department-chart .legend {
  width: auto;
  justify-content: flex-end;
  padding-top: 2px;
}

.panel-head h2 {
  margin: 0;
  color: var(--color-text);
  font-size: 16px;
  font-weight: var(--weight-semibold);
}

.panel-head p {
  margin: 4px 0 0;
  overflow: hidden;
  color: var(--color-text-tertiary);
  font-size: 12px;
  line-height: 1.4;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.head-link {
  flex-shrink: 0;
  border: 0;
  padding: 4px 9px;
  border-radius: 7px;
  color: var(--linsy-immersive);
  font-size: 12px;
  font-weight: var(--weight-medium);
  background: var(--linsy-immersive-soft);
  cursor: pointer;
}

.legend {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 8px 12px;
  flex-shrink: 0;
}

.legend span {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: var(--color-text-secondary);
  font-size: 12px;
}

.legend i {
  width: 9px;
  height: 9px;
  border-radius: 3px;
}

.audit { background: #3a7ca5; }
.control { background: #d9822b; }
.supervision { background: #14b89f; }

.chart-wrap {
  margin-top: 8px;
}

.distribution-body {
  display: flex;
  flex: 1;
  align-items: center;
  justify-content: center;
  margin-top: 4px;
}

.chart-empty {
  display: grid;
  flex: 1;
  place-content: center;
  min-height: 220px;
  margin-top: 12px;
  padding: 24px 12px;
  text-align: center;
}

.chart-empty strong {
  color: var(--color-text);
  font-size: 14px;
}

.chart-empty span {
  margin-top: 6px;
  color: var(--color-text-tertiary);
  font-size: 12px;
}

/* ── Detail Panel ── */
.detail-panel {
  overflow: hidden;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  background: var(--color-surface);
  box-shadow: var(--shadow-card);
}

.detail-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 18px 22px;
}

.detail-head h2 {
  margin: 0;
  font-size: 18px;
  font-weight: var(--weight-semibold);
}

.detail-head p {
  margin: 4px 0 0;
  color: var(--color-text-tertiary);
  font-size: 12px;
}

.detail-tabs {
  display: flex;
  gap: 20px;
  padding: 0 22px;
  border-top: 1px solid var(--color-border);
  border-bottom: 1px solid var(--color-border);
  overflow-x: auto;
  scrollbar-width: none;
}

.detail-tabs button {
  position: relative;
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 12px 2px;
  border: 0;
  color: var(--color-text-secondary);
  font-size: 13px;
  font-weight: var(--weight-medium);
  background: transparent;
  cursor: pointer;
}

.detail-tabs button.active {
  color: var(--linsy-immersive);
  font-weight: var(--weight-semibold);
}

.detail-tabs button.active::after {
  content: '';
  position: absolute;
  right: 0;
  bottom: -1px;
  left: 0;
  height: 2px;
  background: var(--linsy-immersive);
}

.detail-tabs b {
  padding: 1px 6px;
  border-radius: 999px;
  font-size: 12px;
  background: var(--color-surface-muted);
}

.detail-tabs button.active b {
  color: var(--linsy-immersive);
  background: var(--linsy-immersive-soft);
}

.detail-toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  padding: 12px 22px;
  border-bottom: 1px solid var(--color-border);
  background: var(--color-surface-soft);
}

.detail-search {
  width: min(320px, 100%);
}

.detail-table {
  overflow-x: auto;
}

.detail-table table {
  width: 100%;
  min-width: 1060px;
  border-collapse: collapse;
}

.detail-table th {
  height: 44px;
  padding: 0 14px;
  border-bottom: 1px solid var(--color-border);
  color: var(--color-text-secondary);
  font-size: 12px;
  font-weight: var(--weight-semibold);
  text-align: left;
  background: var(--color-surface-soft);
}

.detail-table td {
  height: 54px;
  padding: 10px 14px;
  border-bottom: 1px solid #edf2f2;
  font-size: 13px;
}

.detail-table .num-col {
  text-align: right;
}

.detail-table tbody tr {
  cursor: pointer;
}

.detail-table tbody tr:hover {
  background: #f5fbf9;
}

.risk-name {
  color: var(--linsy-immersive);
  font-weight: var(--weight-semibold);
}

.number {
  color: var(--linsy-immersive);
  font-family: var(--font-mono);
  font-size: 15px;
}

.source,
.status {
  display: inline-flex;
  padding: 3px 8px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: var(--weight-medium);
}

.source.audit { color: var(--color-info); background: var(--color-info-soft); }
.source.supervision { color: var(--color-success); background: var(--color-success-soft); }
.source.control { color: var(--color-warning); background: var(--color-warning-soft); }
.status.running { color: var(--color-warning); background: var(--color-warning-soft); }
.status.closed { color: var(--color-success); background: var(--color-success-soft); }

.empty {
  padding: 48px 24px;
  text-align: center;
  color: var(--color-text-tertiary);
}

.empty strong {
  display: block;
  margin-top: 8px;
  color: var(--color-text);
  font-size: 14px;
}

.empty span {
  display: block;
  margin-top: 4px;
  font-size: 13px;
}

.detail-footer {
  padding: 12px 22px;
  color: var(--color-text-secondary);
  font-size: 12px;
  background: var(--color-surface-soft);
}

.issue-detail > header {
  display: flex;
  justify-content: space-between;
  margin-bottom: 10px;
}

.issue-detail h2 {
  margin: 0 0 14px;
  font-size: 19px;
  line-height: 1.5;
}

.issue-detail dl {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  margin: 0;
}

.issue-detail dl div {
  padding: 12px;
  border-radius: var(--radius-sm);
  background: var(--color-surface-soft);
}

.issue-detail dt {
  color: var(--color-text-tertiary);
  font-size: 12px;
}

.issue-detail dd {
  margin: 4px 0 0;
  color: var(--color-text);
  font-size: 13px;
  font-weight: var(--weight-medium);
}

.issue-detail section {
  margin-top: 16px;
}

.issue-detail section span {
  color: var(--color-text-tertiary);
  font-size: 12px;
}

.issue-detail section p {
  margin: 6px 0 0;
  color: var(--color-text);
  font-size: 13px;
  line-height: 1.75;
}

@media (max-width: 1000px) {
  .kpi-grid {
    grid-template-columns: repeat(2, 1fr);
  }

  .snapshot-meta {
    display: none;
  }

  .chart-grid {
    grid-template-columns: 1fr;
  }

  .department-chart {
    grid-column: auto;
  }

  .department-chart .panel-head {
    flex-wrap: wrap;
  }

  .department-chart .legend {
    width: 100%;
    justify-content: flex-start;
  }
}

@media (max-width: 720px) {
  .coverage-page {
    padding: 18px 16px 36px;
  }

  .page-hero {
    flex-direction: column;
    align-items: flex-start;
  }

  .hero-actions {
    width: 100%;
  }

  .hero-actions button {
    flex: 1;
  }

  .kpi-grid {
    grid-template-columns: 1fr;
  }

  .issue-detail dl {
    grid-template-columns: 1fr;
  }
}
</style>
