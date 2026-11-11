<template>
  <div class="consultation-page">
    <header class="page-intro">
      <div>
        <p>CONSULTATION REGISTER</p>
        <h1>咨询类工作登记</h1>
        <span>统一登记日常问路、专业指导、需求介入及其他咨询，按月份形成视图并保留全过程记录。</span>
      </div>
      <div class="intro-actions">
        <div class="period-control">
          <label>年度<select v-model="activeYear"><option v-for="year in yearOptions" :key="year" :value="year">{{ year }}</option></select></label>
          <label>月份<select v-model="activeMonth"><option v-for="month in 12" :key="month" :value="month">{{ month }}月</option></select></label>
        </div>
        <button type="button" @click="notify('字段口径：咨询人指业务发起人，经办人指审监内部处理人')"><el-icon><QuestionFilled /></el-icon>字段说明</button>
        <button type="button" @click="notify('操作记录功能将在后端接入后展示完整审计日志')"><el-icon><Clock /></el-icon>操作记录</button>
        <button class="import-action" type="button" @click="importOpen=!importOpen"><el-icon><UploadFilled /></el-icon>{{ importOpen?'收起导入':'Excel 导入' }}</button>
      </div>
    </header>

    <section class="summary-grid" aria-label="咨询工作概览">
      <article class="blue"><div><span>{{ activeMonth }}月登记</span><strong>{{ currentRows.length }}</strong><small>{{ activeYear }}年当前月份</small></div><i><el-icon><ChatLineRound /></el-icon></i></article>
      <article class="green"><div><span>已完结</span><strong>{{ completedCount }}</strong><small>完成率 {{ completionRate }}%</small></div><i><el-icon><CircleCheck /></el-icon></i></article>
      <article class="orange"><div><span>需求介入</span><strong>{{ interventionCount }}</strong><small>需要审监人员参与处理</small></div><i><el-icon><Connection /></el-icon></i></article>
      <article class="purple"><div><span>待补充</span><strong>{{ incompleteCount }}</strong><small>缺少内容、类型或状态</small></div><i><el-icon><Warning /></el-icon></i></article>
    </section>

    <div class="source-tip"><el-icon><InfoFilled /></el-icon><span>当前版本：{{ periodLabel }}。切换业务期间后，统计和明细同步更新；新建记录自动归入当前月份。历史“完成/完结”统一显示为“已完结”。</span></div>

    <ExcelImportWizard v-if="importOpen" class="import-panel" template-code="consultation-work-ledger" title="导入咨询类工作登记" description="支持原咨询登记表字段别名，预检通过后写入当前台账；每条明细仍保留原归属月份。" commit-text="确认导入咨询明细" :context="{period:currentPeriod}" @completed="handleImportCompleted" @rolled-back="handleImportCompleted" />

    <SmartLedger
      :key="currentPeriod"
      :title="`${periodLabel}咨询登记清单`"
      subtitle="双击可编辑字段；点击右侧箭头查看咨询内容、处理结论与备注"
      :rows="currentRows"
      :columns="columns"
      :views="views"
      search-placeholder="搜索咨询部门、咨询人、内容或经办人"
      :page-size="10"
      @create="openCreate"
      @open="openRecord"
      @update="updateCell"
      @refresh="loadRows"
      @import="importOpen=true"
    />

    <RecordDrawer
      :open="drawerOpen"
      :title="selectedRecord?.id ? '编辑咨询记录' : '新建咨询记录'"
      eyebrow="CONSULTATION RECORD"
      :description="selectedRecord?.id ? `记录编号：${selectedRecord.code}` : `${periodLabel} · 一条记录对应一次咨询事项`"
      :fields="fields"
      :record="selectedRecord"
      submit-text="保存咨询记录"
      @close="drawerOpen = false"
      @save="saveRecord"
    />

    <Transition name="toast"><div v-if="toast" class="page-toast" role="status"><el-icon><CircleCheck /></el-icon>{{ toast }}</div></Transition>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ChatLineRound, CircleCheck, Clock, Connection, InfoFilled, QuestionFilled, UploadFilled, Warning } from '@element-plus/icons-vue'
import SmartLedger from '@/components/ledger/SmartLedger.vue'
import RecordDrawer, { type DrawerField } from '@/components/ledger/RecordDrawer.vue'
import ExcelImportWizard from '@/components/import/ExcelImportWizard.vue'
import { managementRepository } from '@/api/management'
import type { LedgerColumn, LedgerRow, LedgerView } from '@/types/ledger'

const statusOptions = [
  { label: '待处理', value: 'pending', tone: 'info' as const },
  { label: '跟进中', value: 'processing', tone: 'warning' as const },
  { label: '已完结', value: 'completed', tone: 'success' as const },
  { label: '已废止', value: 'void', tone: 'neutral' as const }
]
const moduleOptions = ['审计', '监察', '内控', '数字化'].map(value => ({ label: value, value }))
const categoryOptions = ['专业指导型', '日常问路型', '需求介入型', '其他类型'].map(value => ({ label: value, value }))

const seedRows: LedgerRow[] = [
  { id: 1, code: 'ZX202610-001', module: '数字化', department: '信数中心', consultMonth: '2026-10', requester: '玲零零', content: '信息安全—安全运营平台项目风险评估', category: '其他类型', status: 'completed', handler: '阿元', result: '已完成风险评估支持', notes: '', updatedAt: '10月29日' },
  { id: 2, code: 'ZX202610-002', module: '数字化', department: '人力行政中心', consultMonth: '2026-10', requester: '简兮', content: '员工第三季度异常外出数据获取', category: '其他类型', status: 'completed', handler: '阿元', result: '已完成数据支持', notes: '', updatedAt: '10月29日' },
  { id: 3, code: 'ZX202610-003', module: '监察', department: '客户服务中心', consultMonth: '2026-10', requester: '小树', content: '产品出现售后问题，需要监察介入了解处理中是否存在不积极处理的失职行为', category: '需求介入型', status: 'completed', handler: '监察组', result: '已完成介入核查', notes: '', updatedAt: '10月29日' },
  { id: 4, code: 'ZX202610-004', module: '监察', department: '产品中心', consultMonth: '2026-10', requester: '朱波', content: '碎皮回收业务因怀疑新合作商不具备资质，申请协助走访了解情况', category: '需求介入型', status: 'completed', handler: '监察组', result: '已完成现场走访并反馈合作商经营及回收价格情况', notes: '原表包含较长的走访结论，线上化后在详情中完整保存。', updatedAt: '10月29日' },
  { id: 5, code: 'ZX202610-005', module: '监察', department: '大家居新零售事业部', consultMonth: '2026-10', requester: '小瘦', content: '', category: '', status: 'pending', handler: '', result: '', notes: '历史记录待补充', updatedAt: '10月29日' },
  { id: 6, code: 'ZX202610-006', module: '监察', department: '财经中心', consultMonth: '2026-10', requester: '金毅', content: '咨询能否在差旅费用报销端增加管控措施', category: '需求介入型', status: 'completed', handler: '监察组', result: '已提供相应核查逻辑和管控建议', notes: '', updatedAt: '10月29日' },
  { id: 7, code: 'ZX202610-007', module: '监察', department: '家居事业部', consultMonth: '2026-10', requester: '小慕', content: '组员处理订单需要长期登录本人账号，咨询是否需要报备及报备方式', category: '日常问路型', status: 'completed', handler: '监察组', result: '已反馈账号使用及报备要求', notes: '', updatedAt: '10月29日' }
]

const rows = ref<LedgerRow[]>([])
const activeYear = ref('2026')
const activeMonth = ref(10)
const yearOptions = ['2025','2026','2027']
const drawerOpen = ref(false)
const selectedRecord = ref<LedgerRow | null>(null)
const toast = ref('')
const importOpen=ref(false)
const loading=ref(false)
let toastTimer: number | undefined

const columns: LedgerColumn[] = [
  { key: 'code', label: '登记编号', width: 125, sortable: true },
  { key: 'module', label: '模块', width: 90, editable: true, options: moduleOptions },
  { key: 'department', label: '咨询一级部门', width: 145, sortable: true, editable: true },
  { key: 'consultMonth', label: '咨询月份', width: 105, sortable: true },
  { key: 'requester', label: '咨询人', type: 'person', width: 105, editable: true },
  { key: 'content', label: '咨询内容', minWidth: 300, editable: true, wrap: true },
  { key: 'category', label: '咨询类型', width: 120, editable: true, options: categoryOptions },
  { key: 'status', label: '处理状态', type: 'status', width: 100, editable: true, options: statusOptions },
  { key: 'handler', label: '经办人', type: 'person', width: 105, editable: true },
  { key: 'result', label: '处理意见 / 答复结论', minWidth: 260, editable: true, wrap: true },
  { key: 'notes', label: '备注', minWidth: 220, editable: true, wrap: true },
  { key: 'updatedAt', label: '最近更新', width: 100, sortable: true }
]
const fields: DrawerField[] = [
  { key: 'module', label: '模块', required: true, options: moduleOptions },
  { key: 'department', label: '咨询一级部门', required: true, placeholder: '请输入一级部门' },
  { key: 'consultMonth', label: '归属月份', type: 'month', required: true, readonly: true },
  { key: 'requester', label: '咨询人', required: true, placeholder: '业务发起人' },
  { key: 'category', label: '咨询类型', required: true, options: categoryOptions },
  { key: 'status', label: '处理状态', required: true, options: statusOptions },
  { key: 'handler', label: '经办人', placeholder: '审监内部处理人' },
  { key: 'content', label: '咨询内容', required: true, wide: true, multiline: true, placeholder: '请完整描述咨询事项和业务背景' },
  { key: 'result', label: '处理意见 / 答复结论', wide: true, multiline: true, placeholder: '记录已提供的意见、结论或后续动作' },
  { key: 'notes', label: '备注', wide: true, multiline: true, placeholder: '其他补充信息' }
]
const currentPeriod = computed(() => `${activeYear.value}-${String(activeMonth.value).padStart(2,'0')}`)
const periodLabel = computed(() => `${activeYear.value}年${activeMonth.value}月`)
const currentRows = computed(() => rows.value.filter(row => row.consultMonth === currentPeriod.value))
const completedCount = computed(() => currentRows.value.filter(row => row.status === 'completed').length)
const completionRate = computed(() => currentRows.value.length ? Math.round(completedCount.value / currentRows.value.length * 100) : 0)
const interventionCount = computed(() => currentRows.value.filter(row => row.category === '需求介入型').length)
const incompleteCount = computed(() => currentRows.value.filter(row => !row.content || !row.category || !row.status).length)
const views = computed<LedgerView[]>(() => [
  { label: '全部咨询', value: 'all', count: currentRows.value.length },
  { label: '待处理', value: 'pending', count: currentRows.value.filter(row => row.status === 'pending').length },
  { label: '跟进中', value: 'processing', count: currentRows.value.filter(row => row.status === 'processing').length },
  { label: '已完结', value: 'completed', count: completedCount.value }
])

async function loadRows(){loading.value=true;try{const response=await managementRepository.consultations(currentPeriod.value);rows.value=response.data.items as LedgerRow[]}catch{notify('咨询台账加载失败，请稍后重试')}finally{loading.value=false}}
function openCreate() { selectedRecord.value = { id: '', consultMonth: currentPeriod.value }; drawerOpen.value = true }
function openRecord(row: LedgerRow) { selectedRecord.value = row; drawerOpen.value = true }
async function updateCell(row: LedgerRow, key: string, value: unknown) {
  try{await managementRepository.updateConsultation(String(row.id),{version:row.version,[key]:value});await loadRows();notify('字段已保存并记录操作日志')}catch{notify('保存失败，记录可能已被他人更新')}
}
async function saveRecord(record: Record<string, unknown>, mode: 'draft' | 'submit') {
  record.consultMonth = currentPeriod.value
  const required = ['module', 'department', 'consultMonth', 'requester', 'content', 'category']
  if (mode === 'submit' && required.some(key => !String(record[key] || '').trim())) { notify('请先补全所有必填项'); return }
  try{if(record.id)await managementRepository.updateConsultation(String(record.id),{...record,status:mode==='draft'?'pending':record.status||'pending'});else await managementRepository.createConsultation({...record,status:mode==='draft'?'pending':record.status||'pending'});drawerOpen.value=false;await loadRows();notify(mode==='draft'?'草稿已保存':'咨询记录已保存')}catch{notify('保存失败，请检查必填项或刷新后重试')}
}
async function handleImportCompleted(){await loadRows();notify('导入结果已同步到当前月份台账')}
watch(currentPeriod,loadRows)
onMounted(loadRows)
function notify(message: string) { toast.value = message; window.clearTimeout(toastTimer); toastTimer = window.setTimeout(() => { toast.value = '' }, 2600) }
</script>

<style scoped>
.consultation-page { max-width: 1680px; margin: 0 auto; padding: 28px 30px 42px; }
.page-intro { display: flex; align-items: flex-end; justify-content: space-between; gap: 20px; margin-bottom: 20px; }
.page-intro p { margin: 0 0 6px; color: var(--linsy-vitality-strong); font-size:11px; font-weight: 800; letter-spacing: .16em; }
.page-intro h1 { margin: 0; color: var(--linsy-immersive-deep); font-size: 28px; letter-spacing: -.04em; }
.page-intro span { display: block; max-width: 760px; margin-top: 7px; color: var(--color-text-secondary); font-size: 11px; line-height: 1.7; }
.intro-actions { display: flex; gap: 8px; }.intro-actions button { display: flex; align-items: center; gap: 6px; padding: 8px 11px; border: 1px solid var(--color-border); border-radius: 10px; color: var(--color-text-secondary); font-size:12px; background: rgba(255,255,255,.8); cursor: pointer; }
.period-control{display:flex;align-items:center;gap:7px;margin-right:3px}.period-control label{display:flex;align-items:center;gap:6px;height:40px;padding:0 10px;border:1px solid var(--color-border);border-radius:10px;color:var(--color-text-secondary);font-size:13px;background:white}.period-control select{border:0;outline:0;color:var(--color-text);font:inherit;background:transparent;cursor:pointer}
.summary-grid { display: grid; grid-template-columns: repeat(4,1fr); gap: 14px; margin-bottom: 14px; }.summary-grid article { display: flex; align-items: center; justify-content: space-between; min-width: 0; padding: 17px 18px; border: 1px solid rgba(0,88,109,.055); border-radius: var(--radius-md); background: white; box-shadow: var(--shadow-card); }.summary-grid span,.summary-grid strong,.summary-grid small { display: block; }.summary-grid span { color: var(--color-text-secondary); font-size:12px; }.summary-grid strong { margin: 5px 0 4px; font-size: 21px; }.summary-grid small { color: var(--color-text-tertiary); font-size:11px; }.summary-grid i { width: 40px; height: 40px; display: grid; place-items: center; border-radius: 13px; }.summary-grid .blue i { color: var(--linsy-immersive); background: var(--linsy-immersive-soft); }.summary-grid .green i { color: #078d77; background: var(--linsy-vitality-soft); }.summary-grid .orange i { color: var(--color-warning); background: var(--color-warning-soft); }.summary-grid .purple i { color: var(--color-purple); background: var(--color-purple-soft); }
.source-tip { display: flex; align-items: center; gap: 8px; margin-bottom: 14px; padding: 10px 13px; border: 1px solid #d7ece7; border-radius: 11px; color: var(--color-text-secondary); font-size:12px; background: rgba(231,252,247,.72); }
.import-panel{margin-bottom:14px}.import-action{border-color:rgba(58,239,208,.5)!important;color:var(--linsy-immersive)!important}
:deep(.smart-ledger .table-shell table) { min-width: 2050px; }
.page-toast { position: fixed; z-index: 300; right: 28px; bottom: 28px; display: flex; align-items: center; gap: 7px; padding: 12px 15px; border-radius: 11px; color: white; font-size: 11px; background: var(--linsy-immersive-deep); box-shadow: var(--shadow-float); }.toast-enter-active,.toast-leave-active { transition: var(--motion); }.toast-enter-from,.toast-leave-to { opacity: 0; transform: translateY(10px); }
.page-intro p { font-size: 11px; }.page-intro h1 { font-size: 32px; }.page-intro span { font-size: 14px; }.intro-actions button { min-height: 40px; font-size: 13px; }.summary-grid span { font-size: 13px; }.summary-grid strong { font-size: 25px; }.summary-grid small { font-size: 12px; }.source-tip { padding: 12px 14px; font-size: 13px; }.page-toast { font-size: 13px; }
@media (max-width: 980px) { .summary-grid { grid-template-columns: repeat(2,1fr); } }
@media (max-width: 700px) { .consultation-page { padding: 20px 16px 32px; }.page-intro { align-items: flex-start; flex-direction: column; }.intro-actions{width:100%}.intro-actions>button{display:none}.period-control{width:100%;margin:0}.period-control label{flex:1;justify-content:space-between} }
@media (max-width: 480px) { .summary-grid { gap: 9px; }.summary-grid article { padding: 13px; }.summary-grid i { display: none; } }
</style>
