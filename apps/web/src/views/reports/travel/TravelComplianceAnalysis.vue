<template>
  <div class="tc-board">
    <!-- 顶栏 -->
    <header class="tc-top">
      <el-button text @click="openLedger()">
        <el-icon><ArrowLeft /></el-icon>返回台账
      </el-button>
      <div class="tc-title">
        <h2>差旅合规监管看板</h2>
        <span class="tc-batch">
          批次 {{ meta.batchMeta?.batchId || '-' }} · 结果更新 {{ meta.batchMeta?.etlTime || '-' }}
          <template v-if="meta.dataRange?.[0]"> · 数据覆盖 {{ meta.dataRange[0] }} ~ {{ meta.dataRange[1] }}</template>
        </span>
      </div>
      <div class="tc-top-actions">
        <el-button @click="openRuleGuide()">
          <el-icon><QuestionFilled /></el-icon>规则说明
        </el-button>
        <el-tooltip content="重新从数据库读取最新跑批结果" placement="bottom">
          <el-button :loading="boardLoading && forceLoading" @click="reloadAll(true)">
            <el-icon><Refresh /></el-icon>同步最新结果
          </el-button>
        </el-tooltip>
        <el-button type="primary" plain @click="openLedger()">在台账中查看</el-button>
      </div>
    </header>

    <!-- 范围筛选 -->
    <section class="tc-scope">
      <div class="seg">
        <button
          v-for="c in categoryTabs"
          :key="c.value"
          type="button"
          :class="{ active: filters.category === c.value }"
          @click="setCategory(c.value)"
        >
          {{ c.label }}
          <em v-if="c.value && summary.byCategory?.[c.value] && !filters.category">{{ summary.byCategory[c.value].count }}</em>
        </button>
      </div>
      <div class="scope-right">
        <el-radio-group v-model="rangePreset" size="small" @change="applyPreset">
          <el-radio-button label="recent">近3个月</el-radio-button>
          <el-radio-button label="year">本年</el-radio-button>
          <el-radio-button label="all">全部</el-radio-button>
          <el-radio-button label="custom" disabled>自定义</el-radio-button>
        </el-radio-group>
        <el-date-picker
          v-model="filters.dateRange"
          type="daterange"
          size="small"
          range-separator="~"
          start-placeholder="开始"
          end-placeholder="结束"
          value-format="YYYY-MM-DD"
          :clearable="false"
          style="width: 240px"
          @change="onDateChange"
        />
        <el-input
          v-model="filters.deptName"
          size="small"
          placeholder="一级部门，回车筛选"
          clearable
          style="width: 170px"
          @keyup.enter="onGlobalChange"
          @clear="onGlobalChange"
        />
        <el-select v-model="filters.riskLevel" size="small" placeholder="全部风险" clearable style="width: 110px" @change="onGlobalChange">
          <el-option label="高风险" value="高" />
          <el-option label="中风险" value="中" />
        </el-select>
      </div>
    </section>

    <div v-if="errorMessage" class="tc-error">
      {{ errorMessage }}
      <el-button size="small" type="danger" plain @click="reloadAll(false)">重试</el-button>
    </div>

    <div v-loading="boardLoading && !hasBoard" class="tc-body">
      <!-- KPI -->
      <section class="kpi-strip" :class="{ dim: boardLoading }">
        <div class="kpi main" @click="clearDrill">
          <span class="k">异常总数</span>
          <b>{{ fmtNum(summary.total) }}</b>
          <span class="delta" :class="deltaClass(summary.total, summary.prevTotal)">{{ deltaText(summary.total, summary.prevTotal) }}</span>
        </div>
        <div class="kpi danger" :class="{ active: filters.riskLevel === '高' }" @click="toggleHighRisk">
          <span class="k">高风险</span>
          <b>{{ fmtNum(summary.high) }}</b>
          <span class="delta" :class="deltaClass(summary.high, summary.prevHigh)">{{ deltaText(summary.high, summary.prevHigh) }}</span>
        </div>
        <div class="kpi">
          <span class="k">涉及员工</span>
          <b>{{ fmtNum(summary.employees) }}</b>
          <span class="sub">其中 {{ summary.multiRuleEmployees || 0 }} 人命中 ≥2 类规则</span>
        </div>
        <div class="kpi">
          <span class="k">涉及行程</span>
          <b>{{ fmtNum(summary.trips) }}</b>
          <span class="sub">按申请单去重</span>
        </div>
        <div class="kpi">
          <span class="k">涉及部门</span>
          <b>{{ fmtNum(summary.departments) }}</b>
          <span class="sub">一级部门</span>
        </div>
      </section>
      <p v-if="summary.prevRange?.length" class="cmp-note">
        对比上期 {{ summary.prevRange[0] }} ~ {{ summary.prevRange[1] }}（同等天数）
      </p>

      <!-- 规则矩阵 -->
      <section class="rule-matrix" :class="{ dim: boardLoading, single: !!insight }">
        <div v-for="group in ruleGroups" :key="group.category" class="rule-group">
          <div class="group-head">
            <span class="dot" :class="`cat-${group.category}`" />
            {{ group.label }}
            <el-button link type="primary" size="small" class="group-guide" @click="openRuleGuide(group.rules[0]?.ruleCode)">
              <el-icon><QuestionFilled /></el-icon>口径
            </el-button>
            <span class="group-total">{{ group.total }} 条 · 高 {{ group.high }}</span>
          </div>
          <div class="rule-list">
            <button
              v-for="r in group.rules"
              :key="r.ruleCode"
              type="button"
              class="rule-item"
              :class="{ active: drill.ruleCode === r.ruleCode, empty: !r.count }"
              :disabled="!r.count"
              @click="toggleRule(r.ruleCode)"
            >
              <div class="ri-top">
                <span class="code">{{ r.ruleCode }}</span>
                <span class="name">{{ r.ruleName }}</span>
                <b>{{ r.count }}</b>
              </div>
              <div class="ri-bar"><i :style="{ width: barWidth(r.count) }" /></div>
              <div class="ri-meta">
                <span :class="{ hot: r.high }">高 {{ r.high }}</span>
                <span v-if="insight && group.total">占比 {{ ((r.count / group.total) * 100).toFixed(1) }}%</span>
                <span>{{ r.employees }} 人</span>
              </div>
            </button>
          </div>
          <div v-if="insight && group.total" class="group-foot">
            <div class="gf-title">风险构成</div>
            <div class="gf-bar">
              <i class="high" :style="{ width: `${(group.high / group.total) * 100}%` }" />
              <i class="mid" :style="{ width: `${((group.total - group.high) / group.total) * 100}%` }" />
            </div>
            <div class="gf-legend">
              <span><em class="high" />高风险 {{ group.high }}（{{ ((group.high / group.total) * 100).toFixed(1) }}%）</span>
              <span><em class="mid" />中风险 {{ group.total - group.high }}</span>
            </div>
          </div>
        </div>

        <div v-if="insight" class="insight" :class="`cat-${insight.category}`">
          <div class="insight-stats">
            <div v-for="s in insight.stats" :key="s.label">
              <span>{{ s.label }}</span><b>{{ s.value }}</b>
            </div>
          </div>
          <div class="insight-body">
            <div v-for="l in insight.lists" :key="l.title" class="insight-list">
              <div class="il-title">{{ l.title }}<span>点击筛选清单</span></div>
              <el-empty v-if="!l.items.length" :image-size="40" description="暂无" />
              <button
                v-for="it in l.items"
                :key="it.name"
                type="button"
                class="il-row"
                :class="{ active: drill.keyword === it.name }"
                :title="it.name"
                @click="toggleKeyword(it.name)"
              >
                <span class="il-name">{{ it.name }}</span>
                <span class="il-bar"><i :style="{ width: `${(it.count / (l.items[0]?.count || 1)) * 100}%` }" /></span>
                <span class="il-num">{{ it.count }}<em v-if="it.high">高{{ it.high }}</em></span>
              </button>
            </div>
            <div class="insight-list">
              <div class="il-title">最新高风险<span>点击查看详情</span></div>
              <el-empty v-if="!insight.latest.length" :image-size="40" description="当前范围无高风险" />
              <button
                v-for="f in insight.latest"
                :key="f.findingId"
                type="button"
                class="il-latest"
                @click="openFinding(f.findingId)"
              >
                <span class="rc" :class="`cat-${insight.category}`">{{ f.ruleCode }}</span>
                <span class="il-latest-main">
                  <b>{{ f.empName || '-' }}</b>
                  <span :title="f.place">{{ f.place || f.ruleName }}</span>
                </span>
                <span class="il-date">{{ (f.eventDate || '').slice(5) }}</span>
              </button>
            </div>
          </div>
        </div>
      </section>

      <!-- 图表 -->
      <el-row :gutter="16" class="chart-row">
        <el-col :span="14">
          <div class="panel">
            <div class="panel-head">
              <span>月度异常趋势</span>
              <span class="panel-hint">点击柱子下钻当月异常</span>
            </div>
            <div ref="trendRef" class="chart" />
            <el-empty v-if="hasBoard && !trend.months?.length" :image-size="60" description="当前范围无异常" class="chart-empty" />
          </div>
        </el-col>
        <el-col :span="10">
          <div class="panel">
            <div class="panel-head">
              <span>部门风险分布</span>
              <span class="panel-hint">按高风险数排序，点击下钻</span>
            </div>
            <div ref="deptRef" class="chart" />
            <el-empty v-if="hasBoard && !departments.length" :image-size="60" description="当前范围无异常" class="chart-empty" />
          </div>
        </el-col>
      </el-row>

      <!-- 人员 + 清单 -->
      <el-row :gutter="16">
        <el-col :span="8">
          <div class="panel people">
            <div class="panel-head">
              <span>重点关注人员</span>
              <span class="panel-hint">高风险多、命中规则多优先</span>
            </div>
            <el-empty v-if="hasBoard && !employees.length" :image-size="60" description="暂无" />
            <ol class="people-list">
              <li
                v-for="(e, idx) in employees"
                :key="e.empK"
                :class="{ active: drill.empK === e.empK }"
                @click="toggleEmployee(e)"
              >
                <span class="rank" :class="{ top: idx < 3 }">{{ idx + 1 }}</span>
                <div class="who">
                  <div class="name">
                    {{ e.empName || e.empNo }}
                    <el-link type="primary" :underline="false" class="profile-link" @click.stop="openEmployee(e.empK)">画像</el-link>
                  </div>
                  <div class="dept">{{ e.deptName }} · 最近 {{ e.latest }}</div>
                  <div class="rule-chips">
                    <span v-for="r in e.rules" :key="r.ruleCode" :class="`cat-${ruleCategory(r.ruleCode)}`">{{ r.ruleCode }}×{{ r.count }}</span>
                  </div>
                </div>
                <div class="score">
                  <b :class="{ hot: e.high }">{{ e.high }}</b><span>高</span>
                  <b>{{ e.count }}</b><span>总</span>
                </div>
              </li>
            </ol>
          </div>
        </el-col>
        <el-col :span="16">
          <div class="panel">
            <div class="panel-head list-head">
              <span>异常清单 <em class="count">{{ fmtNum(listTotal) }}</em></span>
              <div class="list-tools">
                <el-input
                  v-model="drill.keyword"
                  size="small"
                  clearable
                  placeholder="搜索人员/申请单/酒店/地点"
                  style="width: 220px"
                  @input="onKeywordInput"
                  @clear="onDrillChange"
                >
                  <template #prefix><el-icon><Search /></el-icon></template>
                </el-input>
                <el-select v-model="list.sort" size="small" style="width: 120px" @change="onDrillChange">
                  <el-option label="风险优先" value="risk" />
                  <el-option label="日期最新" value="date" />
                  <el-option label="金额最高" value="amount" />
                </el-select>
              </div>
            </div>

            <div v-if="activeChips.length" class="chips">
              <span class="chips-label">下钻条件：</span>
              <el-tag v-for="c in activeChips" :key="c.key" closable size="small" @close="removeChip(c.key)">{{ c.label }}</el-tag>
              <el-button size="small" link type="primary" @click="clearDrill">清空</el-button>
            </div>

            <el-table
              v-loading="listLoading"
              :data="list.items"
              size="small"
              class="finding-table"
              :row-class-name="rowClass"
              height="520"
              @row-click="(row) => openFinding(row.findingId)"
            >
              <el-table-column label="规则" width="140">
                <template #default="{ row }">
                  <span class="rc" :class="`cat-${row.category}`">{{ row.ruleCode }}</span>
                  {{ row.ruleName }}
                </template>
              </el-table-column>
              <el-table-column label="风险" width="64">
                <template #default="{ row }">
                  <el-tag :type="row.riskLevel === '高' ? 'danger' : 'warning'" size="small" effect="light">{{ row.riskLevel }}</el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="eventDate" label="日期" width="100" />
              <el-table-column label="人员" width="130" show-overflow-tooltip>
                <template #default="{ row }">
                  <el-link
                    v-if="row.empK && row.category !== 'share'"
                    type="primary"
                    :underline="false"
                    @click.stop="openEmployee(row.empK)"
                  >{{ row.empName || row.empK }}</el-link>
                  <span v-else>{{ row.empName }}</span>
                </template>
              </el-table-column>
              <el-table-column prop="deptName" label="部门" width="140" show-overflow-tooltip />
              <el-table-column label="异常内容" min-width="220" show-overflow-tooltip>
                <template #default="{ row }">
                  <span class="place">{{ row.place || row.city || '-' }}</span>
                  <span v-if="row.keyword" class="kw">「{{ row.keyword }}」</span>
                  <span v-if="row.metric" class="metric">{{ row.metric }}</span>
                </template>
              </el-table-column>
              <el-table-column prop="applyNo" label="申请单" width="150" show-overflow-tooltip />
              <el-table-column label="" width="56" fixed="right">
                <template #default>
                  <el-icon class="go"><ArrowRight /></el-icon>
                </template>
              </el-table-column>
              <template #empty>
                <el-empty :image-size="60" :description="activeChips.length ? '下钻条件下无异常，可清空条件' : '当前范围无异常'" />
              </template>
            </el-table>
            <div class="pager">
              <el-pagination
                v-model:current-page="list.page"
                v-model:page-size="list.pageSize"
                :total="listTotal"
                :page-sizes="[20, 50, 100]"
                layout="total, sizes, prev, pager, next"
                size="small"
                background
                @current-change="loadList"
                @size-change="onDrillChange"
              />
            </div>
          </div>
        </el-col>
      </el-row>
    </div>

    <TravelFindingDrawer
      v-model="findingDrawer.visible"
      :finding-id="findingDrawer.id"
      @open-employee="openEmployee"
      @open-trip="openTrip"
      @open-ledger="openLedger"
    />
    <TravelEmployeeDrawer
      v-model="employeeDrawer.visible"
      :emp-k="employeeDrawer.empK"
      @open-finding="openFinding"
    />
    <TravelTripDetailDrawer v-model="tripDrawer.visible" :loading="tripDrawer.loading" :detail="tripDrawer.detail" />
    <TravelRuleGuideDialog
      v-model="ruleGuide.visible"
      :rules="rules"
      :category="filters.category"
      :focus-code="ruleGuide.focusCode"
      @drill="drillFromGuide"
    />
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowLeft, ArrowRight, QuestionFilled, Refresh, Search } from '@element-plus/icons-vue'
import { echarts } from '@/components/charts/echarts'
import {
  getTravelComplianceAnalysis,
  getTravelComplianceFindings,
  getTravelComplianceTripDetail
} from '@/api/travelCompliance'
import TravelFindingDrawer from './components/TravelFindingDrawer.vue'
import TravelEmployeeDrawer from './components/TravelEmployeeDrawer.vue'
import TravelTripDetailDrawer from './components/TravelTripDetailDrawer.vue'
import TravelRuleGuideDialog from './components/TravelRuleGuideDialog.vue'

const router = useRouter()
const route = useRoute()

const CATEGORY_LABEL = { share: '酒店合住', other: '预定异常', duty: '差旅履职' }
const CATEGORY_COLOR = { share: '#722ed1', other: '#13c2c2', duty: '#fa8c16' }
const RULE_CATEGORY = {
  A: 'share', B: 'share', C: 'share',
  D1: 'other', D7: 'other', D7X: 'other', D8: 'other',
  F1: 'duty', F2: 'duty', F3: 'duty', F4: 'duty', F5: 'duty', F6: 'duty'
}
const categoryTabs = [
  { value: '', label: '全部异常' },
  { value: 'share', label: '酒店合住' },
  { value: 'other', label: '预定异常' },
  { value: 'duty', label: '差旅履职' }
]

const filters = reactive({ dateRange: [], deptName: '', riskLevel: '', category: '' })
const drill = reactive({ ruleCode: '', month: '', drillDept: '', empK: '', empName: '', keyword: '' })
const list = reactive({ page: 1, pageSize: 20, sort: 'risk', items: [] })
const rangePreset = ref('recent')
const rangeAll = ref(false)

const meta = ref({})
const summary = ref({})
const rules = ref([])
const trend = ref({})
const departments = ref([])
const employees = ref([])
const insight = ref(null)
const listTotal = ref(0)

const boardLoading = ref(false)
const forceLoading = ref(false)
const listLoading = ref(false)
const errorMessage = ref('')
const hasBoard = ref(false)

const findingDrawer = reactive({ visible: false, id: '' })
const employeeDrawer = reactive({ visible: false, empK: '' })
const tripDrawer = reactive({ visible: false, loading: false, detail: null })
const ruleGuide = reactive({ visible: false, focusCode: '' })

const trendRef = ref(null)
const deptRef = ref(null)
let trendChart = null
let deptChart = null
let boardSeq = 0
let listSeq = 0
let keywordTimer = null

const ruleCategory = (code) => RULE_CATEGORY[code] || 'other'
const fmtNum = (v) => (v === null || v === undefined ? '-' : Number(v).toLocaleString())

const deltaText = (cur, prev) => {
  if (prev === null || prev === undefined) return ''
  if (!prev) return cur ? '上期为 0' : '与上期持平'
  const pct = ((cur - prev) / prev) * 100
  if (Math.abs(pct) < 0.5) return '与上期持平'
  return `较上期 ${pct > 0 ? '↑' : '↓'} ${Math.abs(pct).toFixed(1)}%`
}
const deltaClass = (cur, prev) => {
  if (!prev) return ''
  return cur > prev ? 'up' : cur < prev ? 'down' : ''
}

const maxRuleCount = computed(() => Math.max(1, ...rules.value.map((r) => r.count || 0)))
const barWidth = (n) => `${Math.max(n ? 4 : 0, ((n || 0) / maxRuleCount.value) * 100)}%`

const ruleGroups = computed(() => {
  const groups = {}
  rules.value.forEach((r) => {
    const g = groups[r.category] || (groups[r.category] = { category: r.category, label: CATEGORY_LABEL[r.category], rules: [], total: 0, high: 0 })
    g.rules.push(r)
    g.total += r.count || 0
    g.high += r.high || 0
  })
  return ['share', 'other', 'duty'].map((c) => groups[c]).filter(Boolean)
})

const activeChips = computed(() => {
  const chips = []
  if (drill.ruleCode) {
    const r = rules.value.find((x) => x.ruleCode === drill.ruleCode)
    chips.push({ key: 'ruleCode', label: `规则 ${drill.ruleCode}${r ? ' ' + r.ruleName : ''}` })
  }
  if (drill.month) chips.push({ key: 'month', label: `月份 ${drill.month}` })
  if (drill.drillDept) chips.push({ key: 'drillDept', label: `部门 ${drill.drillDept}` })
  if (drill.empK) chips.push({ key: 'empK', label: `人员 ${drill.empName || drill.empK}` })
  if (drill.keyword) chips.push({ key: 'keyword', label: `关键字 ${drill.keyword}` })
  return chips
})

// ------------------------------------------------------------ params & url

const globalParams = () => {
  const p = {}
  if (rangeAll.value) p.range = 'all'
  else if (filters.dateRange?.length === 2) {
    p.dateStart = filters.dateRange[0]
    p.dateEnd = filters.dateRange[1]
  }
  if (filters.deptName) p.deptName = filters.deptName.trim()
  if (filters.riskLevel) p.riskLevel = filters.riskLevel
  if (filters.category) p.category = filters.category
  return p
}

const drillParams = () => {
  const p = {}
  ;['ruleCode', 'month', 'drillDept', 'empK', 'keyword'].forEach((k) => {
    if (drill[k]) p[k] = String(drill[k]).trim()
  })
  return p
}

const syncUrl = () => {
  const query = { ...globalParams(), ...drillParams() }
  if (drill.empName) query.empName = drill.empName
  if (['recent', 'year'].includes(rangePreset.value)) query.preset = rangePreset.value
  if (list.sort !== 'risk') query.sort = list.sort
  if (list.page > 1) query.page = String(list.page)
  router.replace({ query }).catch(() => {})
}

const restoreFromUrl = () => {
  const q = route.query || {}
  if (q.range === 'all') {
    rangeAll.value = true
    rangePreset.value = 'all'
  } else if (q.preset === 'recent') {
    rangePreset.value = 'recent'
  } else if (q.dateStart && q.dateEnd) {
    filters.dateRange = [String(q.dateStart), String(q.dateEnd)]
    rangePreset.value = q.preset === 'year' ? 'year' : 'custom'
  }
  filters.deptName = q.deptName ? String(q.deptName) : ''
  filters.riskLevel = q.riskLevel ? String(q.riskLevel) : ''
  const cat = q.category || q.complianceType
  filters.category = ['share', 'other', 'duty'].includes(cat) ? String(cat) : ''
  ;['ruleCode', 'month', 'drillDept', 'empK', 'empName', 'keyword'].forEach((k) => {
    drill[k] = q[k] ? String(q[k]) : ''
  })
  if (q.sort) list.sort = String(q.sort)
  if (q.page) list.page = Number(q.page) || 1
}

// ------------------------------------------------------------------ loading

const loadBoard = async (force = false) => {
  const seq = ++boardSeq
  boardLoading.value = true
  forceLoading.value = force
  errorMessage.value = ''
  try {
    const res = await getTravelComplianceAnalysis({ ...globalParams(), ...(force ? { force: 1 } : {}) })
    if (seq !== boardSeq) return
    if ((res.code !== 'OK' && res.code !== 200) || !res.data) {
      errorMessage.value = res.message || '看板加载失败'
      return
    }
    const d = res.data
    meta.value = d.meta || {}
    summary.value = d.summary || {}
    rules.value = d.rules || []
    trend.value = d.trend || {}
    departments.value = d.departments || []
    employees.value = d.employees || []
    insight.value = d.insight || null
    hasBoard.value = true
    const applied = meta.value.appliedRange || []
    if (!rangeAll.value && applied[0] && (!filters.dateRange?.length || !filters.dateRange[0])) {
      filters.dateRange = [applied[0], applied[1]]
    }
    if (force) ElMessage.success('已同步最新跑批结果')
    await nextTick()
    renderCharts()
  } catch (e) {
    if (seq !== boardSeq) return
    errorMessage.value = e?.response?.data?.message || e.message || '看板加载失败'
  } finally {
    if (seq === boardSeq) {
      boardLoading.value = false
      forceLoading.value = false
    }
  }
}

const loadList = async () => {
  const seq = ++listSeq
  listLoading.value = true
  syncUrl()
  try {
    const res = await getTravelComplianceFindings({
      ...globalParams(),
      ...drillParams(),
      sort: list.sort,
      page: list.page,
      pageSize: list.pageSize
    })
    if (seq !== listSeq) return
    if ((res.code === 'OK' || res.code === 200) && res.data) {
      list.items = res.data.list || []
      listTotal.value = res.data.total || 0
    } else {
      ElMessage.error(res.message || '异常清单加载失败')
    }
  } catch (e) {
    if (seq !== listSeq) return
    ElMessage.error(e?.response?.data?.message || e.message || '异常清单加载失败')
  } finally {
    if (seq === listSeq) listLoading.value = false
  }
}

const reloadAll = async (force = false) => {
  await loadBoard(force)
  list.page = 1
  loadList()
}

// --------------------------------------------------------------- interactions

const onGlobalChange = () => {
  if (drill.ruleCode && filters.category && ruleCategory(drill.ruleCode) !== filters.category) {
    drill.ruleCode = ''
  }
  reloadAll(false)
}

const setCategory = (value) => {
  if (filters.category === value) return
  filters.category = value
  onGlobalChange()
}

const onDateChange = () => {
  rangeAll.value = false
  rangePreset.value = 'custom'
  onGlobalChange()
}

const applyPreset = (preset) => {
  const end = meta.value.dataRange?.[1]
  if (preset === 'all') {
    rangeAll.value = true
    filters.dateRange = meta.value.dataRange?.[0] ? [...meta.value.dataRange] : []
  } else if (preset === 'year') {
    rangeAll.value = false
    const y = (end || new Date().toISOString()).slice(0, 4)
    filters.dateRange = [`${y}-01-01`, end || `${y}-12-31`]
  } else {
    rangeAll.value = false
    filters.dateRange = []
  }
  onGlobalChange()
}

const toggleHighRisk = () => {
  filters.riskLevel = filters.riskLevel === '高' ? '' : '高'
  onGlobalChange()
}

const onDrillChange = () => {
  list.page = 1
  loadList()
  renderCharts()
}

const onKeywordInput = () => {
  clearTimeout(keywordTimer)
  keywordTimer = setTimeout(onDrillChange, 350)
}

const toggleRule = (code) => {
  drill.ruleCode = drill.ruleCode === code ? '' : code
  onDrillChange()
}

const openRuleGuide = (code = '') => {
  ruleGuide.focusCode = code || drill.ruleCode || ''
  ruleGuide.visible = true
}

const drillFromGuide = (code) => {
  ruleGuide.visible = false
  drill.ruleCode = code
  const cat = ruleCategory(code)
  if (filters.category && filters.category !== cat) {
    filters.category = cat
    reloadAll(false)
    return
  }
  onDrillChange()
}

const toggleKeyword = (name) => {
  drill.keyword = drill.keyword === name ? '' : name
  onDrillChange()
}

const toggleEmployee = (e) => {
  if (drill.empK === e.empK) {
    drill.empK = ''
    drill.empName = ''
  } else {
    drill.empK = e.empK
    drill.empName = e.empName
  }
  onDrillChange()
}

const removeChip = (key) => {
  drill[key] = ''
  if (key === 'empK') drill.empName = ''
  onDrillChange()
}

const clearDrill = () => {
  if (!activeChips.value.length) return
  Object.keys(drill).forEach((k) => { drill[k] = '' })
  onDrillChange()
}

const rowClass = ({ row }) => (row.riskLevel === '高' ? 'row-high' : '')

const openFinding = (id) => {
  if (!id) return
  findingDrawer.id = id
  findingDrawer.visible = true
}

const openEmployee = (empK) => {
  if (!empK) return
  employeeDrawer.empK = String(empK)
  employeeDrawer.visible = true
}

const openTrip = async (applyNo) => {
  if (!applyNo) return
  tripDrawer.visible = true
  tripDrawer.loading = true
  tripDrawer.detail = null
  try {
    const res = await getTravelComplianceTripDetail(applyNo)
    if ((res.code === 'OK' || res.code === 200)) tripDrawer.detail = res.data
    else ElMessage.warning(res.message || '未找到该行程')
  } catch (e) {
    ElMessage.error(e?.response?.data?.message || e.message || '获取行程失败')
  } finally {
    tripDrawer.loading = false
  }
}

const openLedger = (applyNo) => {
  const query = { from: 'board' }
  const range = filters.dateRange?.length === 2 ? filters.dateRange : meta.value.appliedRange
  if (!applyNo && range?.[0]) {
    query.dateStart = range[0]
    query.dateEnd = range[1]
  }
  if (applyNo) {
    query.applyNo = applyNo
  } else {
    if (filters.deptName) query.deptName = filters.deptName
    if (filters.riskLevel) query.riskLevel = filters.riskLevel
    if (drill.ruleCode) query.ruleCode = drill.ruleCode
    query.complianceType = filters.category || 'any'
  }
  router.push({ path: '/reports/travel-compliance', query })
}

// ------------------------------------------------------------------ charts

const renderCharts = () => {
  renderTrend()
  renderDept()
}

const renderTrend = () => {
  if (!trendRef.value) return
  trendChart = trendChart || echarts.init(trendRef.value)
  const months = trend.value.months || []
  const series = (trend.value.series || [])
    .filter((s) => !filters.category || s.category === filters.category)
    .map((s) => ({
      name: s.name,
      type: 'bar',
      stack: 'total',
      barMaxWidth: 34,
      itemStyle: { color: CATEGORY_COLOR[s.category] },
      data: s.data.map((v, i) => ({
        value: v,
        itemStyle: { opacity: drill.month && drill.month !== months[i] ? 0.25 : 1 }
      }))
    }))
  series.push({
    name: '高风险',
    type: 'line',
    smooth: true,
    symbolSize: 6,
    itemStyle: { color: '#dc2626' },
    lineStyle: { width: 2 },
    data: trend.value.high || []
  })
  trendChart.setOption({
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    legend: { top: 0, right: 0, itemWidth: 10, itemHeight: 10, textStyle: { fontSize: 12 } },
    grid: { left: 40, right: 16, top: 34, bottom: 28 },
    xAxis: { type: 'category', data: months, axisTick: { show: false } },
    yAxis: { type: 'value', splitLine: { lineStyle: { color: '#f0f2f5' } } },
    series
  }, true)
  trendChart.off('click')
  trendChart.on('click', (p) => {
    const m = months[p.dataIndex]
    if (!m) return
    drill.month = drill.month === m ? '' : m
    onDrillChange()
  })
}

const renderDept = () => {
  if (!deptRef.value) return
  deptChart = deptChart || echarts.init(deptRef.value)
  const rows = [...departments.value].reverse()
  const names = rows.map((d) => d.deptName)
  const dim = (d) => (drill.drillDept && drill.drillDept !== d.deptName ? 0.25 : 1)
  deptChart.setOption({
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter: (ps) => {
        const d = rows[ps[0].dataIndex]
        return `<b>${d.deptName}</b><br/>异常 ${d.count} · 高风险 ${d.high}<br/>涉及 ${d.employees} 人 · 最多：${d.topRule} ${d.topRuleName}`
      }
    },
    legend: { top: 0, right: 0, itemWidth: 10, itemHeight: 10, textStyle: { fontSize: 12 } },
    grid: { left: 8, right: 30, top: 30, bottom: 10, containLabel: true },
    xAxis: { type: 'value', splitLine: { lineStyle: { color: '#f0f2f5' } } },
    yAxis: {
      type: 'category',
      data: names,
      axisTick: { show: false },
      axisLabel: { width: 110, overflow: 'truncate', fontSize: 12 }
    },
    series: [
      {
        name: '高风险',
        type: 'bar',
        stack: 'd',
        barMaxWidth: 16,
        itemStyle: { color: '#dc2626' },
        data: rows.map((d) => ({ value: d.high, itemStyle: { opacity: dim(d) } }))
      },
      {
        name: '中风险',
        type: 'bar',
        stack: 'd',
        barMaxWidth: 16,
        itemStyle: { color: '#f59e0b' },
        label: { show: true, position: 'right', fontSize: 11, color: '#606266', formatter: (p) => rows[p.dataIndex].count },
        data: rows.map((d) => ({ value: d.count - d.high, itemStyle: { opacity: dim(d) } }))
      }
    ]
  }, true)
  deptChart.off('click')
  deptChart.on('click', (p) => {
    const d = rows[p.dataIndex]
    if (!d) return
    drill.drillDept = drill.drillDept === d.deptName ? '' : d.deptName
    onDrillChange()
  })
}

const onResize = () => {
  trendChart?.resize()
  deptChart?.resize()
}

onMounted(() => {
  restoreFromUrl()
  const savedPage = list.page
  loadBoard(false).then(() => {
    list.page = savedPage
    loadList()
  })
  window.addEventListener('resize', onResize)
})

onBeforeUnmount(() => {
  clearTimeout(keywordTimer)
  window.removeEventListener('resize', onResize)
  trendChart?.dispose()
  deptChart?.dispose()
  trendChart = null
  deptChart = null
})
</script>

<style lang="scss" scoped>
$primary: #1890ff;
$primary-light: #e6f7ff;
$share: #722ed1;
$other: #13c2c2;
$duty: #fa8c16;

.tc-board { padding: 16px 20px 32px; background: #f5f7fa; min-height: calc(100vh - 84px); color: #262626; }

.tc-top { display: flex; align-items: center; gap: 12px; margin-bottom: 12px;
  .tc-title { display: flex; flex-direction: column; gap: 2px;
    h2 { margin: 0; font-size: 20px; font-weight: 600; }
    .tc-batch { font-size: 12px; color: #8f959e; }
  }
  .tc-top-actions { margin-left: auto; display: flex; gap: 8px; }
}

.tc-scope { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
  background: #fff; border-radius: 10px; padding: 10px 14px; margin-bottom: 14px; border: 1px solid #ebedf0;
  .seg { display: inline-flex; background: #f2f3f5; border-radius: 8px; padding: 3px;
    button { border: 0; background: transparent; padding: 6px 14px; border-radius: 6px; font-size: 13px; color: #4e5969; cursor: pointer;
      em { font-style: normal; margin-left: 4px; font-size: 12px; color: #8f959e; }
      &.active { background: $primary; color: #fff; font-weight: 600; box-shadow: 0 1px 3px rgba(0,0,0,.08); }
    }
  }
  .scope-right { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
}

.tc-error { display: flex; align-items: center; justify-content: space-between; background: #fef0f0; color: #c45656; padding: 10px 14px; border-radius: 8px; margin-bottom: 12px; font-size: 13px; }
.tc-body { min-height: 400px; }
.dim { opacity: .6; transition: opacity .2s; }

.kpi-strip { display: grid; grid-template-columns: 1.3fr 1.1fr 1fr 1fr 1fr; gap: 12px; }
.kpi { background: #fff; border: 1px solid #ebedf0; border-radius: 10px; padding: 14px 16px; display: flex; flex-direction: column; gap: 4px; cursor: default;
  .k { font-size: 13px; color: #646a73; }
  b { font-size: 26px; font-weight: 700; font-variant-numeric: tabular-nums; line-height: 1.2; }
  .sub { font-size: 12px; color: #8f959e; }
  .delta { font-size: 12px; color: #8f959e; &.up { color: #dc2626; } &.down { color: #16a34a; } }
  &.main { cursor: pointer; background: linear-gradient(135deg, #1890ff 0%, #40a9ff 100%); border-color: #1890ff; color: #fff;
    .k, .delta { color: rgba(255,255,255,.7); }
    .delta.up, .delta.down { color: #fff; font-weight: 500; }
  }
  &.danger { cursor: pointer; b { color: #dc2626; }
    &:hover, &.active { border-color: #dc2626; box-shadow: 0 0 0 1px #dc2626 inset; }
  }
}
.cmp-note { margin: 6px 2px 14px; font-size: 12px; color: #8f959e; }

.rule-matrix { display: grid; grid-template-columns: 3fr 4fr 6fr; gap: 12px; margin-bottom: 14px;
  &.single { grid-template-columns: minmax(260px, 4fr) minmax(0, 9fr);
    .rule-list { grid-template-columns: 1fr; gap: 10px; }
    .rule-item { padding: 10px 12px; }
    .rule-group { display: flex; flex-direction: column; }
  }
}
.group-foot { margin-top: auto; padding-top: 14px;
  .gf-title { font-size: 12px; color: #646a73; margin-bottom: 6px; }
  .gf-bar { display: flex; height: 8px; border-radius: 4px; overflow: hidden; background: #f0f2f5;
    i { display: block; height: 100%; }
  }
  .gf-legend { display: flex; justify-content: space-between; margin-top: 6px; font-size: 12px; color: #646a73;
    em { display: inline-block; width: 8px; height: 8px; border-radius: 2px; margin-right: 4px; }
  }
  .high { background: #f5222d; }
  .mid { background: #faad14; }
}
.insight { background: #fff; border: 1px solid #ebedf0; border-radius: 10px; padding: 12px; display: flex; flex-direction: column; gap: 12px; min-width: 0;
  --cat: #{$primary};
  &.cat-share { --cat: #{$share}; }
  &.cat-other { --cat: #{$other}; }
  &.cat-duty { --cat: #{$duty}; }
}
.insight-stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px;
  div { background: $primary-light; border-radius: 8px; padding: 8px 12px; display: flex; flex-direction: column; gap: 2px; }
  span { font-size: 12px; color: #646a73; }
  b { font-size: 18px; color: $primary; font-variant-numeric: tabular-nums; }
}
.insight-body { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
.insight-list { min-width: 0; display: flex; flex-direction: column; gap: 2px;
  .il-title { font-size: 13px; font-weight: 600; margin-bottom: 4px; display: flex; justify-content: space-between; align-items: baseline;
    span { font-size: 12px; font-weight: normal; color: #a8abb2; }
  }
}
.il-row { display: grid; grid-template-columns: minmax(0, 1fr) 56px auto; align-items: center; gap: 8px; border: 0; background: transparent; padding: 5px 6px; border-radius: 6px; cursor: pointer; text-align: left; font-size: 12px; color: #303133;
  &:hover { background: #f5f7fa; }
  &.active { background: $primary-light; color: $primary; }
  .il-name { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .il-bar { height: 4px; background: #f0f2f5; border-radius: 2px; overflow: hidden;
    i { display: block; height: 100%; background: var(--cat); border-radius: 2px; }
  }
  .il-num { font-variant-numeric: tabular-nums; font-weight: 600; white-space: nowrap;
    em { font-style: normal; font-weight: normal; color: #f5222d; font-size: 12px; margin-left: 4px; }
  }
}
.il-latest { display: flex; align-items: center; gap: 8px; border: 0; background: transparent; padding: 5px 6px; border-radius: 6px; cursor: pointer; text-align: left; font-size: 12px; min-width: 0;
  &:hover { background: #f5f7fa; }
  .rc { flex-shrink: 0; font-weight: 700; font-size: 12px; color: #fff; border-radius: 4px; padding: 0 5px; line-height: 18px; background: var(--cat); }
  .il-latest-main { flex: 1; min-width: 0; display: flex; flex-direction: column;
    b { font-size: 12px; color: #303133; }
    span { color: #909399; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  }
  .il-date { color: #a8abb2; flex-shrink: 0; }
}
.rule-group { background: #fff; border: 1px solid #ebedf0; border-radius: 10px; padding: 12px;
  .group-head { display: flex; align-items: center; gap: 6px; font-size: 13px; font-weight: 600; margin-bottom: 10px;
    .group-guide { font-weight: normal; padding: 0; height: auto; }
    .group-total { margin-left: auto; font-weight: normal; font-size: 12px; color: #8f959e; }
  }
  .rule-list { display: grid; grid-template-columns: repeat(auto-fill, minmax(118px, 1fr)); gap: 8px; }
}
.dot { width: 8px; height: 8px; border-radius: 50%;
  &.cat-share { background: $share; } &.cat-other { background: $other; } &.cat-duty { background: $duty; }
}
.rule-item { text-align: left; border: 1px solid #ebedf0; background: #fafbfc; border-radius: 8px; padding: 8px 10px; cursor: pointer; transition: border-color .15s, background .15s;
  &:hover:not(:disabled) { border-color: #c9cdd4; background: #fff; }
  &.active { border-color: $primary; background: $primary-light; box-shadow: 0 0 0 1px $primary inset; }
  &.empty { cursor: not-allowed; opacity: .45; }
  .ri-top { display: flex; align-items: baseline; gap: 4px;
    .code { font-weight: 700; font-size: 12px; color: #4e5969; }
    .name { font-size: 12px; color: #646a73; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    b { margin-left: auto; font-size: 16px; font-variant-numeric: tabular-nums; }
  }
  .ri-bar { height: 3px; background: #eef0f3; border-radius: 2px; margin: 6px 0 5px; overflow: hidden;
    i { display: block; height: 100%; background: $primary; border-radius: 2px; }
  }
  .ri-meta { display: flex; justify-content: space-between; font-size: 12px; color: #8f959e;
    .hot { color: #dc2626; font-weight: 600; }
  }
}

.chart-row { margin-bottom: 14px; }
.panel { background: #fff; border: 1px solid #ebedf0; border-radius: 10px; padding: 12px 14px; position: relative; height: 100%;
  .panel-head { display: flex; align-items: center; justify-content: space-between; font-size: 14px; font-weight: 600; margin-bottom: 8px;
    .panel-hint { font-size: 12px; font-weight: normal; color: #8f959e; }
  }
}
.chart { height: 280px; }
.chart-empty { position: absolute; inset: 40px 0 0; background: #fff; }

.people { height: 640px; overflow: hidden; display: flex; flex-direction: column; }
.people-list { list-style: none; margin: 0; padding: 0; overflow-y: auto; flex: 1;
  li { display: flex; gap: 10px; align-items: flex-start; padding: 10px 6px; border-bottom: 1px solid #f2f3f5; cursor: pointer; border-radius: 6px;
    &:hover { background: #f7f8fa; }
    &.active { background: $primary-light; box-shadow: inset 3px 0 0 $primary; }
  }
  .rank { width: 20px; height: 20px; border-radius: 4px; background: #f2f3f5; font-size: 12px; display: flex; align-items: center; justify-content: center; color: #646a73; flex-shrink: 0;
    &.top { background: $primary; color: #fff; }
  }
  .who { flex: 1; min-width: 0;
    .name { font-size: 14px; font-weight: 600; display: flex; align-items: center; gap: 6px; }
    .profile-link { font-size: 12px; font-weight: normal; }
    .dept { font-size: 12px; color: #8f959e; margin: 2px 0 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  }
  .rule-chips { display: flex; flex-wrap: wrap; gap: 4px;
    span { font-size: 12px; padding: 0 5px; border-radius: 3px; line-height: 17px;
      &.cat-share { color: $share; background: rgba(114,46,209,.08); }
      &.cat-other { color: $other; background: rgba(19,194,194,.1); }
      &.cat-duty { color: $duty; background: rgba(250,140,22,.1); }
    }
  }
  .score { display: grid; grid-template-columns: auto auto; column-gap: 3px; align-items: baseline; text-align: right; flex-shrink: 0;
    b { font-size: 15px; font-variant-numeric: tabular-nums; &.hot { color: #dc2626; } }
    span { font-size: 12px; color: #8f959e; }
  }
}

.list-head { gap: 12px;
  .count { font-style: normal; margin-left: 6px; font-size: 13px; color: #8f959e; font-weight: normal; }
  .list-tools { display: flex; gap: 8px; }
}
.chips { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-bottom: 8px; padding: 6px 8px; background: #f7f8fa; border-radius: 6px;
  .chips-label { font-size: 12px; color: #646a73; }
}
.finding-table {
  :deep(tr) { cursor: pointer; }
  :deep(.row-high td:first-child) { box-shadow: inset 3px 0 0 #dc2626; }
  .rc { display: inline-block; min-width: 26px; text-align: center; font-weight: 700; font-size: 12px; color: #fff; border-radius: 4px; padding: 0 4px; margin-right: 4px; line-height: 18px;
    &.cat-share { background: $share; } &.cat-other { background: $other; } &.cat-duty { background: $duty; }
  }
  .place { color: #262626; }
  .kw { color: #dc2626; margin-left: 2px; }
  .metric { color: #8f959e; margin-left: 6px; font-size: 12px; }
  .go { color: #c9cdd4; }
}
.pager { display: flex; justify-content: flex-end; padding-top: 10px; }

@media (max-width: 1440px) {
  .kpi-strip { grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); }
  .rule-matrix, .rule-matrix.single { grid-template-columns: 1fr; }
}
</style>
