<template>
  <div class="plan-page">
    <header class="page-intro">
      <div>
        <p>MONTHLY PRIORITY PLAN</p>
        <h1>月度重点工作计划</h1>
        <span>按模块、项目和具体计划分层管理，在线维护交付标准、责任协同、双周评价、进度风险和支持需求。</span>
      </div>
      <div class="header-actions">
        <div class="period-control">
          <button type="button" aria-label="上一个月" @click="changeMonth(-1)">‹</button>
          <strong>{{ periodLabel }}</strong>
          <button type="button" aria-label="下一个月" @click="changeMonth(1)">›</button>
        </div>
        <button class="secondary" type="button" @click="copyPrevious">复制上月未完成</button>
        <button class="secondary" type="button" @click="importOpen=!importOpen">{{ importOpen?'收起导入':'导入原计划' }}</button>
        <button class="primary" type="button" @click="openCreate()"><el-icon><Plus /></el-icon>新增计划</button>
      </div>
    </header>

    <section class="summary-grid" aria-label="月度计划概览">
      <article class="summary-main">
        <div><span>本月重点工作</span><strong>{{ currentRows.length }}</strong><small>覆盖 {{ moduleStats.length }} 个业务模块</small></div>
        <div class="completion-ring" :style="{ '--ring': `${completionRate * 3.6}deg` }"><b>{{ completionRate }}%</b><small>完成率</small></div>
      </article>
      <article><span>推进中</span><strong>{{ statusCount('active') }}</strong><small>{{ averageProgress }}% 平均进度</small></article>
      <article><span>未开始</span><strong>{{ statusCount('pending') }}</strong><small>需要明确启动安排</small></article>
      <article><span>跨月 / 已逾期</span><strong>{{ overdueRows.length }}</strong><small class="danger">{{ dueSoonCount }} 项临近截止</small></article>
      <article><span>需要支持</span><strong>{{ supportRows.length }}</strong><small>待管理者协调处理</small></article>
    </section>

    <ExcelImportWizard v-if="importOpen" class="import-panel" template-code="monthly-priority-plan" template-file-name="重点工作计划导入模板.xlsx" title="导入月度重点工作计划" description="可直接上传现用《YYYY年M月重点工作计划》工作簿。按工作表识别月份，模块/一级项目空行自动继承；确认入库后覆盖对应月份计划。" commit-text="确认导入月度计划" :context="{period:currentPeriod,year:activeYear}" @completed="handleImportCompleted" @rolled-back="handleImportCompleted" />

    <section class="module-strip">
      <button v-for="module in moduleStats" :key="module.name" type="button" :class="['module-card', module.key, { active: moduleFilter === module.name }]" @click="toggleModule(module.name)">
        <span>{{ module.name }}</span><strong>{{ module.total }}</strong><small>{{ module.active }} 项推进中 · {{ module.pending }} 项未开始</small>
        <div><i :style="{ width: `${module.progress}%` }"></i></div><em>{{ module.progress }}%</em>
      </button>
      <button v-if="moduleFilter" class="clear-module" type="button" @click="moduleFilter = ''">查看全部模块</button>
    </section>

    <section class="workbench">
      <header class="workbench-head">
        <div>
          <h2>{{ periodLabel }}重点工作</h2>
          <p>数据口径来源于手工表：模块、一级项目、二级计划、交付标准、担责人、协助人、起止时间、状态、备注与支持需求。</p>
        </div>
        <div class="workbench-tools">
          <el-input
            v-model="keyword"
            :prefix-icon="Search"
            placeholder="搜索项目、计划、人员或交付物"
            clearable
            style="width: 260px"
          />
          <el-select
            v-model="statusFilter"
            filterable
            placeholder="全部状态"
            style="width: 146px"
            aria-label="状态筛选"
          >
            <el-option label="全部状态" value="all" />
            <el-option v-for="item in statusOptions" :key="item.value" :label="item.label" :value="item.value" />
          </el-select>
          <div class="view-switch" aria-label="视图切换">
            <button v-for="item in views" :key="item.value" type="button" :class="{ active: activeView === item.value }" @click="activeView = item.value">{{ item.icon }} {{ item.label }}</button>
          </div>
        </div>
      </header>

      <div class="filter-row">
        <button v-for="item in quickFilters" :key="item.value" type="button" :class="{ active: quickFilter === item.value }" @click="quickFilter = item.value">{{ item.label }}<b>{{ item.count }}</b></button>
        <span>当前显示 {{ filteredRows.length }} 条</span>
      </div>

      <div v-if="activeView === 'matrix'" class="matrix-view">
        <section v-for="group in groupedRows" :key="group.module" class="module-group">
          <header :class="moduleKey(group.module)"><div><span>{{ group.module }}</span><strong>{{ group.rows.length }} 项计划</strong></div><p>平均进度 {{ moduleProgress(group.rows) }}%</p></header>
          <div class="plan-table-wrap">
            <table>
              <thead><tr><th class="seq">序号</th><th>一级项目</th><th class="plan-col">二级计划</th><th class="deliverable">交付标准</th><th>担责人</th><th>协助人</th><th>开始时间</th><th>结束时间</th><th>状态</th><th>进度</th><th>双周评价</th><th class="notes">备注 / 支持</th><th>操作</th></tr></thead>
              <tbody>
                <tr v-for="plan in group.rows" :key="plan.id" :class="{ overdue: isOverdue(plan), risk: plan.status === 'risk' }">
                  <td class="seq">{{ plan.sequence }}</td>
                  <td><strong>{{ plan.primaryProject }}</strong></td>
                  <td class="plan-col"><button class="plan-name" type="button" @click="openPlan(plan)">{{ plan.secondaryPlan }}</button><em v-if="isCarryOver(plan)">跨月结转</em></td>
                  <td class="deliverable">{{ plan.deliverable }}</td>
                  <td><span class="person">{{ plan.owner }}</span></td>
                  <td>{{ plan.collaborators }}</td>
                  <td>{{ displayDate(plan.startDate) }}</td>
                  <td :class="{ 'date-danger': isOverdue(plan) }">{{ displayDate(plan.endDate) }}</td>
                  <td><el-select v-model="plan.status" class="status-select" :class="plan.status" @change="quickSave(plan)" filterable style="width:100%"><el-option v-for="item in statusOptions" :key="item.value" :label="item.label" :value="item.value" /></el-select></td>
                  <td><div class="progress-cell"><div><i :style="{ width: `${plan.progress}%` }"></i></div><span>{{ plan.progress }}%</span></div></td>
                  <td><div class="review-dots"><i :class="reviewTone(plan.review1Status)">1</i><i :class="reviewTone(plan.review2Status)">2</i><span>{{ reviewSummary(plan) }}</span></div></td>
                  <td class="notes"><p>{{ plan.notes || '—' }}</p><em v-if="plan.supportNeeded">需支持：{{ plan.supportNeeded }}</em></td>
                  <td><button class="edit-action" type="button" @click="openPlan(plan)"><el-icon><EditPen /></el-icon>更新</button></td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      </div>

      <div v-else-if="activeView === 'board'" class="board-view">
        <section v-for="column in boardColumns" :key="column.value" class="board-column">
          <header><div><i :class="column.value"></i><strong>{{ column.label }}</strong></div><b>{{ column.rows.length }}</b></header>
          <div class="board-list">
            <button v-for="plan in column.rows" :key="plan.id" type="button" class="board-card" @click="openPlan(plan)">
              <span><em :class="moduleKey(plan.module)">{{ plan.module }}</em><b>{{ plan.sequence }}</b></span>
              <strong>{{ plan.secondaryPlan }}</strong>
              <p>{{ plan.deliverable }}</p>
              <div class="board-progress"><i :style="{ width: `${plan.progress}%` }"></i></div>
              <footer><span class="person">{{ plan.owner }}</span><em :class="{ danger: isOverdue(plan) }">{{ displayDate(plan.endDate) }}</em><b>{{ plan.progress }}%</b></footer>
              <small v-if="plan.supportNeeded">需要支持：{{ plan.supportNeeded }}</small>
            </button>
            <button class="add-card" type="button" @click="openCreate(column.value)">＋ 在此状态下新增</button>
          </div>
        </section>
      </div>

      <div v-else class="timeline-view">
        <header><div class="timeline-label">计划事项</div><div class="week-head"><span>第1周</span><span>第2周</span><span>第3周</span><span>第4周</span><span>第5周</span></div></header>
        <section v-for="group in groupedRows" :key="group.module">
          <h3 :class="moduleKey(group.module)">{{ group.module }} · {{ group.rows.length }}项</h3>
          <button v-for="plan in group.rows" :key="plan.id" type="button" class="timeline-row" @click="openPlan(plan)">
            <div class="timeline-label"><strong>{{ plan.secondaryPlan }}</strong><span>{{ plan.owner }} · {{ displayDate(plan.endDate) }}</span></div>
            <div class="day-grid"><i v-for="day in daysInMonth" :key="day" :class="{ week: day === 8 || day === 15 || day === 22 || day === 29 }"></i><span :class="[moduleKey(plan.module), { overdue: isOverdue(plan) }]" :style="timelineStyle(plan)"><b>{{ plan.progress }}%</b></span></div>
          </button>
        </section>
      </div>
    </section>

    <Teleport to="body">
      <Transition name="drawer">
        <div v-if="draft" class="drawer-layer" @keydown.esc="closeDrawer">
          <button class="drawer-mask" type="button" aria-label="关闭计划面板" @click="closeDrawer"></button>
          <aside class="plan-drawer" role="dialog" aria-modal="true" :aria-label="draft.id ? '编辑月度计划' : '新增月度计划'">
            <header>
              <div><span>{{ draft.id ? draft.code : 'NEW MONTHLY PLAN' }}</span><h2>{{ draft.id ? '更新重点工作计划' : '新增重点工作计划' }}</h2><p>{{ periodLabel }} · 双周执行滚动评价</p></div>
              <button type="button" aria-label="关闭" @click="closeDrawer">×</button>
            </header>
            <div class="drawer-body">
              <section class="drawer-section">
                <div class="section-title"><h3>计划结构</h3><span>对应原表的模块和项目层级</span></div>
                <div class="form-grid">
                  <label><span>模块 *</span><el-select v-model="draft.module" filterable style="width:100%"><el-option label="数字化" value="数字化" /><el-option label="监察" value="监察" /><el-option label="审计" value="审计" /></el-select></label>
                  <label><span>状态 *</span><el-select v-model="draft.status" filterable style="width:100%"><el-option v-for="item in statusOptions" :key="item.value" :label="item.label" :value="item.value" /></el-select></label>
                  <label class="wide"><span>一级项目 *</span><input v-model="draft.primaryProject" /></label>
                  <label class="wide"><span>二级计划 *</span><textarea v-model="draft.secondaryPlan" rows="3"></textarea></label>
                  <label class="wide"><span>交付标准 *</span><textarea v-model="draft.deliverable" rows="3"></textarea></label>
                </div>
              </section>
              <section class="drawer-section">
                <div class="section-title"><h3>责任与时间</h3><span>明确主责、协同和完成节点</span></div>
                <div class="form-grid">
                  <label><span>担责人 *</span><input v-model="draft.owner" /></label>
                  <label><span>协助人</span><input v-model="draft.collaborators" /></label>
                  <label><span>开始时间</span><input v-model="draft.startDate" type="date" /></label>
                  <label><span>结束时间</span><input v-model="draft.endDate" type="date" /></label>
                  <label class="wide progress-input"><span>当前进度 {{ draft.progress }}%</span><input v-model.number="draft.progress" type="range" min="0" max="100" step="5" /></label>
                </div>
              </section>
              <section class="drawer-section review-section">
                <div class="section-title"><h3>双周执行滚动评价</h3><span>保留每次评价内容和状态变化</span></div>
                <article><header><strong>第一次评价</strong><el-select v-model="draft.review1Status" filterable style="width:100%"><el-option label="待评价" value="pending" /><el-option label="正常" value="normal" /><el-option label="有风险" value="risk" /><el-option label="已完成" value="completed" /></el-select></header><textarea v-model="draft.review1" rows="3" placeholder="记录前半月进展、结果和问题"></textarea></article>
                <article><header><strong>第二次评价</strong><el-select v-model="draft.review2Status" filterable style="width:100%"><el-option label="待评价" value="pending" /><el-option label="正常" value="normal" /><el-option label="有风险" value="risk" /><el-option label="已完成" value="completed" /></el-select></header><textarea v-model="draft.review2" rows="3" placeholder="记录后半月进展和月末复盘"></textarea></article>
              </section>
              <section class="drawer-section">
                <div class="section-title"><h3>备注与支持</h3><span>管理者关注与协调事项</span></div>
                <div class="form-grid"><label class="wide"><span>执行备注</span><textarea v-model="draft.notes" rows="3"></textarea></label><label class="wide"><span>需要的支持</span><textarea v-model="draft.supportNeeded" rows="3" placeholder="填写需要跨部门或管理者协调的事项"></textarea></label></div>
                <button class="upload-zone" type="button" @click="notify('附件上传将在文件服务接入后启用')">＋ 上传计划附件、交付物或证明材料</button>
              </section>
            </div>
            <footer><button type="button" @click="closeDrawer">取消</button><button type="button" @click="saveDraft(false)">保存草稿</button><button class="submit" type="button" @click="saveDraft(true)">保存计划</button></footer>
          </aside>
        </div>
      </Transition>
    </Teleport>
    <Transition name="toast"><div v-if="toast" class="page-toast"><el-icon><CircleCheck /></el-icon>{{ toast }}</div></Transition>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { CircleCheck, EditPen, Plus, Search } from '@element-plus/icons-vue'
import ExcelImportWizard from '@/components/import/ExcelImportWizard.vue'
import { managementRepository } from '@/api/management'

type PlanStatus = 'pending' | 'active' | 'risk' | 'completed' | 'overdue'
type ReviewStatus = 'pending' | 'normal' | 'risk' | 'completed'
interface MonthlyPlan { id:string; code:string; month:string; sequence:number; module:string; primaryProject:string; secondaryPlan:string; deliverable:string; owner:string; collaborators:string; startDate:string; endDate:string; actualCompletionDate?:string; status:PlanStatus; progress:number; notes:string; supportNeeded:string; review1Status:ReviewStatus; review1:string; review2Status:ReviewStatus; review2:string; version:number; updatedAt:string }

const statusOptions:{label:string;value:PlanStatus}[]=[{label:'未开始',value:'pending'},{label:'进行中',value:'active'},{label:'存在风险',value:'risk'},{label:'已完成',value:'completed'},{label:'已延期',value:'overdue'}]
const views=[{label:'分组明细',value:'matrix',icon:'▦'},{label:'状态看板',value:'board',icon:'▥'},{label:'计划排期',value:'timeline',icon:'▤'}]
const rows=ref<MonthlyPlan[]>([])
const activeYear=ref(2026),activeMonth=ref(11),activeView=ref('matrix'),moduleFilter=ref(''),statusFilter=ref('all'),quickFilter=ref('all'),keyword=ref(''),draft=ref<MonthlyPlan|null>(null),toast=ref('')
const importOpen=ref(false)
let toastTimer:number|undefined
const currentPeriod=computed(()=>`${activeYear.value}-${String(activeMonth.value).padStart(2,'0')}`)
const periodLabel=computed(()=>`${activeYear.value}年${activeMonth.value}月`)
const currentRows=computed(()=>rows.value.filter(row=>row.month===currentPeriod.value))
const completedCount=computed(()=>statusCount('completed'))
const completionRate=computed(()=>currentRows.value.length?Math.round(completedCount.value/currentRows.value.length*100):0)
const averageProgress=computed(()=>currentRows.value.length?Math.round(currentRows.value.reduce((sum,row)=>sum+row.progress,0)/currentRows.value.length):0)
const overdueRows=computed(()=>currentRows.value.filter(isOverdue))
const supportRows=computed(()=>currentRows.value.filter(row=>row.supportNeeded.trim()))
const dueSoonCount=computed(()=>currentRows.value.filter(row=>{const days=daysUntil(row.endDate);return row.status!=='completed'&&days>=0&&days<=7}).length)
const moduleStats=computed(()=>['数字化','监察','审计'].map(name=>{const list=currentRows.value.filter(row=>row.module===name);return {name,key:moduleKey(name),total:list.length,active:list.filter(row=>row.status==='active').length,pending:list.filter(row=>row.status==='pending').length,progress:moduleProgress(list)}}).filter(item=>item.total))
const quickFilters=computed(()=>[{label:'全部计划',value:'all',count:currentRows.value.length},{label:'我担责的',value:'mine',count:currentRows.value.filter(row=>row.owner==='行歌').length},{label:'跨月结转',value:'carry',count:currentRows.value.filter(isCarryOver).length},{label:'临近截止',value:'due',count:dueSoonCount.value},{label:'需要支持',value:'support',count:supportRows.value.length}])
const filteredRows=computed(()=>currentRows.value.filter(row=>{
  if(moduleFilter.value&&row.module!==moduleFilter.value)return false
  if(statusFilter.value!=='all'&&row.status!==statusFilter.value)return false
  if(keyword.value&&!`${row.primaryProject}${row.secondaryPlan}${row.deliverable}${row.owner}${row.collaborators}`.toLowerCase().includes(keyword.value.toLowerCase()))return false
  if(quickFilter.value==='mine'&&row.owner!=='行歌')return false
  if(quickFilter.value==='carry'&&!isCarryOver(row))return false
  if(quickFilter.value==='due'&&!(daysUntil(row.endDate)>=0&&daysUntil(row.endDate)<=7&&row.status!=='completed'))return false
  if(quickFilter.value==='support'&&!row.supportNeeded.trim())return false
  return true
}))
const groupedRows=computed(()=>['数字化','监察','审计'].map(module=>({module,rows:filteredRows.value.filter(row=>row.module===module)})).filter(group=>group.rows.length))
const boardColumns=computed(()=>statusOptions.map(item=>({...item,rows:filteredRows.value.filter(row=>row.status===item.value)})).filter(item=>item.rows.length||['pending','active','completed'].includes(item.value)))
const daysInMonth=computed(()=>new Date(activeYear.value,activeMonth.value,0).getDate())

function statusCount(status:PlanStatus){return currentRows.value.filter(row=>row.status===status).length}
function moduleKey(module:string){return module==='数字化'?'digital':module==='监察'?'inspection':'audit'}
function moduleProgress(list:MonthlyPlan[]){return list.length?Math.round(list.reduce((sum,row)=>sum+row.progress,0)/list.length):0}
function isCarryOver(plan:MonthlyPlan){return /^\d{4}-\d{2}-\d{2}$/.test(plan.startDate)&&!plan.startDate.startsWith(currentPeriod.value)}
function isOverdue(plan:MonthlyPlan){if(plan.status==='completed'||!/^\d{4}-\d{2}-\d{2}$/.test(plan.endDate))return false;return new Date(`${plan.endDate}T23:59:59`).getTime()<new Date().getTime()}
function daysUntil(date:string){if(!/^\d{4}-\d{2}-\d{2}$/.test(date))return 999;return Math.ceil((new Date(`${date}T23:59:59`).getTime()-new Date().getTime())/86400000)}
function displayDate(date:string){if(!date)return '—';if(!/^\d{4}-\d{2}-\d{2}$/.test(date))return date;const [,month,day]=date.split('-');return `${Number(month)}月${Number(day)}日`}
function reviewTone(status:ReviewStatus){return status==='completed'?'completed':status==='normal'?'normal':status==='risk'?'risk':'pending'}
function reviewSummary(plan:MonthlyPlan){if(plan.review2Status!=='pending')return plan.review2Status==='risk'?'二评有风险':'二评已完成';if(plan.review1Status!=='pending')return plan.review1Status==='risk'?'一评有风险':'等待二评';return '待评价'}
function timelineStyle(plan:MonthlyPlan){const start=plan.startDate.startsWith(currentPeriod.value)?Number(plan.startDate.slice(-2)):1;const end=plan.endDate.startsWith(currentPeriod.value)?Number(plan.endDate.slice(-2)):daysInMonth.value;return {gridColumn:`${Math.max(1,start)} / ${Math.min(daysInMonth.value,end)+1}`}}
async function loadRows(){try{rows.value=(await managementRepository.monthlyPlans(currentPeriod.value)).data as MonthlyPlan[]}catch{notify('月度计划加载失败，请稍后重试')}}
function notify(message:string){toast.value=message;window.clearTimeout(toastTimer);toastTimer=window.setTimeout(()=>toast.value='',2600)}
function toggleModule(module:string){moduleFilter.value=moduleFilter.value===module?'':module}
async function quickSave(plan:MonthlyPlan){if(plan.status==='completed')plan.progress=100;try{const response=await managementRepository.updateMonthlyPlan(plan.id,{version:plan.version,status:plan.status,progress:plan.progress});Object.assign(plan,response.data);notify('计划状态已更新')}catch{notify('保存失败，计划可能已被他人更新');await loadRows()}}
function openPlan(plan:MonthlyPlan){draft.value={...plan}}
function openCreate(status:PlanStatus='pending'){draft.value={id:'',code:'',month:currentPeriod.value,sequence:currentRows.value.length+1,module:moduleFilter.value||'审计',primaryProject:'',secondaryPlan:'',deliverable:'',owner:'',collaborators:'',startDate:`${currentPeriod.value}-01`,endDate:`${currentPeriod.value}-${String(daysInMonth.value).padStart(2,'0')}`,status,progress:status==='completed'?100:0,notes:'',supportNeeded:'',review1Status:'pending',review1:'',review2Status:'pending',review2:'',version:1,updatedAt:'刚刚'}}
function closeDrawer(){draft.value=null}
async function saveDraft(submit:boolean){if(!draft.value)return;if(!draft.value.primaryProject||!draft.value.secondaryPlan||!draft.value.deliverable||!draft.value.owner){notify('请先填写一级项目、二级计划、交付标准和担责人');return}if(draft.value.status==='completed')draft.value.progress=100;try{if(draft.value.id)await managementRepository.updateMonthlyPlan(draft.value.id,{...draft.value,version:draft.value.version});else await managementRepository.createMonthlyPlan({...draft.value,status:submit?draft.value.status:'pending'});draft.value=null;await loadRows();notify(submit?'月度计划已保存并记录操作日志':'计划草稿已保存')}catch{notify('保存失败，请检查必填项或刷新后重试')}}
async function copyPrevious(){try{const result=(await managementRepository.copyPreviousPlans(currentPeriod.value)).data;await loadRows();notify(result.createdCount?`已结转 ${result.createdCount} 项上月未完成计划`:'没有需要结转的新计划')}catch{notify('复制上月计划失败，请稍后重试')}}
async function handleImportCompleted(){await loadRows();notify('导入结果已同步到当前月份')}
function changeMonth(offset:number){let month=activeMonth.value+offset,year=activeYear.value;if(month<1){month=12;year--}if(month>12){month=1;year++}activeMonth.value=month;activeYear.value=year;moduleFilter.value='';quickFilter.value='all'}
watch(currentPeriod,loadRows)
onMounted(loadRows)
</script>

<style scoped>
.import-panel{margin-bottom:15px}
.plan-page{max-width:1800px;margin:0 auto;padding:28px 30px 48px;color:var(--color-text)}button,input,select,textarea{font:inherit}.page-intro{display:flex;align-items:flex-end;justify-content:space-between;gap:22px;margin-bottom:20px}.page-intro p{margin:0 0 6px;color:var(--linsy-vitality-strong);font-size:12px;font-weight:800;letter-spacing:.16em}.page-intro h1{margin:0;color:var(--linsy-immersive-deep);font-size:34px;letter-spacing:-.04em}.page-intro>div>span{display:block;max-width:850px;margin-top:7px;color:var(--color-text-secondary);font-size:15px;line-height:1.7}.header-actions{display:flex;align-items:center;gap:8px}.header-actions>button{display:inline-flex;align-items:center;gap:6px;height:40px;padding:0 14px;border:1px solid var(--color-border);border-radius:10px;color:var(--linsy-immersive);background:white;cursor:pointer}.header-actions .primary{border-color:var(--linsy-immersive);color:white;background:var(--linsy-immersive)}.period-control{display:flex;align-items:center;height:40px;border:1px solid #bcded8;border-radius:10px;background:white}.period-control button{width:34px;height:100%;border:0;color:var(--linsy-immersive);font-size:22px;background:transparent;cursor:pointer}.period-control strong{min-width:118px;text-align:center;font-size:13px}.summary-grid{display:grid;grid-template-columns:1.35fr repeat(4,1fr);gap:13px;margin-bottom:15px}.summary-grid article{min-height:112px;padding:18px;border:1px solid rgba(0,88,109,.06);border-radius:16px;background:white;box-shadow:var(--shadow-card)}.summary-grid span,.summary-grid strong,.summary-grid small{display:block}.summary-grid span{color:var(--color-text-secondary);font-size:13px}.summary-grid strong{margin:7px 0 5px;font-size:28px}.summary-grid small{color:var(--color-text-tertiary);font-size:11px}.summary-grid small.danger{color:#d65f61}.summary-main{display:flex;align-items:center;justify-content:space-between;color:white!important;background:linear-gradient(135deg,#00495b,#006c79)!important}.summary-main span,.summary-main small{color:rgba(255,255,255,.65)!important}.summary-main strong{font-size:32px}.completion-ring{--ring:0deg;width:76px;height:76px;display:grid;place-content:center;border-radius:50%;text-align:center;background:radial-gradient(circle at center,#00586d 0 58%,transparent 59%),conic-gradient(#3aefd0 var(--ring),rgba(255,255,255,.16) 0)}.completion-ring b{font-size:17px}.completion-ring small{font-size:11px!important}.module-strip{display:grid;grid-template-columns:repeat(3,1fr) auto;gap:10px;margin-bottom:15px}.module-card{position:relative;padding:15px 16px;border:1px solid var(--color-border);border-radius:14px;color:var(--color-text);text-align:left;background:white;cursor:pointer}.module-card.active{border-color:var(--linsy-vitality-strong);box-shadow:0 0 0 3px rgba(58,239,208,.11)}.module-card span,.module-card strong,.module-card small{display:block}.module-card span{font-size:11px;font-weight:700}.module-card strong{margin:5px 0 3px;font-size:22px}.module-card small{color:var(--color-text-tertiary);font-size:12px}.module-card>div{height:5px;margin-top:12px;overflow:hidden;border-radius:99px;background:#edf3f2}.module-card>div i{display:block;height:100%;border-radius:99px;background:var(--linsy-vitality-strong)}.module-card>em{position:absolute;right:16px;bottom:10px;color:var(--color-text-tertiary);font-size:11px;font-style:normal}.module-card.digital{border-left:4px solid #29cbb0}.module-card.inspection{border-left:4px solid #8c7dd8}.module-card.audit{border-left:4px solid #efb84b}.clear-module{padding:0 13px;border:1px dashed #b8cfcb;border-radius:13px;color:var(--linsy-immersive);font-size:11px;background:transparent;cursor:pointer}.workbench{overflow:hidden;border:1px solid var(--color-border);border-radius:18px;background:white;box-shadow:var(--shadow-card)}.workbench-head{display:flex;align-items:flex-start;justify-content:space-between;gap:20px;padding:19px 21px 14px}.workbench-head h2{margin:0;font-size:19px}.workbench-head p{max-width:720px;margin:4px 0 0;color:var(--color-text-tertiary);font-size:11px;line-height:1.5}.workbench-tools{display:flex;align-items:center;gap:7px}.search-box{display:flex;align-items:center;gap:6px;width:260px;padding:8px 10px;border:1px solid var(--color-border);border-radius:9px;color:var(--color-text-tertiary)}.search-box input{width:100%;border:0;outline:0}.workbench-tools>select{height:36px;padding:0 9px;border:1px solid var(--color-border);border-radius:9px;outline:0;background:white}.view-switch{display:flex;padding:3px;border-radius:9px;background:#f1f6f5}.view-switch button{padding:6px 8px;border:0;border-radius:7px;color:var(--color-text-secondary);font-size:12px;background:transparent;cursor:pointer}.view-switch button.active{color:var(--linsy-immersive);font-weight:700;background:white;box-shadow:0 2px 7px rgba(0,60,72,.08)}.filter-row{display:flex;align-items:center;gap:5px;padding:0 21px 14px;border-bottom:1px solid var(--color-border)}.filter-row button{padding:6px 9px;border:0;border-radius:8px;color:var(--color-text-secondary);font-size:12px;background:#f4f7f6;cursor:pointer}.filter-row button.active{color:var(--linsy-immersive);background:var(--linsy-vitality-soft)}.filter-row b{margin-left:4px}.filter-row>span{margin-left:auto;color:var(--color-text-tertiary);font-size:12px}.matrix-view{padding:14px}.module-group{margin-bottom:14px;border:1px solid var(--color-border);border-radius:13px;overflow:hidden}.module-group>header{display:flex;align-items:center;justify-content:space-between;padding:10px 13px;border-left:4px solid #29cbb0;background:#f3fbf9}.module-group>header.inspection{border-left-color:#8c7dd8;background:#f7f5fc}.module-group>header.audit{border-left-color:#efb84b;background:#fffaf0}.module-group>header span{font-size:13px;font-weight:800}.module-group>header strong{margin-left:8px;color:var(--color-text-tertiary);font-size:12px;font-weight:500}.module-group>header p{margin:0;color:var(--color-text-secondary);font-size:12px}.plan-table-wrap{overflow-x:auto}.plan-table-wrap table{width:100%;min-width:1760px;border-collapse:collapse}.plan-table-wrap th,.plan-table-wrap td{padding:10px 9px;border-bottom:1px solid #edf1f0;text-align:left;vertical-align:middle;font-size:12px;line-height:1.45}.plan-table-wrap th{position:sticky;top:0;z-index:2;color:var(--color-text-secondary);font-weight:600;background:#fafcfb}.plan-table-wrap tr:last-child td{border-bottom:0}.plan-table-wrap tr.overdue{background:#fff8f7}.plan-table-wrap tr.risk{background:#fffaf0}.plan-table-wrap .seq{width:44px;text-align:center}.plan-table-wrap .plan-col{min-width:260px}.plan-table-wrap .deliverable{min-width:210px}.plan-table-wrap .notes{min-width:230px}.plan-name{border:0;color:var(--color-text);text-align:left;font-weight:700;background:transparent;cursor:pointer}.plan-col>em{display:block;width:max-content;margin-top:4px;padding:2px 5px;border-radius:5px;color:#b75d4f;font-size:11px;font-style:normal;background:#ffeae5}.person{display:inline-grid;place-items:center;min-width:28px;height:28px;padding:0 7px;border-radius:9px;color:var(--linsy-immersive);font-size:11px;font-weight:700;background:var(--linsy-vitality-soft)}.date-danger{color:#cc5e5e;font-weight:700}.status-select{padding:5px 7px;border:0;border-radius:7px;outline:0;font-size:11px}.status-select.pending{color:#667b80;background:#edf2f2}.status-select.active{color:#a66b08;background:#fff0cb}.status-select.risk,.status-select.overdue{color:#be5555;background:#ffe4e4}.status-select.completed{color:#16816f;background:#dff8f1}.progress-cell{display:flex;align-items:center;gap:6px}.progress-cell>div{width:60px;height:5px;overflow:hidden;border-radius:99px;background:#e8efee}.progress-cell i{display:block;height:100%;border-radius:99px;background:var(--linsy-vitality-strong)}.progress-cell span{font-size:11px}.review-dots{display:flex;align-items:center;gap:4px}.review-dots i{width:20px;height:20px;display:grid;place-items:center;border-radius:50%;font-size:11px;font-style:normal}.review-dots i.pending{color:#75878a;background:#e8eeee}.review-dots i.normal{color:#08705f;background:#d9f6ef}.review-dots i.risk{color:#b95555;background:#ffe0e0}.review-dots i.completed{color:white;background:#22a88f}.review-dots span{margin-left:2px;color:var(--color-text-tertiary);font-size:11px}.notes p{margin:0}.notes>em{display:block;margin-top:4px;color:#c46c4d;font-size:11px;font-style:normal}.edit-action{display:inline-flex;align-items:center;gap:3px;border:0;color:var(--linsy-immersive);font-size:11px;background:transparent;cursor:pointer}.board-view{display:grid;grid-template-columns:repeat(4,minmax(250px,1fr));gap:11px;overflow-x:auto;padding:14px;background:#f7faf9}.board-column{min-width:250px;padding:10px;border-radius:13px;background:#edf3f2}.board-column>header{display:flex;align-items:center;justify-content:space-between;padding:3px 3px 10px}.board-column>header>div{display:flex;align-items:center;gap:6px}.board-column>header i{width:8px;height:8px;border-radius:50%;background:#a6b3b5}.board-column>header i.active{background:#eeb94d}.board-column>header i.completed{background:#30b69e}.board-column>header i.risk,.board-column>header i.overdue{background:#de6868}.board-column>header strong{font-size:12px}.board-column>header b{font-size:12px}.board-list{display:grid;gap:8px}.board-card{padding:12px;border:1px solid var(--color-border);border-radius:11px;color:var(--color-text);text-align:left;background:white;cursor:pointer}.board-card>span{display:flex;justify-content:space-between}.board-card>span em{padding:2px 5px;border-radius:5px;font-size:11px;font-style:normal;background:#e2f8f2}.board-card>span em.inspection{background:#eeeafd}.board-card>span em.audit{background:#fff0cb}.board-card>span b{color:var(--color-text-tertiary);font-size:11px}.board-card>strong{display:block;margin:8px 0 5px;font-size:11px;line-height:1.4}.board-card>p{height:30px;overflow:hidden;margin:0;color:var(--color-text-secondary);font-size:11px;line-height:1.5}.board-progress{height:4px;margin:10px 0;overflow:hidden;border-radius:99px;background:#e7efed}.board-progress i{display:block;height:100%;background:var(--linsy-vitality-strong)}.board-card footer{display:flex;align-items:center;gap:6px}.board-card footer em{margin-left:auto;color:var(--color-text-tertiary);font-size:11px;font-style:normal}.board-card footer em.danger{color:#c85858}.board-card footer b{font-size:11px}.board-card>small{display:block;margin-top:8px;padding-top:7px;border-top:1px dashed #ead7c0;color:#b96a42;font-size:11px}.add-card{padding:9px;border:1px dashed #b6cac7;border-radius:9px;color:var(--linsy-immersive);font-size:11px;background:transparent;cursor:pointer}.timeline-view{padding:14px 18px 22px}.timeline-view>header,.timeline-row{display:grid;grid-template-columns:300px minmax(700px,1fr)}.timeline-view>header{position:sticky;top:0;z-index:2;color:var(--color-text-tertiary);font-size:11px;background:white}.week-head{display:grid;grid-template-columns:repeat(5,1fr);padding:9px 0}.week-head span{text-align:center}.timeline-view section h3{margin:8px 0;padding:8px 10px;border-left:3px solid #29cbb0;color:var(--linsy-immersive-deep);font-size:11px;background:#f3f9f8}.timeline-view section h3.inspection{border-color:#8c7dd8}.timeline-view section h3.audit{border-color:#efb84b}.timeline-row{width:100%;align-items:center;padding:0;border:0;border-bottom:1px solid #edf1f0;color:var(--color-text);text-align:left;background:white;cursor:pointer}.timeline-label{padding:9px 10px}.timeline-label strong,.timeline-label span{display:block}.timeline-label strong{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12px}.timeline-label span{margin-top:3px;color:var(--color-text-tertiary);font-size:11px}.day-grid{position:relative;display:grid;grid-template-columns:repeat(30,1fr);height:44px;align-items:center}.day-grid>i{height:100%;border-left:1px solid #f4f6f6}.day-grid>i.week{border-left-color:#d8e2e0}.day-grid>span{z-index:1;height:15px;display:flex;align-items:center;justify-content:flex-end;padding-right:4px;border-radius:99px;background:#42cbb4}.day-grid>span.inspection{background:#9b8cdd}.day-grid>span.audit{background:#efbe5f}.day-grid>span.overdue{background:#df7373}.day-grid b{color:white;font-size:7px}.drawer-layer{position:fixed;inset:0;z-index:300}.drawer-mask{position:absolute;inset:0;width:100%;border:0;background:rgba(0,37,46,.32);backdrop-filter:blur(3px)}.plan-drawer{position:absolute;inset:0 0 0 auto;width:min(690px,100vw);display:flex;flex-direction:column;background:#f6f9f8;box-shadow:-20px 0 60px rgba(0,50,62,.18)}.plan-drawer>header{display:flex;align-items:flex-start;justify-content:space-between;padding:22px 25px;color:white;background:linear-gradient(135deg,#00495b,#006c79)}.plan-drawer>header span{color:var(--linsy-vitality);font-size:12px;font-weight:800;letter-spacing:.14em}.plan-drawer h2{margin:5px 0;font-size:23px}.plan-drawer header p{margin:0;color:rgba(255,255,255,.65);font-size:11px}.plan-drawer>header button{width:34px;height:34px;border:1px solid rgba(255,255,255,.2);border-radius:9px;color:white;font-size:20px;background:rgba(255,255,255,.08);cursor:pointer}.drawer-body{flex:1;overflow-y:auto;padding:17px}.drawer-section{margin-bottom:12px;padding:17px;border:1px solid var(--color-border);border-radius:13px;background:white}.section-title{display:flex;align-items:baseline;justify-content:space-between;margin-bottom:14px}.section-title h3{margin:0;font-size:15px}.section-title span{color:var(--color-text-tertiary);font-size:12px}.form-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:13px}.form-grid label.wide{grid-column:1/-1}.form-grid label>span{display:block;margin-bottom:5px;color:var(--color-text-secondary);font-size:11px}.form-grid input,.form-grid select,.form-grid textarea,.review-section textarea,.review-section select{width:100%;padding:10px;border:1px solid var(--color-border);border-radius:8px;outline:0;background:#fbfdfc;resize:vertical}.progress-input input{padding:0;accent-color:var(--linsy-immersive)}.review-section article{margin-top:9px;padding:12px;border-radius:10px;background:#f5f8f7}.review-section article header{display:flex;align-items:center;justify-content:space-between;margin-bottom:8px}.review-section article strong{font-size:11px}.review-section select{width:auto;padding:5px 8px}.upload-zone{width:100%;margin-top:12px;padding:12px;border:1px dashed #b3cbc7;border-radius:9px;color:var(--linsy-immersive);font-size:12px;background:#f5faf9;cursor:pointer}.plan-drawer>footer{display:flex;justify-content:flex-end;gap:8px;padding:14px 18px;border-top:1px solid var(--color-border);background:white}.plan-drawer>footer button{min-width:88px;padding:9px 13px;border:1px solid var(--color-border);border-radius:9px;background:white;cursor:pointer}.plan-drawer>footer .submit{border-color:var(--linsy-immersive);color:white;background:var(--linsy-immersive)}.drawer-enter-active,.drawer-leave-active{transition:opacity var(--motion)}.drawer-enter-active .plan-drawer,.drawer-leave-active .plan-drawer{transition:transform var(--motion)}.drawer-enter-from,.drawer-leave-to{opacity:0}.drawer-enter-from .plan-drawer,.drawer-leave-to .plan-drawer{transform:translateX(100%)}.page-toast{position:fixed;z-index:400;right:28px;bottom:28px;display:flex;align-items:center;gap:7px;padding:13px 16px;border-radius:11px;color:white;font-size:13px;background:var(--linsy-immersive-deep);box-shadow:var(--shadow-float)}.toast-enter-active,.toast-leave-active{transition:var(--motion)}.toast-enter-from,.toast-leave-to{opacity:0;transform:translateY(10px)}
@media(max-width:1300px){.summary-grid{grid-template-columns:repeat(3,1fr)}.summary-main{grid-row:span 2}.workbench-head{align-items:stretch;flex-direction:column}.workbench-tools{flex-wrap:wrap}.search-box{flex:1}.board-view{grid-template-columns:repeat(3,minmax(250px,1fr))}}
@media(max-width:900px){.plan-page{padding:20px 16px 36px}.page-intro{align-items:flex-start;flex-direction:column}.header-actions{width:100%;flex-wrap:wrap}.period-control{flex:1}.summary-grid{grid-template-columns:repeat(2,1fr)}.summary-main{grid-row:auto}.module-strip{grid-template-columns:1fr}.clear-module{padding:10px}.workbench-tools{align-items:stretch;flex-direction:column}.search-box{width:100%}.view-switch button{flex:1}.timeline-view{overflow-x:auto}.timeline-view>header,.timeline-row{min-width:1000px}.board-view{grid-template-columns:repeat(4,260px)}}
@media(max-width:600px){.page-intro h1{font-size:29px}.header-actions>button{flex:1}.summary-grid{gap:8px}.summary-grid article{min-height:100px;padding:14px}.workbench-head{padding:16px}.filter-row{overflow-x:auto;padding:0 16px 12px}.filter-row button{white-space:nowrap}.filter-row>span{display:none}.matrix-view{padding:9px}.plan-drawer>header{padding:19px}.drawer-body{padding:10px}.drawer-section{padding:14px}.form-grid{grid-template-columns:1fr}.form-grid label.wide{grid-column:auto}}
</style>
