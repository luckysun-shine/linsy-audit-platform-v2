<template>
  <section class="detail-ledger-section" :class="activeModule">
    <header class="detail-intro">
      <div><p>WORK DETAIL REGISTER</p><h2>工作明细填报</h2><span>汇总矩阵下方保留原 Excel 的明细结构。可下载当前模块模板，或直接上传《审计监察部管理台账》整本工作簿导入。</span></div>
      <div class="detail-actions">
        <button type="button" :disabled="busy" @click="downloadTemplate">下载模板</button>
        <div class="detail-count"><strong>{{ currentRows.length }}</strong><span>{{ activeConfig.countLabel }}</span></div>
      </div>
    </header>
    <input ref="fileInput" class="file-input" type="file" accept=".xlsx" @change="onImportFile" />

    <div class="module-switch" role="tablist" aria-label="工作明细模块">
      <button v-for="item in moduleTabs" :key="item.value" type="button" :class="{ active: activeModule === item.value }" @click="switchModule(item.value)">
        {{ item.label }}<span>{{ moduleCount(item.value) }}</span>
      </button>
      <p>{{ activeConfig.sourceHint }}<template v-if="isMonthlyModule"> · 当前期间：{{ periodLabel }}</template></p>
    </div>

    <SmartLedger
      :key="`${activeModule}-${isMonthlyModule ? currentPeriod : 'all'}`"
      :title="activeConfig.title"
      :subtitle="activeConfig.subtitle"
      :rows="currentRows"
      :columns="activeConfig.columns"
      :views="activeConfig.views"
      :loading="loading"
      :search-placeholder="activeConfig.searchPlaceholder"
      :page-size="8"
      custom-export
      @create="openCreate"
      @open="openRecord"
      @update="updateCell"
      @refresh="loadRecords"
      @import="triggerImport"
      @export="exportExcel"
    />

    <RecordDrawer
      :open="drawerOpen"
      :title="selectedRecord?.id ? `编辑${activeConfig.recordName}` : `新建${activeConfig.recordName}`"
      eyebrow="WORK DETAIL RECORD"
      :description="selectedRecord?.id ? `记录编号：${selectedRecord.code || selectedRecord.id}` : isMonthlyModule ? `${periodLabel} · ${activeConfig.subtitle}` : activeConfig.subtitle"
      :fields="activeConfig.fields"
      :record="selectedRecord"
      submit-text="保存明细"
      :saving="savingRecord"
      @close="drawerOpen = false"
      @save="saveRecord"
    />
  </section>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch, onMounted } from 'vue'
import SmartLedger from '@/components/ledger/SmartLedger.vue'
import RecordDrawer, { type DrawerField } from '@/components/ledger/RecordDrawer.vue'
import type { LedgerColumn, LedgerRow, LedgerView } from '@/types/ledger'
import { managementRepository, type WorkDetail } from '@/api/management'
import { notifyError, notifySuccess } from '@/utils/feedback'

type DetailModule = 'monitor' | 'monitorRecovery' | 'audit' | 'digital' | 'riskEvent' | 'policy'
interface DetailConfig {
  title: string; subtitle: string; sourceHint: string; countLabel: string; recordName: string; searchPlaceholder: string
  columns: LedgerColumn[]; fields: DrawerField[]; views: LedgerView[]
}
const props = defineProps<{ activeYear: string; activeMonth: number }>()

const yesNo = ['是','否'].map(value => ({ label: value, value }))
const recoveryStatus = ['未追回','已部分追回','已全部追回','无需挽损'].map(value => ({ label: value, value }))
const completionStatus = [
  { label: '待处理', value: 'pending', tone: 'info' as const },
  { label: '调查中', value: 'processing', tone: 'warning' as const },
  { label: '完成调查', value: 'completed', tone: 'success' as const },
  { label: '已关闭', value: 'closed', tone: 'neutral' as const }
]
const moneyType = ['直接挽损','降本挽损'].map(value => ({ label: value, value }))
const riskEventStatus = [
  { label: '持续跟进', value: '持续跟进', tone: 'warning' as const },
  { label: '闭环关闭', value: '闭环关闭', tone: 'success' as const }
]
const policyAction = ['新增','修订','废止'].map(value => ({ label: value, value }))
const policyResult = [
  { label: '审核中', value: '审核中', tone: 'warning' as const },
  { label: '已发布', value: '已发布', tone: 'success' as const },
  { label: '已废止', value: '已废止', tone: 'neutral' as const }
]

const configs: Record<DetailModule, DetailConfig> = {
  monitor: {
    title: '监察工作明细清单', recordName: '监察工作明细', countLabel: '监察明细',
    subtitle: '对应原表“案件明细清单”，完整记录案件属性、挽损、交付与负责人信息。',
    sourceHint: '字段来源：1-监察工作台账 · 表2 案件明细清单', searchPlaceholder: '搜索案件编码、工作内容、负责人或涉及对象',
    views: [{ label: '全部明细', value: 'all' }, { label: '待处理', value: 'pending' }, { label: '调查中', value: 'processing' }, { label: '完成调查', value: 'completed' }],
    columns: [
      { key:'month',label:'月份',width:95 }, { key:'sequence',label:'序号',type:'number',width:70,sortable:true }, { key:'projectNature',label:'项目属性',width:105,editable:true },
      { key:'code',label:'案件编码',width:120,sortable:true }, { key:'workContent',label:'工作内容',minWidth:320,editable:true,wrap:true },
      { key:'needRecovery',label:'是否需要挽损',width:120,editable:true,options:yesNo }, { key:'pendingRecovery',label:'待挽损金额',type:'money',width:125,editable:true },
      { key:'recoveryStatus',label:'追回状态',width:120,editable:true,options:recoveryStatus }, { key:'recoveredAmount',label:'已追回金额',type:'money',width:125,editable:true },
      { key:'waivedAmount',label:'审批放弃金额',type:'money',width:130,editable:true }, { key:'caseType',label:'案件类型',width:100,editable:true },
      { key:'deliverable',label:'交付内容',width:110,editable:true }, { key:'owner',label:'负责人员',type:'person',width:105,editable:true }, { key:'assistants',label:'协助人员',width:120,editable:true },
      { key:'acceptedDate',label:'受理时间',type:'date',width:120,editable:true }, { key:'status',label:'完成状态',type:'status',width:110,editable:true,options:completionStatus },
      { key:'involvedParty',label:'涉及商/员工',width:120,editable:true }, { key:'caseNature',label:'案件属性',width:120,editable:true }, { key:'notes',label:'备注',minWidth:220,editable:true,wrap:true }
    ],
    fields: [
      {key:'month',label:'归属月份',type:'month',required:true,readonly:true},{key:'sequence',label:'序号',type:'number'},{key:'projectNature',label:'项目属性',required:true},{key:'code',label:'案件编码',required:true},
      {key:'workContent',label:'工作内容',required:true,wide:true,multiline:true},{key:'needRecovery',label:'是否需要挽损',options:yesNo},{key:'pendingRecovery',label:'待挽损金额',type:'number'},
      {key:'recoveryStatus',label:'追回状态',options:recoveryStatus},{key:'recoveredAmount',label:'已追回金额',type:'number'},{key:'waivedAmount',label:'审批放弃金额',type:'number'},
      {key:'caseType',label:'案件类型'},{key:'deliverable',label:'交付内容'},{key:'owner',label:'负责人员',required:true},{key:'assistants',label:'协助人员'},
      {key:'acceptedDate',label:'受理时间',type:'date'},{key:'status',label:'完成状态',options:completionStatus},{key:'involvedParty',label:'涉及商/员工'},{key:'caseNature',label:'案件属性'},
      {key:'notes',label:'备注',wide:true,multiline:true}
    ]
  },
  monitorRecovery: {
    title: '监察月度挽损清单', recordName: '监察挽损明细', countLabel: '挽损明细',
    subtitle: '对应原表“月度挽损清单”，登记事业部、处罚金额、审批放弃金额和实际挽回损失。',
    sourceHint: '字段来源：1-监察工作台账 · 表3 月度挽损清单', searchPlaceholder: '搜索工作内容、事业部、负责人或涉及对象',
    views: [{ label: '全部明细', value: 'all' }, { label: '待处理', value: 'pending' }, { label: '调查中', value: 'processing' }, { label: '完成调查', value: 'completed' }],
    columns: [
      {key:'month',label:'月份',width:95,sortable:true},{key:'sequence',label:'序号',type:'number',width:70,sortable:true},
      {key:'projectNature',label:'项目属性',width:105,editable:true},{key:'workContent',label:'工作内容',minWidth:320,editable:true,wrap:true},
      {key:'department',label:'事业部',minWidth:150,editable:true,wrap:true},{key:'caseType',label:'案件类型',width:100,editable:true},
      {key:'deliverable',label:'交付内容',width:110,editable:true},{key:'owner',label:'负责人员',type:'person',width:105,editable:true},
      {key:'assistants',label:'协助人员',width:120,editable:true},{key:'acceptedDate',label:'受理时间',type:'date',width:120,editable:true},
      {key:'status',label:'完成状态',type:'status',width:110,editable:true,options:completionStatus},
      {key:'involvedParty',label:'涉及商/员工',width:130,editable:true},
      {key:'recoveryAmount',label:'挽损金额',type:'money',width:125,sortable:true,editable:true},
      {key:'penaltyAmount',label:'处罚金额',type:'money',width:125,sortable:true,editable:true},
      {key:'waivedAmount',label:'审批放弃金额',type:'money',width:130,editable:true},
      {key:'actualRecoveryAmount',label:'实际挽回损失金额',type:'money',width:150,sortable:true,editable:true}
    ],
    fields: [
      {key:'month',label:'归属月份',type:'month',required:true,readonly:true},{key:'sequence',label:'序号',type:'number'},
      {key:'projectNature',label:'项目属性',required:true},{key:'workContent',label:'工作内容',required:true,wide:true,multiline:true},
      {key:'department',label:'事业部',required:true},{key:'caseType',label:'案件类型'},{key:'deliverable',label:'交付内容'},
      {key:'owner',label:'负责人员',required:true},{key:'assistants',label:'协助人员'},{key:'acceptedDate',label:'受理时间',type:'date'},
      {key:'status',label:'完成状态',options:completionStatus},{key:'involvedParty',label:'涉及商/员工'},
      {key:'recoveryAmount',label:'挽损金额',type:'number'},{key:'penaltyAmount',label:'处罚金额',type:'number'},
      {key:'waivedAmount',label:'审批放弃金额',type:'number'},{key:'actualRecoveryAmount',label:'实际挽回损失金额',type:'number'}
    ]
  },
  audit: {
    title: '审计月度挽损明细', recordName: '审计月度明细', countLabel: '审计明细',
    subtitle: '对应原表各月份的“项目、挽损、备注”明细，金额汇总后进入上方审计挽损指标。',
    sourceHint: '字段来源：2-审计工作台账 · 月度挽损明细', searchPlaceholder: '搜索月份、审计项目或挽损类型',
    views: [{ label: '全部明细', value: 'all' }],
    columns: [
      {key:'month',label:'月份',width:100,sortable:true},{key:'projectName',label:'项目',minWidth:360,editable:true,wrap:true},
      {key:'recoveryAmount',label:'挽损金额',type:'money',width:160,sortable:true,editable:true},{key:'recoveryType',label:'备注 / 挽损类型',width:180,editable:true,options:moneyType},{key:'notes',label:'补充说明',minWidth:280,editable:true,wrap:true}
    ],
    fields: [
      {key:'month',label:'归属月份',type:'month',required:true,readonly:true},{key:'projectName',label:'项目',required:true,wide:true},{key:'recoveryAmount',label:'挽损金额',type:'number',required:true},
      {key:'recoveryType',label:'备注 / 挽损类型',options:moneyType,required:true},{key:'notes',label:'补充说明',wide:true,multiline:true}
    ]
  },
  digital: {
    title: '数字化项目明细清单', recordName: '数字化项目明细', countLabel: '数字化项目',
    subtitle: '对应原表“项目明细清单”，记录项目类型、交付内容、人员、日期、线索和挽损金额。',
    sourceHint: '字段来源：3-1数字化工作台账 · 表2 项目明细清单', searchPlaceholder: '搜索项目名称、项目类型、交付内容或负责人',
    views: [{ label: '全部项目', value: 'all' }],
    columns: [
      {key:'month',label:'月份',width:100,sortable:true},{key:'sequence',label:'序号',type:'number',width:70,sortable:true},{key:'projectName',label:'项目名称',minWidth:180,editable:true,wrap:true},{key:'projectType',label:'项目类型',minWidth:160,editable:true,wrap:true},
      {key:'deliverable',label:'交付内容',minWidth:260,editable:true,wrap:true},{key:'owner',label:'负责人员',type:'person',width:105,editable:true},{key:'assistants',label:'协助人员',width:110,editable:true},
      {key:'plannedDate',label:'预计完成时间',type:'date',width:130,editable:true},{key:'actualDate',label:'实际完成时间',type:'date',width:130,editable:true},
      {key:'clueCount',label:'线索输出数量',type:'number',width:125,editable:true},{key:'recoveryAmount',label:'挽损金额',type:'money',width:130,editable:true},{key:'notes',label:'说明',minWidth:240,editable:true,wrap:true}
    ],
    fields: [
      {key:'month',label:'归属月份',type:'month',required:true,readonly:true},{key:'sequence',label:'序号',type:'number'},{key:'projectName',label:'项目名称',required:true},{key:'projectType',label:'项目类型',required:true},{key:'deliverable',label:'交付内容',required:true,wide:true,multiline:true},
      {key:'owner',label:'负责人员',required:true},{key:'assistants',label:'协助人员'},{key:'plannedDate',label:'预计完成时间',type:'date'},{key:'actualDate',label:'实际完成时间',type:'date'},
      {key:'clueCount',label:'线索输出数量',type:'number'},{key:'recoveryAmount',label:'挽损金额',type:'number'},{key:'notes',label:'说明',wide:true,multiline:true}
    ]
  },
  riskEvent: {
    title: '重大风险事件台账', recordName: '重大风险事件', countLabel: '风险事件',
    subtitle: '按照原表总台账逐项登记风险事件、影响类型、责任部门、上报日期和闭环情况。',
    sourceHint: '字段来源：2-3重大风险事件台账 · 表1 总台账', searchPlaceholder: '搜索风险事件、影响类型、相关部门或备注',
    views: [{ label: '全部事件', value: 'all' }, { label: '持续跟进', value: '持续跟进' }, { label: '闭环关闭', value: '闭环关闭' }],
    columns: [
      {key:'sequence',label:'序号',type:'number',width:80,sortable:true},{key:'eventTitle',label:'风险事件标题',minWidth:330,editable:true,wrap:true},
      {key:'impactType',label:'风险影响类型',minWidth:150,editable:true,wrap:true},{key:'department',label:'事件相关一级部门',minWidth:190,editable:true,wrap:true},
      {key:'reportedDate',label:'上报日期',type:'date',width:130,sortable:true,editable:true},{key:'status',label:'事件状态',type:'status',width:120,editable:true,options:riskEventStatus},
      {key:'closedDate',label:'关闭日期',type:'date',width:130,sortable:true,editable:true},{key:'notes',label:'备注',minWidth:250,editable:true,wrap:true}
    ],
    fields: [
      {key:'sequence',label:'序号',type:'number'},{key:'eventTitle',label:'风险事件标题',required:true,wide:true,multiline:true},
      {key:'impactType',label:'风险影响类型',required:true},{key:'department',label:'事件相关一级部门',required:true},
      {key:'reportedDate',label:'上报日期',type:'date',required:true},{key:'status',label:'事件状态',options:riskEventStatus,required:true},
      {key:'closedDate',label:'关闭日期',type:'date'},{key:'notes',label:'备注',wide:true,multiline:true}
    ]
  },
  policy: {
    title: '制度管理台账', recordName: '制度管理记录', countLabel: '制度记录',
    subtitle: '按照原表登记制度名称、起草部门、制度动作、审核结果及制度编号等备注信息。',
    sourceHint: '字段来源：2-4制度管理台账', searchPlaceholder: '搜索制度名称、起草部门、制度动作或制度编号',
    views: [{ label: '全部制度', value: 'all' }, { label: '已发布', value: '已发布' }, { label: '已废止', value: '已废止' }],
    columns: [
      {key:'sequence',label:'序号',type:'number',width:80,sortable:true},{key:'policyName',label:'制度名称',minWidth:330,editable:true,wrap:true},
      {key:'department',label:'制度起草一级部门',minWidth:210,editable:true,wrap:true},{key:'action',label:'新增 / 修订',width:130,editable:true,options:policyAction},
      {key:'status',label:'审核结果',type:'status',width:130,editable:true,options:policyResult},{key:'notes',label:'备注',minWidth:260,editable:true,wrap:true}
    ],
    fields: [
      {key:'sequence',label:'序号',type:'number'},{key:'policyName',label:'制度名称',required:true,wide:true},
      {key:'department',label:'制度起草一级部门',required:true},{key:'action',label:'新增 / 修订',options:policyAction,required:true},
      {key:'status',label:'审核结果',options:policyResult,required:true},{key:'notes',label:'备注',wide:true,multiline:true}
    ]
  }
}

const seedRecords: Record<DetailModule, LedgerRow[]> = {
  monitorRecovery: [],
  monitor: [
    {id:1,month:'2026-10',sequence:58,projectNature:'案件调查',code:'JC2026071',workContent:'关于三包物流商合肥林盛国际物流有限公司违约行为的案件',needRecovery:'是',pendingRecovery:50000,recoveryStatus:'未追回',recoveredAmount:0,waivedAmount:0,caseType:'非案件',deliverable:'监察报告',owner:'嫣嫣',assistants:'嘲风',acceptedDate:'2026-09-01',status:'completed',involvedParty:'服务商',caseNature:'服务商违约',notes:''},
    {id:2,month:'2026-10',sequence:59,projectNature:'案件调查',code:'JC2026070',workContent:'关于广东区域物流安装费未实际安装仍予结算问题的案件',needRecovery:'是',pendingRecovery:53273.68,recoveryStatus:'未追回',recoveredAmount:0,waivedAmount:0,caseType:'非案件',deliverable:'监察报告',owner:'嫣嫣',assistants:'嘲风',acceptedDate:'2026-09-01',status:'completed',involvedParty:'服务商',caseNature:'流程',notes:''},
    {id:3,month:'2026-10',sequence:60,projectNature:'案件调查',code:'JC2026067',workContent:'关于定制业务多家经销商业绩转移的案件',needRecovery:'否',pendingRecovery:0,recoveryStatus:'无需挽损',recoveredAmount:0,waivedAmount:0,caseType:'非案件',deliverable:'监察报告',owner:'嫣嫣',assistants:'嘲风、老凯',acceptedDate:'2026-09-01',status:'completed',involvedParty:'经销商',caseNature:'',notes:''},
    {id:4,month:'2026-10',sequence:61,projectNature:'案件调查',code:'JC2026068',workContent:'关于员工违反信息安全的案件',needRecovery:'否',pendingRecovery:0,recoveryStatus:'无需挽损',recoveredAmount:0,waivedAmount:0,caseType:'案件',deliverable:'监察报告',owner:'Amy',assistants:'生豪',acceptedDate:'2026-09-01',status:'completed',involvedParty:'员工',caseNature:'员工违规',notes:''},
    {id:5,month:'2026-10',sequence:62,projectNature:'案件调查',code:'JC2026069',workContent:'关于员工侵占差旅费用的案件',needRecovery:'是',pendingRecovery:4000,recoveryStatus:'未追回',recoveredAmount:0,waivedAmount:0,caseType:'案件',deliverable:'监察报告',owner:'Amy',assistants:'嘲风',acceptedDate:'2026-10-01',status:'completed',involvedParty:'员工',caseNature:'员工贪腐',notes:''},
    {id:6,month:'2026-10',sequence:63,projectNature:'案件调查',code:'JC2026072',workContent:'关于三包物流商安装服务违约行为的案件',needRecovery:'是',pendingRecovery:50000,recoveryStatus:'未追回',recoveredAmount:0,waivedAmount:0,caseType:'非案件',deliverable:'监察报告',owner:'生豪',assistants:'嘲风、嫣嫣',acceptedDate:'2026-10-01',status:'completed',involvedParty:'服务商',caseNature:'服务商违约',notes:''}
  ],
  audit: [
    {id:1,code:'SJMX-202609-001',month:'2026-09',projectName:'沙头总部4楼二期办公室装修工程审计',recoveryAmount:1253.87,recoveryType:'直接挽损',notes:''},
    {id:2,code:'SJMX-202609-002',month:'2026-09',projectName:'京东私域团购专项核查审计',recoveryAmount:50427.48,recoveryType:'直接挽损',notes:''},
    {id:3,code:'SJMX-202609-003',month:'2026-09',projectName:'额外服务工单排查专项审计',recoveryAmount:4963.4,recoveryType:'直接挽损',notes:''},
    {id:4,code:'SJMX-202609-004',month:'2026-09',projectName:'京东自营赔付账单排查',recoveryAmount:8462.88,recoveryType:'直接挽损',notes:''},
    {id:5,code:'SJMX-202609-005',month:'2026-09',projectName:'定制业务结算项目',recoveryAmount:152950.08,recoveryType:'直接挽损',notes:''}
  ],
  digital: [
    {id:1,code:'SZ2026-001',month:'2026-01',sequence:1,projectName:'审监风险平台',projectType:'线索库',deliverable:'线索库发布',owner:'阿元',assistants:'刘波',plannedDate:'2026-01-31',actualDate:'2026-01-31',clueCount:0,recoveryAmount:0,notes:''},
    {id:2,code:'SZ2026-002',month:'2026-01',sequence:2,projectName:'林氏风险账单',projectType:'25年度风险账单发送',deliverable:'林氏25风险账单发布',owner:'阿元',assistants:'老凯',plannedDate:'2026-01-31',actualDate:'2026-01-31',clueCount:0,recoveryAmount:0,notes:''},
    {id:3,code:'SZ2026-003',month:'2026-07',sequence:13,projectName:'审监风险平台',projectType:'审监AI工具',deliverable:'IP地址解析工具',owner:'阿元',assistants:'刘波',plannedDate:'2026-07-01',actualDate:'2026-07-01',clueCount:0,recoveryAmount:0,notes:''},
    {id:4,code:'SZ2026-004',month:'2026-09',sequence:17,projectName:'审监风险平台',projectType:'审监报表',deliverable:'经销商监管导单模型报表上线',owner:'阿元',assistants:'刘波',plannedDate:'2026-09-01',actualDate:'2026-09-01',clueCount:0,recoveryAmount:0,notes:''},
    {id:5,code:'SZ2026-005',month:'2026-10',sequence:20,projectName:'审监风险平台',projectType:'审监知识库',deliverable:'知识库平台框架交付',owner:'阿元',assistants:'刘波',plannedDate:'2026-10-01',actualDate:'2026-10-01',clueCount:0,recoveryAmount:0,notes:''}
  ],
  riskEvent: [
    {id:1,code:'FX2026-001',sequence:1,eventTitle:'武汉洪山经销商3个门店因国补未到账暴雷',impactType:'经营类, 舆情类',department:'大家居新零售事业部',reportedDate:'2025-06-10',status:'闭环关闭',closedDate:'2026-07-20',notes:'武汉门店司法已判决'},
    {id:2,code:'FX2026-002',sequence:2,eventTitle:'卡伦威尔诉讼案件导致林氏家居&徐佳兴被查封234万元',impactType:'经营类',department:'产品中心',reportedDate:'2025-08-19',status:'闭环关闭',closedDate:'2026-02-15',notes:'司法程序已完成'},
    {id:3,code:'FX2026-003',sequence:3,eventTitle:'供应商思梦元爆雷卷款事项',impactType:'经营类',department:'产品中心',reportedDate:'2026-01-07',status:'闭环关闭',closedDate:'2026-07-02',notes:'未走司法程序'}
  ],
  policy: [
    {id:1,code:'ZD2026-001',sequence:1,policyName:'内部关系报备与回避管理制度',department:'人力行政中心',action:'修订',status:'已发布',notes:'HR-ZD-2026-001'},
    {id:2,code:'ZD2026-002',sequence:2,policyName:'考勤管理制度',department:'人力行政中心',action:'修订',status:'已发布',notes:'HR-ZD-2026-002'},
    {id:3,code:'ZD2026-003',sequence:3,policyName:'绩效管理办法',department:'人力行政中心',action:'修订',status:'已发布',notes:'HR-ZD-2026-003'},
    {id:4,code:'ZD2026-004',sequence:4,policyName:'薪酬管理制度',department:'人力行政中心',action:'修订',status:'已发布',notes:'HR-ZD-2026-004'},
    {id:5,code:'ZD2026-005',sequence:5,policyName:'试用期考核管理办法',department:'人力行政中心',action:'修订',status:'已发布',notes:'HR-ZD-2026-005'},
    {id:6,code:'ZD2026-006',sequence:6,policyName:'员工福利管理办法',department:'人力行政中心',action:'修订',status:'已发布',notes:'HR-ZD-2026-006'},
    {id:7,code:'ZD2026-007',sequence:7,policyName:'员工入转调离管理制度',department:'人力行政中心',action:'修订',status:'已发布',notes:'HR-ZD-2026-007'},
    {id:8,code:'ZD2026-008',sequence:8,policyName:'员工手册',department:'人力行政中心',action:'修订',status:'已发布',notes:'HR-ZD-2026-007'},
    {id:9,code:'ZD2026-009',sequence:9,policyName:'品牌视觉VI巡检管理制度',department:'品牌市场中心',action:'新增',status:'已发布',notes:'PS-ZD-2026-001'},
    {id:10,code:'ZD2026-010',sequence:10,policyName:'终端物料管理消耗办法',department:'大家居新零售事业部',action:'新增',status:'已发布',notes:'XL-ZD-2026-001'},
    {id:11,code:'ZD2026-011',sequence:11,policyName:'国内产品标准管理制度',department:'产品中心',action:'废止',status:'已废止',notes:'CZ-ZD-2025-009'}
  ]
}

const records = reactive<Record<DetailModule,LedgerRow[]>>({monitor:[],monitorRecovery:[],audit:[],digital:[],riskEvent:[],policy:[]})
const activeModule = ref<DetailModule>('monitor')
const drawerOpen = ref(false)
const savingRecord = ref(false)
const selectedRecord = ref<LedgerRow|null>(null)
const busy = ref(false)
const loading = ref(false)
const fileInput = ref<HTMLInputElement|null>(null)
const moduleTabs: Array<{label:string;value:DetailModule}> = [
  {label:'监察工作明细',value:'monitor'},{label:'监察挽损明细',value:'monitorRecovery'},
  {label:'审计挽损明细',value:'audit'},{label:'数字化项目明细',value:'digital'},
  {label:'重大风险事件',value:'riskEvent'},{label:'制度管理台账',value:'policy'}
]
const activeConfig = computed(() => configs[activeModule.value])
const monthlyModules: DetailModule[] = ['monitor','monitorRecovery','audit','digital']
const currentPeriod = computed(() => `${props.activeYear}-${String(props.activeMonth).padStart(2,'0')}`)
const periodLabel = computed(() => `${props.activeYear}年${props.activeMonth}月`)
const isMonthlyModule = computed(() => monthlyModules.includes(activeModule.value))
const currentRows = computed(() => isMonthlyModule.value ? records[activeModule.value].filter(row => row.month === currentPeriod.value) : records[activeModule.value])
function moduleCount(module:DetailModule){return monthlyModules.includes(module) ? records[module].filter(row=>row.month===currentPeriod.value).length : records[module].length}
const detailTypes:Record<DetailModule,string>={monitor:'inspection',monitorRecovery:'inspection_recovery',audit:'audit_recovery',digital:'digital',riskEvent:'major_risk',policy:'policy'}
const templateNames:Record<DetailModule,string>={
  monitor:'监察工作明细导入模板.xlsx',monitorRecovery:'监察挽损明细导入模板.xlsx',
  audit:'审计月度挽损明细导入模板.xlsx',digital:'数字化项目明细导入模板.xlsx',
  riskEvent:'重大风险事件导入模板.xlsx',policy:'制度管理台账导入模板.xlsx'
}
function flatten(item:WorkDetail):LedgerRow{return{id:item.id,code:item.businessCode,month:item.period,department:item.department,owner:item.owner,status:item.status,version:item.version,...item.data}}
async function loadRecords(){const module=activeModule.value;loading.value=true;try{const response=await managementRepository.workDetails({detailType:detailTypes[module],...(monthlyModules.includes(module)?{period:currentPeriod.value}:{})});records[module]=response.data.map(flatten)}catch{notifyError('工作明细加载失败，请稍后重试')}finally{loading.value=false}}
function titleOf(record:Record<string,unknown>){return String(record.workContent||record.projectName||record.eventTitle||record.policyName||record.code||'未命名事项')}
function payloadOf(record:Record<string,unknown>){const module=activeModule.value;return{detailType:detailTypes[module],period:monthlyModules.includes(module)?currentPeriod.value:undefined,businessCode:record.code,title:titleOf(record),department:record.department,owner:record.owner,status:record.status||'pending',occurredOn:record.acceptedDate||record.reportedDate,closedOn:record.closedDate,amount:record.actualRecoveryAmount||record.recoveredAmount||record.recoveryAmount||record.pendingRecovery||record.penaltyAmount,data:{...record,id:undefined,version:undefined}}}
function switchModule(module:DetailModule){activeModule.value=module;drawerOpen.value=false;selectedRecord.value=null;loadRecords()}
function openCreate(){selectedRecord.value=isMonthlyModule.value ? {id:'',month:currentPeriod.value} : null;drawerOpen.value=true}
function openRecord(row:LedgerRow){selectedRecord.value=row;drawerOpen.value=true}
async function updateCell(row:LedgerRow,key:string,value:unknown){try{const next={...row,[key]:value};await managementRepository.updateWorkDetail(String(row.id),{...payloadOf(next),version:row.version});await loadRecords();notifySuccess('明细字段已更新并记录日志')}catch{notifyError('保存失败，记录可能已被他人更新')}}
async function saveRecord(record:Record<string,unknown>,mode:'draft'|'submit'){
  if(isMonthlyModule.value)record.month=currentPeriod.value
  savingRecord.value=true
  try{if(record.id)await managementRepository.updateWorkDetail(String(record.id),{...payloadOf(record),version:record.version});else await managementRepository.createWorkDetail(payloadOf(record));drawerOpen.value=false;await loadRecords();notifySuccess(mode==='draft'?'明细草稿已保存':'工作明细已保存')}catch{notifyError('保存失败，请检查必填项或刷新后重试')}
  finally{savingRecord.value=false}
}
function triggerImport(){if(busy.value)return;fileInput.value?.click()}
async function downloadTemplate(){
  busy.value=true
  try{
    const blob=await managementRepository.downloadWorkDetailTemplate({detailType:detailTypes[activeModule.value],year:props.activeYear}) as unknown as Blob
    saveBlob(blob, templateNames[activeModule.value])
    notifySuccess('导入模板已下载')
  }catch{notifyError('模板下载失败')}
  finally{busy.value=false}
}
async function exportExcel(){
  busy.value=true
  try{
    const blob=await managementRepository.exportWorkDetails({
      detailType:detailTypes[activeModule.value],
      year:props.activeYear,
      ...(isMonthlyModule.value?{period:currentPeriod.value}:{})
    }) as unknown as Blob
    saveBlob(blob, `${props.activeYear}${activeConfig.value.title}.xlsx`)
    notifySuccess('Excel 已导出')
  }catch{notifyError('导出失败')}
  finally{busy.value=false}
}
async function onImportFile(event:Event){
  const file=(event.target as HTMLInputElement).files?.[0]
  if(!file)return
  busy.value=true
  try{
    const result=await managementRepository.importWorkDetails(file,{detailType:detailTypes[activeModule.value],year:props.activeYear})
    await loadRecords()
    const count=result.data.created||result.data.total||0
    notifySuccess(`已导入 ${count} 条${activeConfig.value.recordName}`)
  }catch(error:any){
    notifyError(error?.message||'导入失败，请检查模板格式')
  }finally{
    busy.value=false
    if(fileInput.value)fileInput.value.value=''
  }
}
function saveBlob(blob:Blob,filename:string){
  const url=URL.createObjectURL(blob)
  const link=document.createElement('a')
  link.href=url
  link.download=filename
  link.click()
  URL.revokeObjectURL(url)
}
watch(currentPeriod,()=>{if(isMonthlyModule.value)loadRecords()})
onMounted(loadRecords)
</script>

<style scoped>
.detail-ledger-section{margin-top:24px}.file-input{display:none}.detail-intro{display:flex;align-items:flex-end;justify-content:space-between;gap:20px;margin-bottom:14px;padding:0 4px}.detail-intro p{margin:0 0 6px;color:var(--linsy-accent-text);font-size: 12px;font-weight:var(--weight-semibold);letter-spacing:.14em}.detail-intro h2{margin:0;color:var(--color-text);font-size:22px;font-weight:var(--weight-semibold)}.detail-intro>div>span{display:block;margin-top:6px;color:var(--color-text-secondary);font-size:13px;line-height:1.65}.detail-actions{display:flex;align-items:center;gap:10px}.detail-actions>button{height:38px;padding:0 14px;border:1px solid var(--color-border-strong);border-radius:var(--radius-sm);color:var(--color-text);font-size:13px;background:var(--color-surface);cursor:pointer;transition:border-color var(--motion-fast),color var(--motion-fast)}.detail-actions>button:hover:not(:disabled){border-color:var(--linsy-immersive);color:var(--linsy-immersive)}.detail-actions>button:disabled{opacity:.45;cursor:not-allowed}.detail-count{min-width:110px;padding:11px 16px;border:1px solid var(--color-border);border-radius:var(--radius-md);text-align:center;background:var(--color-surface);box-shadow:var(--shadow-subtle)}.detail-count strong,.detail-count span{display:block}.detail-count strong{font-family:var(--font-mono);font-size:22px;font-variant-numeric:tabular-nums}.detail-count span{margin-top:2px;color:var(--color-text-secondary);font-size:12px}.module-switch{display:flex;align-items:center;gap:6px;margin-bottom:12px;padding:8px;border:1px solid var(--color-border);border-radius:var(--radius-md);background:var(--color-surface)}.module-switch button{display:flex;align-items:center;gap:7px;padding:8px 13px;border:1px solid transparent;border-radius:var(--radius-sm);color:var(--color-text-secondary);font-size:13px;font-weight:var(--weight-medium);background:transparent;cursor:pointer;transition:background-color var(--motion-fast),color var(--motion-fast)}.module-switch button:hover{color:var(--color-text);background:var(--color-surface-soft)}.module-switch button.active{border-color:rgba(0,88,109,.18);color:var(--linsy-immersive);font-weight:var(--weight-semibold);background:var(--linsy-immersive-soft)}.module-switch button span{min-width:20px;padding:1px 6px;border-radius:999px;text-align:center;font-family:var(--font-mono);font-size: 12px;background:var(--color-surface-muted)}.module-switch button.active span{background:var(--color-surface)}.module-switch p{margin:0 4px 0 auto;color:var(--color-text-tertiary);font-size:12px}
:deep(.smart-ledger .table-shell table){min-width:1500px}:deep(.smart-ledger .wrap){vertical-align:top}.detail-ledger-section.monitor :deep(.smart-ledger .table-shell table){min-width:2950px}.detail-ledger-section.monitorRecovery :deep(.smart-ledger .table-shell table){min-width:2450px}.detail-ledger-section.audit :deep(.smart-ledger .table-shell table){min-width:1350px}.detail-ledger-section.digital :deep(.smart-ledger .table-shell table){min-width:1950px}.detail-ledger-section.riskEvent :deep(.smart-ledger .table-shell table){min-width:1650px}.detail-ledger-section.policy :deep(.smart-ledger .table-shell table){min-width:1350px}
@media(max-width:1280px){.module-switch{flex-wrap:wrap}.module-switch p{flex-basis:100%;margin:2px 4px 0}}
@media(max-width:760px){.detail-intro{align-items:stretch;flex-direction:column}.detail-count{display:none}.module-switch{align-items:stretch;overflow-x:auto;overflow-y:hidden;scrollbar-width:none;overscroll-behavior-inline:contain}.module-switch::-webkit-scrollbar{display:none}.module-switch button{flex:0 0 auto;min-height:40px}.module-switch p{display:none}}
</style>
