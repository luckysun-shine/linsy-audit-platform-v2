<template>
  <div class="report-page">
    <template v-if="!selectedReport">
      <header class="page-intro">
        <div><p>AUDIT REPORT CENTER</p><h1>审监报表中心</h1><span>集中完成条件取数、风险分析、明细下钻、文件导出和生成记录管理。</span></div>
        <div class="intro-actions"><button type="button" @click="activeTab='records'">生成记录 <b>{{ generatingCount }}</b></button></div>
      </header>

      <nav class="center-tabs">
        <button v-for="tab in centerTabs" :key="tab.value" type="button" :class="{active:activeTab===tab.value}" @click="activeTab=tab.value">{{ tab.label }}<b v-if="tab.count!==undefined">{{ tab.count }}</b></button>
      </nav>

      <template v-if="activeTab==='catalog'">
        <section v-if="migrationBatches.length" class="migration-strip">
          <article v-for="batch in migrationBatches" :key="batch.code"><div><span>{{ batch.code }}</span><strong>{{ batch.name }}</strong><small>计划 {{ batch.targetDate }}</small></div><div class="batch-progress"><i :style="{width:`${Math.round(batch.ready/batch.scope*100)}%`}"></i></div><em>{{ batch.ready }}/{{ batch.scope }} 可用 · {{ batch.traffic }}% 流量</em></article>
        </section>
        <section class="quick-access">
          <header><div><span>MY REPORT SHORTCUTS</span><h2>我的报表快捷入口</h2><p>订阅常用报表后会显示在这里，点击即可快速进入。</p></div><strong>{{ subscribedReports.length }} 项订阅</strong></header>
          <div v-if="subscribedReports.length" class="quick-report-grid">
            <article v-for="report in subscribedReports" :key="report.id" :class="categoryClass(report.category)">
              <div class="report-icon">{{ report.icon }}</div>
              <div><span>{{ report.category }} · {{ report.frequency }}</span><h3>{{ report.title }}</h3><p>{{ report.description }}</p></div>
              <div class="quick-actions"><button type="button" class="remove" @click="toggleSubscription(report.id)">取消订阅</button><button type="button" @click="openReport(report.id)">进入报表 →</button></div>
            </article>
          </div>
          <div v-else class="quick-empty"><div>☆</div><strong>还没有订阅报表</strong><span>在下方报表目录点击“订阅”，常用报表就会出现在这里。</span></div>
        </section>

        <section class="catalog-card">
          <header class="catalog-tools">
            <el-input v-model="keyword" clearable :prefix-icon="Search" placeholder="搜索报表名称、说明、负责人或数据源" style="flex: 1; min-width: 240px" />
            <div><button v-for="item in categories" :key="item.value" type="button" :class="{active:category===item.value}" @click="category=item.value">{{ item.label }}<b>{{ item.count }}</b></button></div>
            <el-select v-model="sortBy" filterable placeholder="排序方式" style="width: 130px">
              <el-option value="default" label="默认排序" />
              <el-option value="recent" label="最近使用" />
              <el-option value="name" label="按名称" />
            </el-select>
          </header>
          <div class="report-grid">
            <article v-for="report in filteredReports" :key="report.id" :class="['report-card',categoryClass(report.category)]">
              <header><div class="report-icon">{{ report.icon }}</div><div><em>{{ report.category }}</em><span v-if="report.hasAnalysis">含分析看板</span></div></header>
              <h3>{{ report.title }}</h3><p>{{ report.description }}</p>
              <div class="report-meta"><span>数据源</span><strong>{{ report.source }}</strong><span>更新频率</span><strong>{{ report.frequency }}</strong></div>
              <footer><div><span v-if="report.owner">负责人 {{ report.owner }}</span><span v-else>平台公共报表</span></div><div class="card-actions"><button type="button" :class="{subscribed:subscriptions.includes(report.id)}" @click="toggleSubscription(report.id)">{{ subscriptions.includes(report.id)?'已订阅':'＋ 订阅' }}</button><button type="button" @click="openReport(report.id)">进入报表 →</button></div></footer>
            </article>
          </div>
          <div v-if="!filteredReports.length" class="empty">没有符合条件的报表</div>
        </section>
      </template>

      <section v-else-if="activeTab==='records'" class="records-panel">
        <header><div><h2>报表生成记录</h2><p>集中查看异步生成进度、文件状态、下载和失效时间。</p></div><button type="button" @click="refreshRecords">刷新状态</button></header>
        <div class="record-filters"><label><el-icon><Search /></el-icon><input v-model="recordKeyword" placeholder="搜索任务名称或执行人" /></label><button :class="{active:recordStatus==='all'}" @click="recordStatus='all'">全部</button><button :class="{active:recordStatus==='generating'}" @click="recordStatus='generating'">生成中</button><button :class="{active:recordStatus==='success'}" @click="recordStatus='success'">已完成</button><button :class="{active:recordStatus==='failed'}" @click="recordStatus='failed'">失败</button></div>
        <div class="record-table-wrap"><table><thead><tr><th>任务编号</th><th>报表名称</th><th>查询条件</th><th>生成进度</th><th>文件状态</th><th>创建时间</th><th>预计失效</th><th>执行人</th><th>操作</th></tr></thead><tbody><tr v-for="record in filteredRecords" :key="record.id"><td>{{ record.id }}</td><td><strong>{{ record.name }}</strong></td><td>{{ record.condition }}</td><td><div class="record-progress"><div><i :style="{width:`${record.progress}%`}"></i></div><span>{{ record.progress }}%</span></div></td><td><em :class="record.status">{{ recordStatusLabel(record.status) }}</em></td><td>{{ record.createdAt }}</td><td>{{ record.expiresAt }}</td><td>{{ record.operator }}</td><td><button v-if="record.status==='success'&&record.resultReady" @click="downloadResult(record)">下载</button><button v-else-if="record.status==='success'" @click="notify('结果文件尚未就绪，请稍后刷新')">等待文件</button><button v-else-if="record.status==='generating'" @click="cancelRun(record)">取消任务</button><button v-else @click="rerun(record)">重新生成</button></td></tr></tbody></table></div>
      </section>

      <section v-else class="subscriptions-panel">
        <header><div><h2>我的报表订阅</h2><p>按日、周或月自动生成报表并推送给指定人员。</p></div><button type="button" @click="notify('请在报表详情中选择订阅')">＋ 新建订阅</button></header>
        <div class="subscription-grid"><article v-for="id in subscriptions" :key="id"><div class="report-icon">{{ getReport(id)?.icon }}</div><div><strong>{{ getReport(id)?.title }}</strong><span>每月5日 08:00 · 企业邮箱</span><p>接收人：林智远、审计监察部管理组</p></div><button type="button" @click="toggleSubscription(id)">取消订阅</button></article></div>
        <div v-if="!subscriptions.length" class="empty">当前没有报表订阅</div>
      </section>
    </template>

    <template v-else>
      <header class="runner-head">
        <button type="button" @click="backToCatalog">← 返回报表目录</button>
        <div><span>{{ selectedReport.category }} · {{ selectedReport.id }}</span><h1>{{ selectedReport.title }}</h1><p>{{ selectedReport.description }}</p></div>
        <div class="runner-actions"><button type="button" :class="{subscribed:subscriptions.includes(selectedReport.id)}" @click="toggleSubscription(selectedReport.id)">{{ subscriptions.includes(selectedReport.id)?'已订阅':'订阅报表' }}</button><button type="button" @click="createExport">导出 Excel</button><button v-if="selectedReport.hasAnalysis" class="primary" type="button" @click="analysisMode=!analysisMode">{{ analysisMode?'返回明细':'查看分析看板' }}</button></div>
      </header>

      <section class="report-info-strip"><span><em>数据源</em><strong>{{ selectedReport.source }}</strong></span><span><em>更新频率</em><strong>{{ selectedReport.frequency }}</strong></span><span><em>最近更新</em><strong>2026-11-03 08:30</strong></span><span><em>数据权限</em><strong>按组织权限过滤</strong></span></section>

      <section class="query-panel">
        <header><div><h2>查询条件</h2><p>设置条件后查询预览，导出任务会保留本次筛选条件。</p></div><button type="button" @click="resetQuery">重置条件</button></header>
        <div class="query-grid">
          <label v-for="field in selectedReport.filters" :key="field">
            <span>{{ field }}</span>
            <el-select
              v-if="field.includes('部门')||field.includes('渠道')||field.includes('状态')"
              v-model="query[field]"
              filterable
              clearable
              value-on-clear=""
              placeholder="全部"
              style="width: 100%"
            >
              <el-option value="" label="全部" />
              <el-option v-for="option in filterOptions(field)" :key="option" :value="option" :label="option" />
            </el-select>
            <el-date-picker
              v-else-if="field.includes('日期')||field.includes('月份')"
              v-model="query[field]"
              :type="field.includes('月份') ? 'month' : 'date'"
              :value-format="field.includes('月份') ? 'YYYY-MM' : 'YYYY-MM-DD'"
              :placeholder="`选择${field}`"
              clearable
              style="width: 100%"
            />
            <el-input v-else v-model="query[field]" clearable :placeholder="`请输入${field}`" />
          </label>
        </div>
        <footer><span>预计查询 {{ selectedReport.estimateRows.toLocaleString() }} 条数据</span><button type="button" @click="runQuery">{{ querying?'正在查询…':'查询预览' }}</button></footer>
      </section>

      <template v-if="analysisMode">
        <section class="analysis-panel">
          <div class="analysis-title">
            <div><h2>{{ selectedReport.title }}分析</h2><p>风险趋势、结构分布与重点对象下钻</p></div>
            <el-select v-model="analysisPeriod" filterable style="width: 140px">
              <el-option value="6m" label="最近6个月" />
              <el-option value="year" label="本年度" />
            </el-select>
          </div>
          <div class="kpi-grid"><article v-for="(kpi,index) in selectedReport.kpis" :key="kpi.label"><span>{{ kpi.label }}</span><strong>{{ kpi.value }}</strong><small :class="{down:index%2===0}">{{ index%2===0?'↓ 8.4%':'↑ 3.2%' }} 环比</small></article></div>
          <div class="chart-grid">
            <article>
              <header><h3>风险趋势</h3><span>{{ analysisPeriod === 'year' ? '本年度' : '近6个月' }}</span></header>
              <AppEChart :option="reportTrendOption" height="220px" />
            </article>
            <article>
              <header><h3>风险分布</h3><span>按业务分类</span></header>
              <AppEChart :option="reportBarOption" height="220px" />
            </article>
          </div>
        </section>
      </template>

      <section v-else class="preview-panel">
        <header><div><h2>查询结果</h2><p>{{ previewSummary }}</p></div><div><button type="button" @click="columnMenuOpen=!columnMenuOpen">列设置</button><button type="button" @click="createExport">导出当前结果</button></div></header>
        <div v-if="columnMenuOpen" class="column-menu"><label v-for="column in previewColumns" :key="column"><input type="checkbox" :checked="visibleColumns.includes(column)" @change="toggleColumn(column)" />{{ column }}</label></div>
        <p v-if="previewError" class="preview-empty">{{ previewError }}</p>
        <div v-else-if="!previewRows.length" class="preview-empty">设置条件后点击“查询预览”，结果会显示在这里。</div>
        <div v-else class="preview-table-wrap"><table><thead><tr><th v-for="column in visibleColumns" :key="column">{{ column }}</th><th>操作</th></tr></thead><tbody><tr v-for="(row,index) in previewRows" :key="index"><td v-for="column in visibleColumns" :key="column"><em v-if="column.includes('风险')||column.includes('状态')" :class="valueTone(String(row[column]||''))">{{ row[column] }}</em><template v-else>{{ row[column] }}</template></td><td><button @click="detailRow=row">查看明细</button></td></tr></tbody></table></div>
        <aside v-if="detailRow" class="preview-detail"><header><strong>记录明细</strong><button type="button" @click="detailRow=null">关闭</button></header><dl><div v-for="column in previewColumns" :key="column"><dt>{{ column }}</dt><dd>{{ detailRow[column] ?? '—' }}</dd></div></dl></aside>
      </section>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { CircleCheck, Search } from '@element-plus/icons-vue'
import AppEChart from '@/components/charts/AppEChart.vue'
import { usePersistentSelection } from '@/composables/usePersistentSelection'
import { reportToolOperationsRepository, type OperationTask, type ReportWorkspace } from '@/api/reportToolOperations'
import type { EChartsCoreOption } from 'echarts/core'
import { notifyMessage } from '@/utils/feedback'

interface Kpi {label:string;value:string}
interface ReportDefinition {id:string;title:string;description:string;category:string;icon:string;source:string;frequency:string;owner:string;enabled:boolean;hasAnalysis:boolean;filters:string[];columns:string[];estimateRows:number;kpis:Kpi[]}
interface GenerateRecord {id:string;name:string;condition:string;progress:number;status:'generating'|'success'|'failed'|'cancelled';createdAt:string;expiresAt:string;operator:string;resultReady?:boolean;resultFileName?:string}
const router=useRouter(),route=useRoute()
const reports:ReportDefinition[]=[
  {id:'purchase-bom-change',title:'采购物料BOM版本变化提示',description:'展示同一供应商下采购物料BOM版本变化，支持按采购时间、供应商和物料筛选导出。',category:'供应链',icon:'BOM',source:'采购订单反馈表',frequency:'每日 07:30',owner:'生豪（13976）',enabled:true,hasAnalysis:false,filters:['开始日期','结束日期','供应商','物料编码'],columns:['采购单号','供应商','物料编码','旧BOM版本','新BOM版本','变更日期','风险状态'],estimateRows:286,kpis:[{label:'版本变化物料',value:'42'},{label:'涉及供应商',value:'18'},{label:'高频变更',value:'7'},{label:'待核查',value:'12'}]},
  {id:'employee-attendance',title:'员工全面考勤报表',description:'展示员工月度出勤、异常、加班和弹性办公等全面考勤指标。',category:'人事考勤',icon:'考勤',source:'员工月度全面考勤详情',frequency:'每日 06:00',owner:'',enabled:true,hasAnalysis:false,filters:['统计月份','一级部门','员工姓名'],columns:['员工姓名','一级部门','应出勤天数','实际出勤','迟到次数','缺卡次数','弹性办公','考勤状态'],estimateRows:3186,kpis:[{label:'统计员工',value:'3,186'},{label:'正常出勤率',value:'96.8%'},{label:'异常员工',value:'102'},{label:'缺卡次数',value:'186'}]},
  {id:'employee-outing',title:'员工外出统计表',description:'展示员工每日外出明细和异常情况，外出异常次数大于1时形成风险提示。',category:'人事考勤',icon:'外出',source:'员工外出详情',frequency:'每日 06:10',owner:'',enabled:true,hasAnalysis:false,filters:['开始日期','结束日期','一级部门','员工姓名'],columns:['日期','员工姓名','一级部门','外出次数','申请时长','实际时长','异常次数','风险状态'],estimateRows:864,kpis:[{label:'外出记录',value:'864'},{label:'外出员工',value:'327'},{label:'异常记录',value:'41'},{label:'异常率',value:'4.7%'}]},
  {id:'vehicle-presence',title:'林氏总部在场车辆统计',description:'展示总部各时点在场车辆和外出数量，可跳转在场分析并下钻车辆出入记录。',category:'人事考勤',icon:'车辆',source:'总部车辆出入记录',frequency:'每30分钟',owner:'',enabled:true,hasAnalysis:true,filters:['统计日期','车辆类型','在场状态'],columns:['统计时点','在场车辆','外出车辆','新增入场','新增出场','异常车辆','状态'],estimateRows:96,kpis:[{label:'当前在场',value:'368'},{label:'今日入场',value:'542'},{label:'今日出场',value:'516'},{label:'异常车辆',value:'8'}]},
  {id:'flexible-office',title:'员工弹性办公详情报表',description:'展示员工弹性办公时长和使用情况，并提供制度执行复盘分析。',category:'人事考勤',icon:'弹性',source:'考勤汇总月报表',frequency:'每日 06:20',owner:'',enabled:true,hasAnalysis:true,filters:['统计月份','一级部门','员工姓名'],columns:['员工姓名','一级部门','弹性办公天数','弹性时长','晚到次数','早退次数','使用率','状态'],estimateRows:1682,kpis:[{label:'使用员工',value:'1,682'},{label:'使用天数',value:'8,416'},{label:'平均时长',value:'1.4h'},{label:'异常记录',value:'63'}]},
  {id:'employee-makeup-exception',title:'员工补卡异常报表',description:'自动判断上下班补卡，并对比出入记录，时间差超过10分钟判定异常。',category:'人事考勤',icon:'补卡',source:'员工补卡异常详情',frequency:'每日 06:30',owner:'',enabled:true,hasAnalysis:false,filters:['开始日期','结束日期','一级部门','员工姓名'],columns:['补卡日期','员工姓名','一级部门','补卡类型','补卡时间','出入时间','差值分钟','风险状态'],estimateRows:235,kpis:[{label:'补卡记录',value:'235'},{label:'涉及员工',value:'168'},{label:'异常补卡',value:'37'},{label:'异常率',value:'15.7%'}]},
  {id:'dealer-lead',title:'经销商引流监管报表',description:'识别流量承接、跟进履职、货品结构、竞品和历史违规风险，支持门店下钻。',category:'渠道销售',icon:'引流',source:'门店月度引流与经营明细',frequency:'每月3日',owner:'',enabled:true,hasAnalysis:true,filters:['统计月份','渠道','经销商','门店名称'],columns:['经销商','门店名称','引流数量','有效跟进','成交数量','转化率','风险项','风险等级'],estimateRows:1258,kpis:[{label:'覆盖门店',value:'1,258'},{label:'引流总量',value:'48,620'},{label:'平均转化率',value:'16.8%'},{label:'风险门店',value:'86'}]},
  {id:'dealer-private-outlet',title:'经销商私设网点及导单报表',description:'识别跨市、距离超过30公里且持续发货的嫌疑私设网点和导单风险。',category:'渠道销售',icon:'网点',source:'经销商私设网点订单详情',frequency:'每周一',owner:'',enabled:true,hasAnalysis:true,filters:['开始日期','结束日期','经销商','风险等级'],columns:['经销商','嫌疑网点','授权城市','收货城市','距离公里','近6月金额','近2月发货','风险等级'],estimateRows:427,kpis:[{label:'嫌疑网点',value:'427'},{label:'涉及经销商',value:'183'},{label:'跨市网点',value:'216'},{label:'高风险',value:'58'}]},
  {id:'dealer-aftersale-transfer',title:'经销商售后转移监管报表',description:'匹配线下已发货订单与线上退换货再下单，校验地址、电话和物料一致性。',category:'渠道销售',icon:'售后',source:'线下订单与线上退换货订单',frequency:'每日 08:00',owner:'',enabled:true,hasAnalysis:true,filters:['开始日期','结束日期','经销商','匹配状态'],columns:['线下订单','线上订单','经销商','物料','收货地区','地址相似度','电话匹配','风险等级'],estimateRows:682,kpis:[{label:'匹配订单',value:'682'},{label:'涉及经销商',value:'204'},{label:'高度疑似',value:'76'},{label:'涉及金额',value:'286万'}]},
  {id:'product-margin',title:'产品及渠道毛利监管报表',description:'按五个业务口径分析商品和渠道毛利，识别负毛利、低毛利高销量、毛利骤降和跨渠道价差。',category:'渠道销售',icon:'毛利',source:'ls.商品毛利数据源',frequency:'每日 08:30',owner:'',enabled:true,hasAnalysis:true,filters:['统计月份','渠道','产品编码','风险类型'],columns:['产品编码','产品名称','渠道','销售数量','销售金额','毛利额','毛利率','风险等级'],estimateRows:18642,kpis:[{label:'分析商品',value:'18,642'},{label:'负毛利商品',value:'128'},{label:'低毛利高销量',value:'64'},{label:'跨渠道价差',value:'216'}]},
  {id:'travel-compliance',title:'全员差旅监管台账',description:'基于差旅合规跑批行程宽表，按申请单展示全员差旅台账，叠加酒店合住、挂单电竞等其他异常与履职异常，支持筛选导出，并可进入差旅合规监管看板。',category:'员工行为',icon:'差旅',source:'linsy_risk_travle_db 差旅合规 ADS',frequency:'每日跑批',owner:'',enabled:true,hasAnalysis:true,filters:['出差日期','申请单号','申请人','一级部门','合规类型','规则码','风险等级'],columns:['申请单号','申请人','一级部门','开始时间','结束时间','目的地','成员数','合规摘要','最高风险'],estimateRows:1200,kpis:[{label:'异常总数',value:'—'},{label:'高风险',value:'—'},{label:'涉及员工',value:'—'},{label:'涉及行程',value:'—'}]}
]
const records=ref<GenerateRecord[]>([])
const subscriptions=usePersistentSelection('linsy.report.subscriptions.v1')
const operationWorkspace=ref<ReportWorkspace|null>(null)
const migrationBatches=computed(()=>operationWorkspace.value?.batches||[])
const activeTab=ref('catalog'),keyword=ref(''),category=ref('all'),sortBy=ref('default'),recordKeyword=ref(''),recordStatus=ref('all'),querying=ref(false),analysisMode=ref(false),toast=ref('')
const query=reactive<Record<string,string>>({})
let toastTimer:number|undefined
const selectedReport=computed(()=>reports.find(item=>item.id===String(route.params.reportId||'')))
const subscribedReports=computed(()=>subscriptions.value.map(id=>getReport(id)).filter((item):item is ReportDefinition=>Boolean(item)))
const generatingCount=computed(()=>records.value.filter(item=>item.status==='generating').length)
const centerTabs=computed(()=>[{label:'报表目录',value:'catalog',count:reports.length},{label:'生成记录',value:'records',count:records.value.length},{label:'我的订阅',value:'subscriptions',count:subscriptions.value.length}])
const categories=computed(()=>[{label:'全部报表',value:'all',count:reports.length},...['供应链','人事考勤','渠道销售','员工行为'].map(value=>({label:value,value,count:reports.filter(item=>item.category===value).length}))])
const filteredReports=computed(()=>{let list=reports.filter(item=>(category.value==='all'||item.category===category.value)&&(!keyword.value||`${item.title}${item.description}${item.owner}${item.source}`.toLowerCase().includes(keyword.value.toLowerCase())));if(sortBy.value==='name')list=[...list].sort((a,b)=>a.title.localeCompare(b.title));return list})
const filteredRecords=computed(()=>records.value.filter(item=>(recordStatus.value==='all'||item.status===recordStatus.value)&&(!recordKeyword.value||`${item.name}${item.operator}`.includes(recordKeyword.value))))
const previewRows=ref<Array<Record<string,unknown>>>([])
const previewColumns=ref<string[]>([])
const previewTotal=ref(0)
const previewLive=ref(false)
const previewError=ref('')
const columnMenuOpen=ref(false)
const visibleColumns=ref<string[]>([])
const detailRow=ref<Record<string,unknown>|null>(null)
const previewSummary=computed(()=>previewError.value?previewError.value:previewRows.value.length?`共 ${previewTotal.value.toLocaleString()} 条，当前展示前 ${previewRows.value.length} 条${previewLive.value?'正式数据':'结果'}。`:'尚未查询。')
const analysisPeriod=ref<'6m'|'year'>('6m')
const analysisBars=[{label:'高风险',value:82,count:128,color:'#e05a61'},{label:'中风险',value:63,count:96,color:'#e5a041'},{label:'低风险',value:45,count:68,color:'#00586D'},{label:'待复核',value:28,count:42,color:'#1bb8a0'}]
const reportTrendOption = computed<EChartsCoreOption>(() => {
  const labels = analysisPeriod.value === 'year'
    ? ['1月', '2月', '3月', '4月', '5月', '6月', '7月', '8月', '9月', '10月', '11月', '12月']
    : ['6月', '7月', '8月', '9月', '10月', '11月']
  const values = analysisPeriod.value === 'year'
    ? [28, 34, 31, 46, 52, 48, 56, 62, 58, 74, 82, 76]
    : [48, 56, 62, 58, 74, 82]
  return {
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(15, 29, 34, 0.94)',
      borderColor: 'rgba(58, 239, 208, 0.25)',
      textStyle: { color: '#ffffff', fontSize: 12 },
    },
    grid: { left: 10, right: 14, top: 18, bottom: 8, containLabel: true },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: labels,
      axisLine: { lineStyle: { color: '#dce6e4' } },
      axisTick: { show: false },
      axisLabel: { color: '#5b6f75', fontSize: 12 },
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: '#edf3f2', type: 'dashed' } },
      axisLabel: { color: '#7a8e94', fontSize: 12 },
    },
    series: [
      {
        name: '风险预警数',
        type: 'line',
        smooth: true,
        symbolSize: 7,
        itemStyle: { color: '#00586D' },
        lineStyle: { width: 3, color: '#00a98f' },
        areaStyle: {
          color: {
            type: 'linear',
            x: 0, y: 0, x2: 0, y2: 1,
            colorStops: [
              { offset: 0, color: 'rgba(58, 239, 208, 0.32)' },
              { offset: 1, color: 'rgba(58, 239, 208, 0.02)' },
            ],
          },
        },
        data: values,
      },
    ],
  }
})
const reportBarOption = computed<EChartsCoreOption>(() => ({
  tooltip: {
    trigger: 'axis',
    axisPointer: { type: 'shadow' },
    backgroundColor: 'rgba(15, 29, 34, 0.94)',
    borderColor: 'rgba(58, 239, 208, 0.25)',
    textStyle: { color: '#ffffff', fontSize: 12 },
  },
  grid: { left: 8, right: 24, top: 14, bottom: 8, containLabel: true },
  xAxis: {
    type: 'value',
    splitLine: { lineStyle: { color: '#edf3f2', type: 'dashed' } },
    axisLabel: { color: '#7a8e94', fontSize: 12 },
  },
  yAxis: {
    type: 'category',
    inverse: true,
    data: analysisBars.map(item => item.label),
    axisLine: { show: false },
    axisTick: { show: false },
    axisLabel: { color: '#3b4e54', fontSize: 12, fontWeight: 500 },
  },
  series: [
    {
      name: '记录数',
      type: 'bar',
      barMaxWidth: 18,
      label: { show: true, position: 'right', color: '#0f1d22', fontSize: 12, fontWeight: 600 },
      data: analysisBars.map(item => ({
        value: item.count,
        itemStyle: { color: item.color, borderRadius: [0, 6, 6, 0] },
      })),
    },
  ],
}))

watch(()=>route.params.reportId,()=>{analysisMode.value=false;resetQuery()},{immediate:true})
function getReport(id:string){return reports.find(item=>item.id===id)}
function categoryClass(value:string){return value==='供应链'?'supply':value==='人事考勤'?'hr':value==='员工行为'?'behavior':'channel'}
function openReport(id:string){router.push(`/reports/${id}`)}
function backToCatalog(){router.push('/reports')}
async function toggleSubscription(id:string){const enabled=!subscriptions.value.includes(id);subscriptions.value=enabled?[...subscriptions.value,id]:subscriptions.value.filter(item=>item!==id);try{await reportToolOperationsRepository.subscribeReport(id,enabled);notify(enabled?'报表订阅已启用':'报表订阅已取消')}catch{subscriptions.value=enabled?subscriptions.value.filter(item=>item!==id):[...subscriptions.value,id]}}
function resetQuery(){Object.keys(query).forEach(key=>delete query[key]);selectedReport.value?.filters.forEach(field=>query[field]='')}
function filterOptions(field:string){if(field.includes('部门'))return ['审计监察部','财经中心','产品中心','渠道运营中心'];if(field.includes('渠道'))return ['国内经销','线上平台','线下门店','海外经销'];if(field.includes('状态'))return ['正常','异常','待复核'];return []}
function toggleColumn(column:string){visibleColumns.value=visibleColumns.value.includes(column)?visibleColumns.value.filter(item=>item!==column):[...visibleColumns.value,column]}
async function runQuery(){
  if(!selectedReport.value)return
  querying.value=true
  previewError.value=''
  detailRow.value=null
  try{
    const response=await reportToolOperationsRepository.runReport(selectedReport.value.id,{...query})
    const data=response.data
    previewLive.value=Boolean(data.sourceLive)
    previewTotal.value=Number(data.rowCount||0)
    previewColumns.value=(data.columns&&data.columns.length?data.columns:selectedReport.value.columns)
    visibleColumns.value=[...previewColumns.value]
    previewRows.value=Array.isArray(data.previewRows)?data.previewRows:[]
    if(!previewLive.value){
      previewRows.value=[]
      previewError.value=data.sourceUnavailableReason==='unsupported'?'当前报表尚未接入正式数据源，不能展示查询结果。':'正式数据源暂不可用，本次没有展示样例数据。'
    }else if(!previewRows.value.length){
      previewError.value='当前条件没有查询到记录。'
    }else{
      notify(`已查询到 ${previewTotal.value.toLocaleString()} 条`)
    }
  }catch(e:any){
    previewRows.value=[]
    previewError.value=e?.response?.data?.message||e?.message||'查询失败，请稍后重试'
  }finally{querying.value=false}
}
async function createExport(){if(!selectedReport.value)return;const response=await reportToolOperationsRepository.exportReport(selectedReport.value.id,{...query});records.value.unshift(mapTask(response.data.task));notify('已创建异步导出任务，完成后可在生成记录下载正式结果')}
async function rerun(record:GenerateRecord){const response=await reportToolOperationsRepository.reportTaskAction(record.id,'retry');Object.assign(record,mapTask(response.data.task));notify('已重新提交生成任务')}
async function cancelRun(record:GenerateRecord){const response=await reportToolOperationsRepository.reportTaskAction(record.id,'cancel');Object.assign(record,mapTask(response.data.task));notify(response.data.persisted?'任务已取消':'任务已取消（样例预览）')}
async function downloadResult(record:GenerateRecord){
  try{
    const blob=await reportToolOperationsRepository.downloadReportResult(record.id) as unknown as Blob
    const url=URL.createObjectURL(blob)
    const link=document.createElement('a')
    link.href=url
    link.download=record.resultFileName||`${record.id}.xlsx`
    link.click()
    URL.revokeObjectURL(url)
    notify(`${record.name} 已开始下载`)
  }catch(e:any){notify(e?.message||'结果下载失败')}
}
async function refreshRecords(){
  try{
    const response=await reportToolOperationsRepository.reports()
    operationWorkspace.value=response.data
    records.value=response.data.runs.map(mapTask)
    notify('生成记录已刷新')
  }catch{notify('刷新失败，请稍后重试')}
}
function recordStatusLabel(status:string){return status==='success'?'生成成功':status==='generating'?'生成中':status==='cancelled'?'已取消':'生成失败'}
function valueTone(value:string){return value.includes('高')||value.includes('异常')?'danger':value.includes('中')||value.includes('待')?'warning':'success'}
function notify(message: string) { notifyMessage(message) }
function mapTask(task:OperationTask):GenerateRecord{return{id:task.code,name:task.name,condition:Object.values(task.filters||{}).join(' · ')||'当前查询条件',progress:task.progress,status:task.status==='completed'?'success':task.status==='cancelled'?'cancelled':task.status==='failed'?'failed':'generating',createdAt:task.requestedAt||task.createdAt||'刚刚',expiresAt:task.retentionUntil||'—',operator:task.operator,resultReady:Boolean(task.resultReady),resultFileName:task.resultFileName||''}}
watch(selectedReport,()=>{previewRows.value=[];previewColumns.value=selectedReport.value?.columns||[];visibleColumns.value=[...previewColumns.value];previewTotal.value=0;previewError.value='';detailRow.value=null;columnMenuOpen.value=false})
onMounted(async()=>{try{const response=await reportToolOperationsRepository.reports();operationWorkspace.value=response.data;if(!subscriptions.value.length)subscriptions.value=[...response.data.subscriptions];records.value=response.data.runs.map(mapTask)}catch{records.value=[];notify('生成记录暂时无法加载')}})
</script>

<style scoped>
.migration-strip{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-bottom:14px}.migration-strip article{padding:14px 15px;border:1px solid var(--color-border);border-radius:13px;background:white;box-shadow:var(--shadow-card)}.migration-strip article>div:first-child{display:grid;grid-template-columns:auto 1fr auto;align-items:center;gap:8px}.migration-strip span{color:var(--linsy-vitality-strong);font-size: 12px;font-weight:800}.migration-strip strong{font-size:13px}.migration-strip small,.migration-strip em{color:var(--color-text-tertiary);font-size: 12px;font-style:normal}.batch-progress{height:5px;margin:11px 0 7px;overflow:hidden;border-radius:9px;background:#eaf0ef}.batch-progress i{display:block;height:100%;border-radius:9px;background:linear-gradient(90deg,var(--linsy-immersive),var(--linsy-vitality))}
.report-page{max-width:1800px;margin:0 auto;padding:28px 30px 48px;color:var(--color-text)}button,input,select{font:inherit}.page-intro{display:flex;align-items:flex-end;justify-content:space-between;gap:22px;margin-bottom:20px}.page-intro p{margin:0 0 6px;color:var(--linsy-vitality-strong);font-size:12px;font-weight:800;letter-spacing:.16em}.page-intro h1{margin:0;color:var(--linsy-immersive-deep);font-size:34px;letter-spacing:-.04em}.page-intro>div>span{display:block;max-width:850px;margin-top:7px;color:var(--color-text-secondary);font-size:15px;line-height:1.7}.intro-actions{display:flex;gap:8px}.intro-actions button,.runner-actions button{height:40px;padding:0 14px;border:1px solid var(--color-border);border-radius:10px;color:var(--linsy-immersive);background:white;cursor:pointer}.intro-actions .primary,.runner-actions .primary{border-color:var(--linsy-immersive);color:white;background:var(--linsy-immersive)}.intro-actions b{margin-left:5px;padding:2px 6px;border-radius:6px;color:white;font-size: 12px;background:#e26c6c}.summary-grid{display:grid;grid-template-columns:1.3fr repeat(4,1fr);gap:13px;margin-bottom:15px}.summary-grid article{min-height:108px;padding:17px 18px;border:1px solid rgba(0,88,109,.06);border-radius:16px;background:white;box-shadow:var(--shadow-card)}.summary-grid span,.summary-grid strong,.summary-grid small{display:block}.summary-grid span{color:var(--color-text-secondary);font-size:12px}.summary-grid strong{margin:6px 0 4px;font-size:27px}.summary-grid small{color:var(--color-text-tertiary);font-size:12px}.summary-main{display:flex;align-items:center;justify-content:space-between;color:white!important;background:linear-gradient(135deg,#00495b,#006c79)!important}.summary-main span,.summary-main small{color:rgba(255,255,255,.65)!important}.summary-main strong{font-size:32px}.mini-ring{width:70px;height:70px;display:grid;place-content:center;border-radius:50%;text-align:center;background:radial-gradient(circle at center,#00586d 0 57%,transparent 59%),conic-gradient(#3aefd0 360deg,rgba(255,255,255,.15) 0)}.mini-ring b{font-size:15px}.mini-ring small{font-size: 12px!important}.center-tabs{display:flex;gap:5px;margin-bottom:14px;padding:5px;border:1px solid var(--color-border);border-radius:12px;background:rgba(255,255,255,.82);width:max-content}.center-tabs button{padding:8px 13px;border:0;border-radius:8px;color:var(--color-text-secondary);background:transparent;cursor:pointer}.center-tabs button.active{color:var(--linsy-immersive);font-weight:700;background:var(--linsy-vitality-soft)}.center-tabs b{margin-left:5px;font-size: 12px}.featured-report{display:grid;grid-template-columns:1fr 260px;gap:30px;margin-bottom:14px;padding:24px 28px;border-radius:17px;color:white;background:linear-gradient(120deg,#004555,#006979 65%,#058b87);box-shadow:var(--shadow-card)}.featured-report>div>span{color:var(--linsy-vitality);font-size:12px;font-weight:800;letter-spacing:.12em}.featured-report h2{margin:7px 0;font-size:24px}.featured-report p{max-width:850px;margin:0;color:rgba(255,255,255,.7);font-size:12px;line-height:1.7}.featured-report>div>div{display:flex;gap:7px;margin:13px 0}.featured-report em{padding:4px 8px;border:1px solid rgba(255,255,255,.13);border-radius:7px;font-size: 12px;font-style:normal;background:rgba(255,255,255,.06)}.featured-report button{padding:9px 14px;border:0;border-radius:9px;color:#004d5d;font-weight:700;background:var(--linsy-vitality);cursor:pointer}.featured-report aside{align-self:center;padding:18px;border:1px solid rgba(255,255,255,.12);border-radius:13px;background:rgba(255,255,255,.06)}.featured-report aside span,.featured-report aside strong{display:block}.featured-report aside span{color:rgba(255,255,255,.65);font-size:12px}.featured-report aside strong{margin:6px 0;font-size:30px}.featured-report aside>div{height:5px;border-radius:99px;background:rgba(255,255,255,.13)}.featured-report aside i{display:block;height:100%;border-radius:99px;background:var(--linsy-vitality)}.featured-report aside p{margin-top:6px;font-size: 12px}.catalog-card,.records-panel,.subscriptions-panel,.query-panel,.preview-panel,.analysis-panel{border:1px solid var(--color-border);border-radius:17px;background:white;box-shadow:var(--shadow-card)}.catalog-tools{display:flex;align-items:center;gap:10px;padding:15px 17px;border-bottom:1px solid var(--color-border)}.catalog-tools>label,.record-filters label{display:flex;align-items:center;gap:6px;width:320px;padding:8px 10px;border:1px solid var(--color-border);border-radius:9px;color:var(--color-text-tertiary)}.catalog-tools input,.record-filters input{width:100%;border:0;outline:0}.catalog-tools>div{display:flex;gap:5px}.catalog-tools>div button,.record-filters>button{padding:7px 9px;border:0;border-radius:8px;color:var(--color-text-secondary);font-size:12px;background:#f2f6f5;cursor:pointer}.catalog-tools>div button.active,.record-filters>button.active{color:var(--linsy-immersive);background:var(--linsy-vitality-soft)}.catalog-tools b{margin-left:4px}.catalog-tools select{margin-left:auto;padding:8px;border:1px solid var(--color-border);border-radius:8px;outline:0}.report-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;padding:14px}.report-card{display:flex;min-height:265px;flex-direction:column;padding:17px;border:1px solid var(--color-border);border-top:3px solid #49cdb5;border-radius:13px;background:white;transition:var(--motion)}.report-card:hover{transform:translateY(-2px);box-shadow:0 12px 28px rgba(0,70,80,.09)}.report-card.hr{border-top-color:#8a7fd1}.report-card.channel{border-top-color:#edb34c}.report-card.behavior{border-top-color:#3aefd0}.report-card>header{display:flex;align-items:flex-start;justify-content:space-between}.report-icon{width:44px;height:44px;display:grid;place-items:center;border-radius:12px;color:var(--linsy-immersive);font-size:12px;font-weight:800;background:var(--linsy-vitality-soft)}.report-card.hr .report-icon{color:#695eae;background:#eeeafd}.report-card.channel .report-icon{color:#a46a08;background:#fff1ce}.report-card.behavior .report-icon{color:#0b7a6c;background:rgba(58,239,208,.16)}.report-card>header>div:last-child{display:flex;gap:5px}.report-card>header em,.report-card>header span{padding:3px 6px;border-radius:6px;font-size: 12px;font-style:normal;background:#f1f5f4}.report-card>header span{color:#685bb0;background:#eeeafd}.report-card h3{margin:13px 0 7px;font-size:15px}.report-card>p{display:-webkit-box;overflow:hidden;margin:0;color:var(--color-text-secondary);font-size:12px;line-height:1.6;-webkit-line-clamp:3;-webkit-box-orient:vertical}.report-meta{display:grid;grid-template-columns:55px 1fr;gap:4px;margin-top:12px;padding:9px;border-radius:8px;background:#f7faf9}.report-meta span{color:var(--color-text-tertiary);font-size: 12px}.report-meta strong{font-size: 12px}.report-card footer{display:flex;align-items:center;justify-content:space-between;margin-top:auto;padding-top:12px}.report-card footer span{color:var(--color-text-tertiary);font-size: 12px}.report-card footer button{border:0;color:var(--linsy-immersive);font-size:12px;font-weight:700;background:transparent;cursor:pointer}.empty{padding:50px;text-align:center;color:var(--color-text-tertiary)}.records-panel,.subscriptions-panel{padding:18px}.records-panel>header,.subscriptions-panel>header,.query-panel>header,.preview-panel>header,.analysis-title{display:flex;align-items:flex-start;justify-content:space-between;gap:15px}.records-panel h2,.subscriptions-panel h2,.query-panel h2,.preview-panel h2,.analysis-title h2{margin:0;font-size:18px}.records-panel header p,.subscriptions-panel header p,.query-panel header p,.preview-panel header p,.analysis-title p{margin:4px 0 0;color:var(--color-text-tertiary);font-size:12px}.records-panel>header button,.subscriptions-panel>header button,.query-panel>header button,.preview-panel>header button{padding:8px 11px;border:1px solid var(--color-border);border-radius:8px;color:var(--linsy-immersive);background:white;cursor:pointer}.record-filters{display:flex;align-items:center;gap:6px;margin:15px 0}.record-table-wrap,.preview-table-wrap{overflow-x:auto;border:1px solid var(--color-border);border-radius:11px}.record-table-wrap table,.preview-table-wrap table{width:100%;min-width:1050px;border-collapse:collapse}.record-table-wrap th,.record-table-wrap td,.preview-table-wrap th,.preview-table-wrap td{padding:11px 12px;border-bottom:1px solid #edf1f0;text-align:left;font-size:12px}.record-table-wrap th,.preview-table-wrap th{color:var(--color-text-secondary);background:#f7faf9}.record-progress{display:flex;align-items:center;gap:6px}.record-progress>div{width:70px;height:5px;overflow:hidden;border-radius:99px;background:#e6eeee}.record-progress i{display:block;height:100%;background:var(--linsy-vitality-strong)}.record-table-wrap td>em,.preview-table-wrap td>em{padding:3px 6px;border-radius:6px;font-size: 12px;font-style:normal}.record-table-wrap em.success,.preview-table-wrap em.success{color:#147966;background:#ddf7f0}.record-table-wrap em.generating,.preview-table-wrap em.warning{color:#a76a08;background:#fff0c8}.record-table-wrap em.failed,.preview-table-wrap em.danger{color:#bd5555;background:#ffe3e3}.record-table-wrap td button,.preview-table-wrap td button{border:0;color:var(--linsy-immersive);font-size: 12px;background:transparent;cursor:pointer}.subscription-grid{display:grid;gap:10px;margin-top:15px}.subscription-grid article{display:grid;grid-template-columns:44px 1fr auto;align-items:center;gap:12px;padding:14px;border:1px solid var(--color-border);border-radius:11px}.subscription-grid strong,.subscription-grid span{display:block}.subscription-grid strong{font-size:12px}.subscription-grid span,.subscription-grid p{margin:4px 0 0;color:var(--color-text-tertiary);font-size: 12px}.subscription-grid button{border:0;color:#c05c5c;background:transparent;cursor:pointer}.runner-head{display:grid;grid-template-columns:auto 1fr auto;align-items:start;gap:18px;margin-bottom:15px}.runner-head>button{padding:8px 10px;border:1px solid var(--color-border);border-radius:9px;color:var(--linsy-immersive);background:white;cursor:pointer}.runner-head>div>span{color:var(--linsy-vitality-strong);font-size: 12px;font-weight:800;letter-spacing:.12em}.runner-head h1{margin:5px 0;font-size:27px}.runner-head p{max-width:850px;margin:0;color:var(--color-text-secondary);font-size: 12px;line-height:1.6}.runner-actions{display:flex;gap:7px}.runner-actions button.subscribed{color:#087866;background:var(--linsy-vitality-soft)}.report-info-strip{display:grid;grid-template-columns:repeat(4,1fr);margin-bottom:14px;border:1px solid var(--color-border);border-radius:13px;background:white}.report-info-strip span{padding:12px 15px;border-right:1px solid var(--color-border)}.report-info-strip span:last-child{border:0}.report-info-strip em,.report-info-strip strong{display:block;font-style:normal}.report-info-strip em{color:var(--color-text-tertiary);font-size: 12px}.report-info-strip strong{margin-top:4px;font-size:12px}.query-panel{margin-bottom:14px;padding:16px}.query-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:11px;margin:15px 0}.query-grid label>span{display:block;margin-bottom:5px;color:var(--color-text-secondary);font-size: 12px}.query-grid input,.query-grid select{width:100%;padding:9px;border:1px solid var(--color-border);border-radius:8px;outline:0;background:#fbfdfc}.query-panel>footer{display:flex;align-items:center;justify-content:flex-end;gap:12px}.query-panel>footer span{color:var(--color-text-tertiary);font-size: 12px}.query-panel>footer button{padding:9px 18px;border:0;border-radius:8px;color:white;background:var(--linsy-immersive);cursor:pointer}.preview-panel,.analysis-panel{padding:17px}.preview-panel>header>div:last-child{display:flex;gap:6px}.analysis-title select{padding:7px;border:1px solid var(--color-border);border-radius:8px}.kpi-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:15px 0}.kpi-grid article{padding:14px;border-radius:11px;background:#f4f8f7}.kpi-grid span,.kpi-grid strong,.kpi-grid small{display:block}.kpi-grid span{color:var(--color-text-secondary);font-size: 12px}.kpi-grid strong{margin:5px 0;font-size:22px}.kpi-grid small{color:#d16060;font-size: 12px}.kpi-grid small.down{color:#16836f}.chart-grid{display:grid;grid-template-columns:1.4fr .6fr;gap:12px}.chart-grid article{padding:14px;border:1px solid var(--color-border);border-radius:11px}.chart-grid header{display:flex;align-items:center;justify-content:space-between}.chart-grid h3{margin:0;font-size:13px}.chart-grid header span{color:var(--color-text-tertiary);font-size: 12px}.line-chart svg{width:100%;height:190px;margin-top:8px}.line-chart>div{display:flex;justify-content:space-between;color:var(--color-text-tertiary);font-size: 12px}.bar-chart{display:grid;gap:15px;margin-top:24px}.bar-chart>div{display:grid;grid-template-columns:55px 1fr 25px;align-items:center;gap:8px;font-size: 12px}.bar-chart>div>div{height:7px;border-radius:99px;background:#edf2f1}.bar-chart i{display:block;height:100%;border-radius:99px;background:linear-gradient(90deg,var(--linsy-immersive),var(--linsy-vitality-strong))}.page-toast{position:fixed;z-index:400;right:28px;bottom:28px;display:flex;align-items:center;gap:7px;padding:13px 16px;border-radius:11px;color:white;font-size:13px;background:var(--linsy-immersive-deep);box-shadow:var(--shadow-float)}.toast-enter-active,.toast-leave-active{transition:var(--motion)}.toast-enter-from,.toast-leave-to{opacity:0;transform:translateY(10px)}
.center-tabs{margin:0 0 12px}.featured-report{margin-bottom:12px;padding-top:21px;padding-bottom:21px}
.quick-access{margin-bottom:14px;padding:20px;border:1px solid rgba(0,88,109,.1);border-radius:17px;background:linear-gradient(135deg,rgba(0,88,109,.045),rgba(58,239,208,.08));box-shadow:var(--shadow-card)}.quick-access>header{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;margin-bottom:14px}.quick-access>header span{color:var(--linsy-vitality-strong);font-size: 12px;font-weight:800;letter-spacing:.14em}.quick-access>header h2{margin:4px 0 3px;color:var(--linsy-immersive-deep);font-size:19px}.quick-access>header p{margin:0;color:var(--color-text-tertiary);font-size:12px}.quick-access>header>strong{padding:6px 9px;border-radius:8px;color:var(--linsy-immersive);font-size: 12px;background:white}.quick-report-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.quick-report-grid article{display:grid;grid-template-columns:44px 1fr;gap:12px;min-height:150px;padding:16px;border:1px solid rgba(255,255,255,.18);border-radius:14px;color:white;background:linear-gradient(125deg,#004957,#007778 72%,#04a58f)}.quick-report-grid article.hr{background:linear-gradient(125deg,#4e4679,#7168a5 72%,#8a7fd1)}.quick-report-grid article.channel{background:linear-gradient(125deg,#79540e,#a97613 72%,#c69432)}.quick-report-grid article.behavior{background:linear-gradient(125deg,#004957,#0b7a6c 72%,#3aefd0)}.quick-report-grid article>.report-icon{color:white;background:rgba(255,255,255,.14)}.quick-report-grid article span{font-size: 12px;color:rgba(255,255,255,.66)}.quick-report-grid h3{margin:5px 0 6px;font-size:16px}.quick-report-grid p{display:-webkit-box;overflow:hidden;margin:0;color:rgba(255,255,255,.72);font-size: 12px;line-height:1.6;-webkit-line-clamp:2;-webkit-box-orient:vertical}.quick-actions{grid-column:2;display:flex;justify-content:flex-end;gap:7px;align-self:end}.quick-actions button{padding:7px 10px;border:0;border-radius:8px;color:#004d5d;font-size: 12px;font-weight:700;background:var(--linsy-vitality);cursor:pointer}.quick-actions button.remove{border:1px solid rgba(255,255,255,.2);color:white;background:rgba(255,255,255,.08)}.quick-empty{display:flex;min-height:112px;align-items:center;justify-content:center;flex-direction:column;border:1px dashed rgba(0,88,109,.2);border-radius:13px;color:var(--color-text-tertiary);background:rgba(255,255,255,.58)}.quick-empty div{color:var(--linsy-vitality-strong);font-size:25px}.quick-empty strong{margin:3px 0 4px;color:var(--linsy-immersive);font-size:13px}.quick-empty span{font-size: 12px}.report-card footer>.card-actions{display:flex;align-items:center;gap:8px}.report-card footer .card-actions button:first-child{padding:5px 8px;border-radius:7px;color:var(--color-text-secondary);background:#f1f5f4}.report-card footer .card-actions button:first-child.subscribed{color:#087866;background:var(--linsy-vitality-soft)}
@media(max-width:1250px){.report-grid{grid-template-columns:repeat(2,1fr)}.catalog-tools{align-items:stretch;flex-wrap:wrap}.query-grid{grid-template-columns:repeat(2,1fr)}.runner-head{grid-template-columns:auto 1fr}.runner-actions{grid-column:2}.chart-grid{grid-template-columns:1fr}}
.preview-empty{margin:0;padding:28px 18px;color:var(--color-text-secondary);font-size:13px}.column-menu{display:flex;flex-wrap:wrap;gap:10px 16px;margin:0 0 12px;padding:12px;border:1px solid var(--color-border);border-radius:10px;background:white}.column-menu label{display:flex;align-items:center;gap:6px;font-size:13px}.preview-detail{margin-top:12px;padding:14px 16px;border:1px solid var(--color-border);border-radius:12px;background:white}.preview-detail header{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px}.preview-detail dl{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px 16px;margin:0}.preview-detail dt{color:var(--color-text-secondary);font-size:12px}.preview-detail dd{margin:3px 0 0;font-size:13px}
@media(max-width:800px){.report-page{padding:20px 16px 36px}.page-intro{align-items:flex-start;flex-direction:column}.intro-actions{width:100%}.intro-actions button{flex:1}.featured-report{grid-template-columns:1fr}.featured-report aside{display:none}.quick-report-grid{grid-template-columns:1fr}.quick-access>header{flex-direction:column}.report-grid{grid-template-columns:1fr}.catalog-tools>label{width:100%}.catalog-tools>div{overflow-x:auto}.catalog-tools>div button{white-space:nowrap}.runner-head{grid-template-columns:1fr}.runner-actions{grid-column:auto;flex-wrap:wrap}.report-info-strip{grid-template-columns:repeat(2,1fr)}.query-grid{grid-template-columns:1fr}.kpi-grid{grid-template-columns:repeat(2,1fr)}}
</style>
