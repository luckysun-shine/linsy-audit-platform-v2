<template>
  <div class="matrix-page">
    <header class="page-intro">
      <div><p>DEPARTMENT PERFORMANCE MATRIX</p><h1>部门管理台账</h1><span>按“指标—计划/实际—月份”管理年度目标。月度数据直接在线填报，汇总和达成率由系统自动计算。</span></div>
      <div class="intro-actions"><button type="button" @click="importOpen=!importOpen"><el-icon><UploadFilled /></el-icon>{{ importOpen?'收起导入':'Excel 导入' }}</button><button type="button" @click="exportCsv"><el-icon><Download /></el-icon>导出当前矩阵</button><button class="primary" type="button" @click="addMetric"><el-icon><Plus /></el-icon>新增指标</button></div>
    </header>

    <section class="summary-grid">
      <article><span>管理指标</span><strong>{{ filteredMetrics.length }}</strong><small>{{ activeModule === 'all' ? '全部业务模块' : activeModule }}</small></article>
      <article><span>已达成指标</span><strong>{{ achievedCount }}</strong><small>按年度目标自动判断</small></article>
      <article><span>平均达成率</span><strong>{{ averageAchievement }}%</strong><small>最高按 100% 计入平均</small></article>
      <article><span>{{ activeMonth }}月已填报</span><strong>{{ reportedCount }}/{{ filteredMetrics.length }}</strong><small>双击单元格补充工作说明</small></article>
    </section>

    <ExcelImportWizard v-if="importOpen" class="import-panel" template-code="department-management-ledger" template-file-name="部门管理台账矩阵导入模板.xlsx" title="导入部门管理台账" description="已整合监察、审计、数字化现用矩阵台账。可下载模板填写，也可直接上传现有“计划/实际 × 1-12月”Excel；汇总与达成率由系统计算。" commit-text="确认导入矩阵台账" :context="{year:activeYear}" @completed="handleImportCompleted" @rolled-back="handleImportCompleted" />

    <section class="matrix-card">
      <header class="matrix-head">
        <div><h2>2026 年度目标完成矩阵</h2><p>计划值和实际值均可直接编辑；百分比指标按月末值汇总，数量与金额指标按月累计。</p></div>
        <div class="matrix-controls">
          <el-select v-model="activeYear" filterable style="width: 108px" aria-label="选择年度">
            <el-option label="2026年" value="2026" />
          </el-select>
          <el-select v-model="activeMonth" filterable style="width: 104px" aria-label="选择填报月份">
            <el-option v-for="month in 12" :key="month" :label="`${month}月`" :value="month" />
          </el-select>
        </div>
      </header>

      <div class="module-tabs" role="tablist">
        <button v-for="module in modules" :key="module.value" :class="{ active: activeModule === module.value }" type="button" @click="activeModule = module.value">{{ module.label }}<span>{{ module.count }}</span></button>
        <div class="legend"><i class="plan"></i>计划值<i class="actual"></i>实际值</div>
      </div>

      <div class="matrix-scroll">
        <table>
          <thead><tr><th class="sticky module-col">模块</th><th class="sticky metric-col">指标及年度目标</th><th class="sticky type-col">维度</th><th v-for="month in 12" :key="month" :class="{ current: month === activeMonth }">{{ month }}月</th><th>汇总</th><th>达成率</th><th>操作</th></tr></thead>
          <tbody v-for="metric in filteredMetrics" :key="metric.id">
            <tr class="plan-row">
              <td class="sticky module-col" rowspan="2"><span class="module-chip" :class="moduleTone(metric.module)">{{ metric.module }}</span></td>
              <td class="sticky metric-col" rowspan="2"><strong>{{ metric.name }}</strong><small>年度目标 {{ formatValue(metric, metric.annualTarget) }}</small></td>
              <td class="sticky type-col"><span class="row-type plan">计划</span></td>
              <td v-for="month in 12" :key="month" :class="['month-cell', { current: month === activeMonth }]">
                <input :value="inputValue(metric, metric.plan[month - 1])" inputmode="decimal" @change="updateMonth(metric, 'plan', month - 1, ($event.target as HTMLInputElement).value)" @dblclick="openMonthDetail(metric, 'plan', month)" />
                <em>{{ metric.unit }}</em>
              </td>
              <td class="summary-cell">{{ formatValue(metric, metric.aggregation === 'sum' ? sum(metric.plan) : latest(metric.plan)) }}</td>
              <td class="muted">—</td><td class="action-cell" rowspan="2"><button type="button" title="编辑指标" @click="openMetric(metric)"><el-icon><EditPen /></el-icon></button></td>
            </tr>
            <tr class="actual-row">
              <td class="sticky type-col"><span class="row-type actual">实际</span></td>
              <td v-for="month in 12" :key="month" :class="['month-cell', { current: month === activeMonth, empty: metric.actual[month - 1] === null }]">
                <input :value="inputValue(metric, metric.actual[month - 1])" inputmode="decimal" placeholder="—" @change="updateMonth(metric, 'actual', month - 1, ($event.target as HTMLInputElement).value)" @dblclick="openMonthDetail(metric, 'actual', month)" />
                <em>{{ metric.unit }}</em><i v-if="metric.notes?.[month]" title="已填写工作说明"></i>
              </td>
              <td class="summary-cell actual-value">{{ formatValue(metric, metricActual(metric)) }}</td>
              <td><span class="achievement" :class="achievementTone(metric)">{{ metricAchievement(metric) }}%</span></td>
            </tr>
          </tbody>
        </table>
      </div>
      <footer class="matrix-footer"><span><el-icon><InfoFilled /></el-icon>单击数字直接修改；双击月份单元格可填写当月工作说明和数据依据。</span><b>数据实时写入统一台账，并通过版本号避免多人编辑互相覆盖。</b></footer>
    </section>

    <ManagementDetailLedger :active-year="activeYear" :active-month="activeMonth" />

    <Teleport to="body"><Transition name="drawer"><div v-if="detailOpen" class="drawer-layer"><button class="drawer-mask" aria-label="关闭" @click="detailOpen=false"></button><aside class="detail-drawer">
      <header><div><span>MONTHLY EVIDENCE</span><h2>{{ editingMetric?.name }}</h2><p>{{ editingMonth }}月 · {{ editingKind === 'plan' ? '计划值' : '实际值' }}</p></div><button type="button" @click="detailOpen=false"><el-icon><Close /></el-icon></button></header>
      <div class="drawer-body">
        <label><span>填报数值</span><div class="value-input"><input v-model="detailValue" type="number" step="any" /><i>{{ editingMetric?.unit }}</i></div></label>
        <label><span>工作说明 / 口径备注</span><textarea v-model="detailNote" rows="7" placeholder="说明本月完成事项、统计口径或未达成原因"></textarea></label>
        <label><span>数据依据</span><input v-model="detailSource" placeholder="例如：案件台账、整改台账或业务部门反馈" /></label>
        <button class="upload-zone" type="button"><el-icon><UploadFilled /></el-icon><strong>上传证明材料</strong><small>后端接入后支持 Excel、Word、PDF 和图片</small></button>
      </div>
      <footer><button type="button" @click="detailOpen=false">取消</button><button class="save" type="button" @click="saveMonthDetail">保存填报</button></footer>
    </aside></div></Transition></Teleport>
    <Transition name="toast"><div v-if="toast" class="page-toast"><el-icon><CircleCheck /></el-icon>{{ toast }}</div></Transition>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { CircleCheck, Close, Download, EditPen, InfoFilled, Plus, UploadFilled } from '@element-plus/icons-vue'
import ManagementDetailLedger from '@/components/management/ManagementDetailLedger.vue'
import ExcelImportWizard from '@/components/import/ExcelImportWizard.vue'
import { managementRepository, type ManagementMetric } from '@/api/management'

type ModuleName = '监察' | '审计' | '数字化'
type Aggregation = 'sum' | 'latest'
interface Metric {
  id: string; module: ModuleName; name: string; annualTarget: number; unit: string; aggregation: Aggregation
  plan: Array<number | null>; actual: Array<number | null>; notes?: Record<number, string>; sources?: Record<number, string>; monthVersions?:Record<number,number>
}
interface ModuleTab { label: string; value: 'all' | ModuleName; count: number }
const emptyTail = (values: number[], length = 12) => [...values, ...Array(Math.max(0, length - values.length)).fill(null)]
const seedMetrics: Metric[] = [
  { id: 'monitor-cases', module: '监察', name: '案件调查完成数', annualTarget: 80, unit: '起', aggregation: 'sum', plan: [3,2,3,8,8,8,8,8,8,8,8,8], actual: emptyTail([4,3,5,6,8,9,6,8,7,6]) },
  { id: 'monitor-direct', module: '监察', name: '直接挽损金额', annualTarget: 3000000, unit: '元', aggregation: 'sum', plan: Array(12).fill(250000), actual: emptyTail([123060.29,99500,98606.44,270700,158939,184932,80379.43,258569.638,595849.188,575721.428]) },
  { id: 'monitor-saving', module: '监察', name: '降本挽损金额', annualTarget: 500000, unit: '元', aggregation: 'sum', plan: Array(12).fill(41666.67), actual: emptyTail([0,0,0,270000,0,488960.76,0,0,0,0]) },
  { id: 'audit-coverage', module: '审计', name: '一级事业部审计覆盖率', annualTarget: 100, unit: '%', aggregation: 'latest', plan: [20,30,40,50,60,70,80,84.6,90,95,100,100], actual: emptyTail([25,58,58,58,69,76.9,76.9,84.6,85]) },
  { id: 'audit-close', module: '审计', name: '关键业务风险关闭率', annualTarget: 85, unit: '%', aggregation: 'latest', plan: Array(12).fill(85), actual: emptyTail([85,95,95,96.9,95,95,85.7,84.9,86]) },
  { id: 'audit-recovery', module: '审计', name: '审计挽损金额', annualTarget: 3500000, unit: '元', aggregation: 'sum', plan: Array(12).fill(291666.67), actual: emptyTail([398476.27,0,50000,0,1000000,452585,394923.88,144202.21,218057.71]) },
  { id: 'digital-projects', module: '数字化', name: '数字化项目交付数', annualTarget: 24, unit: '项', aggregation: 'sum', plan: Array(12).fill(2), actual: emptyTail([2,2,2,2,2,2,2,2,2,2]) }
]

const metrics = ref<Metric[]>([])
const activeYear = ref('2026')
const activeMonth = ref(10)
const activeModule = ref<'all' | ModuleName>('all')
const detailOpen = ref(false)
const editingMetric = ref<Metric | null>(null)
const editingKind = ref<'plan' | 'actual'>('actual')
const editingMonth = ref(1)
const detailValue = ref('')
const detailNote = ref('')
const detailSource = ref('')
const toast = ref('')
const importOpen=ref(false)
let toastTimer: number | undefined

const filteredMetrics = computed(() => activeModule.value === 'all' ? metrics.value : metrics.value.filter(item => item.module === activeModule.value))
const modules = computed<ModuleTab[]>(() => [
  { label: '全部指标', value: 'all', count: metrics.value.length },
  ...(['监察','审计','数字化'] as ModuleName[]).map(value => ({ label: value, value, count: metrics.value.filter(item => item.module === value).length }))
])
const achievedCount = computed(() => filteredMetrics.value.filter(item => Number(metricAchievement(item)) >= 100).length)
const averageAchievement = computed(() => filteredMetrics.value.length ? Math.round(filteredMetrics.value.reduce((total, item) => total + Math.min(100, Number(metricAchievement(item))), 0) / filteredMetrics.value.length) : 0)
const reportedCount = computed(() => filteredMetrics.value.filter(item => item.actual[activeMonth.value - 1] !== null).length)
const currentPeriod=computed(()=>`${activeYear.value}-${String(activeMonth.value).padStart(2,'0')}`)

function fromApi(item:ManagementMetric):Metric{const plan=Array<number|null>(12).fill(null),actual=Array<number|null>(12).fill(null),notes:Record<number,string>={},sources:Record<number,string>={},monthVersions:Record<number,number>={};Object.values(item.months||{}).forEach(value=>{const month=Number(value.period.slice(5));plan[month-1]=value.planValue;actual[month-1]=value.actualValue;notes[month]=value.note;sources[month]=value.source;monthVersions[month]=value.version});return{id:item.id,module:item.module as ModuleName,name:item.name,annualTarget:item.annualTarget,unit:item.unit,aggregation:item.aggregation,plan,actual,notes,sources,monthVersions}}
async function loadMetrics(){try{const response=await managementRepository.metrics(activeYear.value);metrics.value=response.data.map(fromApi)}catch{notify('部门指标加载失败，请稍后重试')}}
function sum(values: Array<number | null>) { return values.reduce<number>((total, value) => total + Number(value || 0), 0) }
function latest(values: Array<number | null>) { const available = values.filter((value): value is number => value !== null); return available.at(-1) ?? 0 }
function metricActual(metric: Metric) { return metric.aggregation === 'sum' ? sum(metric.actual) : latest(metric.actual) }
function metricAchievement(metric: Metric) { return metric.annualTarget ? (metricActual(metric) / metric.annualTarget * 100).toFixed(1) : '0.0' }
function achievementTone(metric: Metric) { const value = Number(metricAchievement(metric)); return value >= 100 ? 'success' : value >= 80 ? 'good' : value >= 60 ? 'warning' : 'danger' }
function formatValue(metric: Metric, value: number) { if (metric.unit === '%') return `${Number(value).toFixed(value % 1 ? 1 : 0)}%`; if (metric.unit === '元') return `¥${Math.round(value).toLocaleString('zh-CN')}`; return `${Number(value).toLocaleString('zh-CN')}${metric.unit}` }
function inputValue(metric: Metric, value: number | null) { if (value === null) return ''; return Number(value).toFixed(metric.unit === '元' && value % 1 ? 2 : value % 1 ? 1 : 0) }
function moduleTone(module: ModuleName) { return module === '监察' ? 'monitor' : module === '审计' ? 'audit' : 'digital' }
async function updateMonth(metric: Metric, kind: 'plan' | 'actual', index: number, value: string) { const month=index+1;const next=value.trim()===''?null:Number(value);try{const response=await managementRepository.saveMetricMonth(metric.id,`${activeYear.value}-${String(month).padStart(2,'0')}`,{version:metric.monthVersions?.[month],[kind==='plan'?'planValue':'actualValue']:next});metric[kind][index]=next;metric.monthVersions||={};metric.monthVersions[month]=response.data.version;notify(`${month}月${kind==='plan'?'计划':'实际'}值已保存`)}catch{notify('保存失败，数据可能已被其他人更新，请刷新后重试')} }
function openMonthDetail(metric: Metric, kind: 'plan' | 'actual', month: number) { editingMetric.value = metric; editingKind.value = kind; editingMonth.value = month; detailValue.value = String(metric[kind][month - 1] ?? ''); detailNote.value = metric.notes?.[month] || ''; detailSource.value = metric.sources?.[month] || ''; detailOpen.value = true }
async function saveMonthDetail() { if (!editingMetric.value) return; const metric=editingMetric.value,month=editingMonth.value,value=detailValue.value===''?null:Number(detailValue.value);try{const response=await managementRepository.saveMetricMonth(metric.id,`${activeYear.value}-${String(month).padStart(2,'0')}`,{version:metric.monthVersions?.[month],[editingKind.value==='plan'?'planValue':'actualValue']:value,note:detailNote.value,source:detailSource.value});metric[editingKind.value][month-1]=value;metric.notes||={};metric.sources||={};metric.monthVersions||={};metric.notes[month]=detailNote.value;metric.sources[month]=detailSource.value;metric.monthVersions[month]=response.data.version;detailOpen.value=false;notify('月度数值和工作说明已保存')}catch{notify('保存失败，请刷新后重试')} }
function openMetric(metric: Metric) { notify(`“${metric.name}”指标配置将在系统参数阶段接入`) }
function addMetric() { notify('新增指标需要配置统计方式和年度目标，将在后端数据字典接入后开放') }
function notify(message: string) { toast.value = message; window.clearTimeout(toastTimer); toastTimer = window.setTimeout(() => toast.value = '', 2600) }
async function handleImportCompleted(){await loadMetrics();notify('导入结果已同步到年度矩阵')}
watch(activeYear,loadMetrics)
onMounted(loadMetrics)
function exportCsv() {
  const rows = [['模块','指标','维度',...Array.from({length:12},(_,i)=>`${i+1}月`),'汇总','达成率']]
  filteredMetrics.value.forEach(metric => { rows.push([metric.module,metric.name,'计划',...metric.plan.map(v=>String(v ?? '')),String(metric.aggregation === 'sum' ? sum(metric.plan) : latest(metric.plan)),'']); rows.push([metric.module,metric.name,'实际',...metric.actual.map(v=>String(v ?? '')),String(metricActual(metric)),`${metricAchievement(metric)}%`]) })
  const blob = new Blob([`\ufeff${rows.map(row=>row.map(v=>`"${v.replaceAll('"','""')}"`).join(',')).join('\n')}`],{type:'text/csv;charset=utf-8'}); const url=URL.createObjectURL(blob); const link=document.createElement('a'); link.href=url; link.download=`${activeYear.value}部门管理台账矩阵.csv`; link.click(); URL.revokeObjectURL(url)
}
</script>

<style scoped>
.matrix-page { max-width: 1800px; margin: 0 auto; padding: 28px 30px 42px; }.page-intro { display:flex;align-items:flex-end;justify-content:space-between;gap:20px;margin-bottom:20px }.page-intro p{margin:0 0 6px;color:var(--linsy-vitality-strong);font-size:11px;font-weight:800;letter-spacing:.16em}.page-intro h1{margin:0;color:var(--linsy-immersive-deep);font-size:28px;letter-spacing:-.04em}.page-intro span{display:block;max-width:760px;margin-top:7px;color:var(--color-text-secondary);font-size:11px;line-height:1.7}.intro-actions{display:flex;gap:8px}.intro-actions button{display:flex;align-items:center;gap:6px;padding:9px 13px;border:1px solid var(--color-border);border-radius:10px;font-size:12px;background:white;cursor:pointer}.intro-actions .primary{border-color:var(--linsy-immersive);color:white;background:var(--linsy-immersive)}
.summary-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:18px}.summary-grid article{padding:17px 18px;border:1px solid rgba(0,88,109,.055);border-radius:var(--radius-md);background:white;box-shadow:var(--shadow-card)}.summary-grid span,.summary-grid strong,.summary-grid small{display:block}.summary-grid span{color:var(--color-text-secondary);font-size:12px}.summary-grid strong{margin:5px 0 4px;font-size:21px}.summary-grid small{color:var(--color-text-tertiary);font-size:11px}
.import-panel{margin-bottom:18px}
.matrix-card{overflow:hidden;border:1px solid rgba(0,88,109,.07);border-radius:var(--radius-lg);background:white;box-shadow:var(--shadow-card)}.matrix-head{display:flex;align-items:center;justify-content:space-between;gap:20px;padding:21px 24px 17px}.matrix-head h2{margin:0;font-size:18px}.matrix-head p{margin:6px 0 0;color:var(--color-text-secondary);font-size:12px}.matrix-controls{display:flex;gap:8px}.matrix-controls label{display:flex;align-items:center;gap:7px;padding:0 9px;height:36px;border:1px solid var(--color-border);border-radius:10px;color:var(--color-text-secondary);font-size:12px}.matrix-controls select{border:0;outline:0;color:var(--color-text);background:transparent}.module-tabs{display:flex;align-items:center;gap:22px;padding:0 24px;border-top:1px solid var(--color-border);border-bottom:1px solid var(--color-border)}.module-tabs button{position:relative;display:flex;align-items:center;gap:5px;padding:12px 0;border:0;color:var(--color-text-secondary);font-size:11px;background:transparent;cursor:pointer}.module-tabs button.active{color:var(--linsy-immersive);font-weight:700}.module-tabs button.active::after{content:'';position:absolute;right:0;bottom:-1px;left:0;height:2px;background:var(--linsy-vitality-strong)}.module-tabs button span{padding:2px 5px;border-radius:6px;font-size:11px;background:var(--color-surface-soft)}.legend{display:flex;align-items:center;gap:5px;margin-left:auto;color:var(--color-text-tertiary);font-size:11px}.legend i{width:7px;height:7px;margin-left:8px;border-radius:50%}.legend .plan{background:#aab9bc}.legend .actual{background:var(--linsy-vitality-strong)}
.matrix-scroll{width:100%;overflow:auto}.matrix-scroll table{min-width:1560px;width:100%;border-collapse:separate;border-spacing:0;table-layout:fixed}.matrix-scroll th{height:44px;padding:0 8px;border-right:1px solid #eef3f2;border-bottom:1px solid var(--color-border);color:var(--color-text-secondary);font-size:11px;font-weight:600;text-align:center;background:#fbfdfc}.matrix-scroll td{height:46px;padding:0 7px;border-right:1px solid #eef3f2;border-bottom:1px solid #eef3f2;font-size:11px;text-align:center;background:white}.matrix-scroll tbody+tbody .plan-row td{border-top:5px solid #f5f8f7}.sticky{position:sticky;z-index:3;text-align:left!important}.module-col{left:0;width:82px}.metric-col{left:82px;width:210px}.type-col{left:292px;width:62px}.matrix-scroll th.sticky{z-index:5}.metric-col strong,.metric-col small{display:block}.metric-col strong{font-size:12px}.metric-col small{margin-top:4px;color:var(--color-text-tertiary);font-weight:400}.module-chip{display:inline-flex;padding:5px 8px;border-radius:8px}.module-chip.monitor{color:#bd7419;background:var(--color-warning-soft)}.module-chip.audit{color:var(--linsy-immersive);background:var(--linsy-immersive-soft)}.module-chip.digital{color:#6a5bc6;background:var(--color-purple-soft)}.row-type{display:inline-flex;padding:4px 7px;border-radius:7px}.row-type.plan{color:var(--color-text-secondary);background:#eff3f3}.row-type.actual{color:#078d77;background:var(--linsy-vitality-soft)}.month-cell{position:relative;width:82px}.month-cell.current{background:#f2fcf9}.month-cell input{width:60px;padding:6px 2px;border:1px solid transparent;border-radius:6px;outline:0;color:var(--color-text);font-size:11px;text-align:right;background:transparent}.month-cell input:hover,.month-cell input:focus{border-color:var(--linsy-vitality-strong);background:white}.month-cell em{margin-left:2px;color:var(--color-text-tertiary);font-size:11px;font-style:normal}.month-cell>i{position:absolute;top:7px;right:5px;width:5px;height:5px;border-radius:50%;background:var(--color-purple)}.month-cell.empty input::placeholder{color:#c7d1d1}.summary-cell{width:115px;font-weight:700}.actual-value{color:var(--linsy-immersive)}.muted{color:var(--color-text-tertiary)}.achievement{display:inline-flex;min-width:48px;justify-content:center;padding:5px 7px;border-radius:8px}.achievement.success{color:#078d77;background:var(--linsy-vitality-soft)}.achievement.good{color:#3579bd;background:var(--color-info-soft)}.achievement.warning{color:#bd7419;background:var(--color-warning-soft)}.achievement.danger{color:#d34f59;background:var(--color-danger-soft)}.action-cell{width:50px}.action-cell button{width:27px;height:27px;display:grid;place-items:center;margin:auto;border:0;border-radius:8px;color:var(--linsy-immersive);background:var(--linsy-immersive-soft);cursor:pointer}.matrix-footer{display:flex;justify-content:space-between;gap:20px;padding:12px 24px;color:var(--color-text-secondary);font-size:11px;background:#fbfdfc}.matrix-footer span{display:flex;align-items:center;gap:6px}.matrix-footer b{color:var(--color-text-tertiary);font-weight:400}
.drawer-layer{position:fixed;inset:0;z-index:200}.drawer-mask{position:absolute;inset:0;width:100%;border:0;background:rgba(0,38,47,.3);backdrop-filter:blur(3px)}.detail-drawer{position:absolute;inset:0 0 0 auto;width:min(520px,100vw);display:flex;flex-direction:column;background:#f7faf9;box-shadow:-20px 0 60px rgba(0,50,62,.18)}.detail-drawer>header{display:flex;align-items:flex-start;justify-content:space-between;padding:24px 26px 20px;color:white;background:linear-gradient(135deg,var(--linsy-immersive-deep),var(--linsy-immersive))}.detail-drawer header span{color:var(--linsy-vitality);font-size:11px;font-weight:800;letter-spacing:.16em}.detail-drawer h2{margin:6px 0;font-size:20px}.detail-drawer header p{margin:0;color:rgba(255,255,255,.65);font-size:12px}.detail-drawer header button{width:34px;height:34px;display:grid;place-items:center;border:1px solid rgba(255,255,255,.2);border-radius:10px;color:white;background:rgba(255,255,255,.08);cursor:pointer}.drawer-body{flex:1;padding:22px;overflow-y:auto}.drawer-body label{display:block;margin-bottom:17px}.drawer-body label>span{display:block;margin-bottom:7px;color:var(--color-text-secondary);font-size:12px;font-weight:600}.drawer-body input,.drawer-body textarea{width:100%;padding:11px;border:1px solid var(--color-border);border-radius:9px;outline:0;color:var(--color-text);font:inherit;font-size:11px;background:white}.drawer-body input:focus,.drawer-body textarea:focus{border-color:var(--linsy-vitality-strong);box-shadow:0 0 0 3px rgba(58,239,208,.12)}.value-input{display:flex;align-items:center;gap:7px}.value-input i{color:var(--color-text-secondary);font-size:12px;font-style:normal}.upload-zone{width:100%;display:grid;place-items:center;gap:6px;padding:23px;border:1px dashed #b6ccca;border-radius:12px;color:var(--linsy-immersive);background:var(--color-surface-soft);cursor:pointer}.upload-zone small{color:var(--color-text-tertiary);font-size:11px}.detail-drawer>footer{display:flex;justify-content:flex-end;gap:8px;padding:15px 20px;border-top:1px solid var(--color-border);background:white}.detail-drawer>footer button{padding:9px 16px;border:1px solid var(--color-border);border-radius:9px;background:white;cursor:pointer}.detail-drawer>footer .save{border-color:var(--linsy-immersive);color:white;background:var(--linsy-immersive)}.page-toast{position:fixed;z-index:300;right:28px;bottom:28px;display:flex;align-items:center;gap:7px;padding:12px 15px;border-radius:11px;color:white;font-size:11px;background:var(--linsy-immersive-deep);box-shadow:var(--shadow-float)}.toast-enter-active,.toast-leave-active,.drawer-enter-active,.drawer-leave-active{transition:var(--motion)}.toast-enter-from,.toast-leave-to,.drawer-enter-from,.drawer-leave-to{opacity:0}.drawer-enter-from .detail-drawer,.drawer-leave-to .detail-drawer{transform:translateX(100%)}
.page-intro p{font-size:11px}.page-intro h1{font-size:32px}.page-intro span{font-size:14px}.intro-actions button{min-height:40px;font-size:13px}.summary-grid span{font-size:13px}.summary-grid strong{font-size:25px}.summary-grid small{font-size:12px}.matrix-head h2{font-size:22px}.matrix-head p,.matrix-controls label,.module-tabs button{font-size:13px}.matrix-controls label{height:40px}.module-tabs button span,.legend{font-size:11px}.matrix-scroll table{min-width:1950px}.matrix-scroll th{height:50px;font-size:13px}.matrix-scroll td{height:54px;font-size:13px}.module-col{width:90px}.metric-col{left:90px;width:235px}.type-col{left:325px;width:70px}.metric-col strong{font-size:13px}.metric-col small{font-size:11px}.month-cell{width:98px}.month-cell input{width:72px;font-size:13px}.month-cell em{font-size:12px}.matrix-footer{font-size:12px}.detail-drawer header span{font-size:11px}.detail-drawer h2{font-size:24px}.detail-drawer header p,.drawer-body label>span,.value-input i,.upload-zone small{font-size:13px}.drawer-body input,.drawer-body textarea,.detail-drawer>footer button{font-size:13px}.page-toast{font-size:13px}
@media(max-width:980px){.summary-grid{grid-template-columns:repeat(2,1fr)}.matrix-head{align-items:flex-start;flex-direction:column}.matrix-footer{flex-direction:column}}
@media(max-width:700px){.matrix-page{padding:20px 16px 32px}.page-intro{align-items:flex-start;flex-direction:column}.intro-actions{width:100%}.intro-actions button{flex:1;justify-content:center}.summary-grid{gap:9px}.summary-grid article{padding:13px}.matrix-head,.module-tabs{padding-right:16px;padding-left:16px}.legend{display:none}}
</style>
