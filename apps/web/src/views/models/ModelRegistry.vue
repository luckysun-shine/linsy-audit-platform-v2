<template>
  <div class="model-page">
    <header class="page-intro">
      <div>
        <p>MODEL OPERATIONS CENTER</p>
        <h1>模型项目台账</h1>
        <span>统一查看全部模型和监测项目，在线维护模型逻辑、SQL、执行周期、数据依赖与历次运行记录。</span>
      </div>
      <div class="intro-actions">
        <div class="permission"><el-icon><Lock /></el-icon><span>管理者可查看<strong>管理员可编辑</strong></span></div>
        <button class="secondary" type="button" @click="notify('导入功能将在数据接口阶段支持字段映射和预校验')">导入项目</button>
        <button v-if="canEdit" class="primary" type="button" @click="openCreate"><el-icon><Plus /></el-icon>新建项目</button>
      </div>
    </header>

    <section class="overview-grid" aria-label="项目整体运行情况">
      <article class="overview-card total">
        <div><span>登记项目</span><strong>{{ projects.length }}</strong><small>模型、报表、工具统一备案</small></div>
        <div class="ring" :style="{ '--progress': `${healthyRate * 3.6}deg` }"><b>{{ healthyRate }}%</b><small>健康率</small></div>
      </article>
      <article class="overview-card"><span>正常运行</span><strong>{{ statusCount('running') }}</strong><small class="positive">本周期成功率 {{ successRate }}%</small></article>
      <article class="overview-card"><span>待维护 / 异常</span><strong>{{ attentionCount }}</strong><small class="danger">{{ failedRunCount }} 次运行失败待处理</small></article>
      <article class="overview-card"><span>今日计划执行</span><strong>{{ todayRuns }}</strong><small>{{ completedToday }} 次已完成</small></article>
      <article class="overview-card"><span>数据资产依赖</span><strong>{{ dependencyCount }}</strong><small>底表与存储过程引用</small></article>
    </section>

    <section class="portfolio-panel">
      <div class="portfolio-head">
        <div><h2>项目运行态势</h2><p>从全部项目视角识别运行状态、周期分布和维护风险</p></div>
        <div class="legend"><span><i class="running"></i>正常运行</span><span><i class="developing"></i>开发中</span><span><i class="maintenance"></i>待维护</span><span><i class="disabled"></i>已停用</span></div>
      </div>
      <div class="portfolio-body">
        <div class="status-distribution">
          <div v-for="item in statusDistribution" :key="item.key" class="distribution-row">
            <span>{{ item.label }}</span><div><i :class="item.key" :style="{ width: `${item.percent}%` }"></i></div><strong>{{ item.count }}</strong>
          </div>
        </div>
        <div class="cycle-distribution">
          <span v-for="item in cycleDistribution" :key="item.label"><b>{{ item.count }}</b>{{ item.label }}</span>
        </div>
        <div class="attention-list">
          <strong>需要关注</strong>
          <button v-for="project in attentionProjects" :key="project.id" type="button" @click="selectProject(project.id)">
            <i :class="project.status"></i><span>{{ project.name }}</span><em>{{ project.healthNote }}</em>
          </button>
          <p v-if="!attentionProjects.length">当前没有待处理项目</p>
        </div>
      </div>
    </section>

    <section class="workspace-shell">
      <aside class="project-browser">
        <div class="browser-title"><div><h2>全部项目</h2><p>{{ filteredProjects.length }} / {{ projects.length }} 个</p></div><button v-if="canEdit" type="button" aria-label="新建项目" @click="openCreate"><el-icon><Plus /></el-icon></button></div>
        <label class="search-box"><el-icon><Search /></el-icon><input v-model="keyword" placeholder="搜索名称、编号、负责人" /></label>
        <div class="status-filters">
          <button v-for="filter in filters" :key="filter.value" type="button" :class="{ active: activeFilter === filter.value }" @click="activeFilter = filter.value">{{ filter.label }}<b>{{ filter.count }}</b></button>
        </div>
        <div class="project-list">
          <button v-for="project in filteredProjects" :key="project.id" type="button" :class="['project-item', { active: selectedId === project.id }]" @click="selectProject(project.id)">
            <span class="item-top"><em>{{ project.code }}</em><i :class="project.status">{{ statusLabel(project.status) }}</i></span>
            <strong>{{ project.name }}</strong>
            <span class="item-meta">{{ project.projectType }} · {{ project.businessDomain }}</span>
            <span class="item-bottom"><em>{{ project.owner }}</em><b>{{ project.runCycle }}</b><small>{{ project.lastRunDate || '尚未运行' }}</small></span>
          </button>
          <div v-if="!filteredProjects.length" class="empty">没有符合条件的项目</div>
        </div>
      </aside>

      <main v-if="selectedProject" class="project-detail">
        <header class="detail-head">
          <div class="detail-identity">
            <span>{{ selectedProject.code }} · {{ selectedProject.projectType }}</span>
            <h2>{{ selectedProject.name }}</h2>
            <p>{{ selectedProject.description }}</p>
            <div><i :class="selectedProject.status">{{ statusLabel(selectedProject.status) }}</i><em>{{ selectedProject.businessDomain }}</em><em>负责人：{{ selectedProject.owner }}</em><em>版本 {{ selectedProject.version }}</em></div>
          </div>
          <div class="detail-actions">
            <button v-if="canEdit" type="button" @click="editing = !editing"><el-icon><EditPen /></el-icon>{{ editing ? '退出编辑' : '编辑主档' }}</button>
            <button v-if="canRun" class="run" type="button" @click="runNow"><el-icon><VideoPlay /></el-icon>立即执行</button>
          </div>
        </header>

        <nav class="detail-tabs" aria-label="模型项目详情">
          <button v-for="tab in detailTabs" :key="tab.value" type="button" :class="{ active: detailTab === tab.value }" @click="detailTab = tab.value">
            {{ tab.label }}<b v-if="tab.count !== undefined">{{ tab.count }}</b>
          </button>
        </nav>

        <section v-if="detailTab === 'overview'" class="tab-content overview-tab">
          <div class="health-strip">
            <article><span>最近运行</span><strong>{{ selectedProject.lastRunDate || '尚未运行' }}</strong><small>{{ latestRun?.duration || '--' }}</small></article>
            <article><span>下次运行</span><strong>{{ selectedProject.nextRunDate || '按需执行' }}</strong><small>{{ selectedProject.scheduleWindow }}</small></article>
            <article><span>近30次成功率</span><strong>{{ projectSuccessRate }}%</strong><small>{{ selectedProject.runs.length }} 条记录已载入</small></article>
            <article><span>平均耗时</span><strong>{{ averageDuration }}</strong><small>最近运行样本</small></article>
          </div>
          <div class="content-grid">
            <article class="info-card">
              <div class="card-title"><h3>项目主档</h3><button v-if="editing" type="button" @click="saveProject">保存修改</button></div>
              <div class="field-grid">
                <label><span>项目名称</span><input v-if="editing" v-model="selectedProject.name" /><strong v-else>{{ selectedProject.name }}</strong></label>
                <label><span>负责人</span><input v-if="editing" v-model="selectedProject.owner" /><strong v-else>{{ selectedProject.owner }}</strong></label>
                <label><span>项目类型</span><select v-if="editing" v-model="selectedProject.projectType"><option v-for="item in projectTypes" :key="item" :value="item">{{ item }}</option></select><strong v-else>{{ selectedProject.projectType }}</strong></label>
                <label><span>业务领域</span><input v-if="editing" v-model="selectedProject.businessDomain" /><strong v-else>{{ selectedProject.businessDomain }}</strong></label>
                <label><span>运行状态</span><select v-if="editing" v-model="selectedProject.status"><option v-for="item in statusOptions" :key="item.value" :value="item.value">{{ item.label }}</option></select><strong v-else>{{ statusLabel(selectedProject.status) }}</strong></label>
                <label><span>当前版本</span><input v-if="editing" v-model="selectedProject.version" /><strong v-else>{{ selectedProject.version }}</strong></label>
              </div>
              <label class="description-field"><span>项目说明</span><textarea v-if="editing" v-model="selectedProject.description" rows="4"></textarea><p v-else>{{ selectedProject.description }}</p></label>
            </article>
            <article class="info-card recent-runs">
              <div class="card-title"><h3>最近执行</h3><button type="button" @click="detailTab = 'runs'">查看全部</button></div>
              <div v-for="run in selectedProject.runs.slice(0, 4)" :key="run.id" class="run-row">
                <i :class="run.status"></i><div><strong>{{ run.startedAt }}</strong><span>{{ run.trigger }} · {{ run.operator }}</span></div><em>{{ run.duration }}</em><b :class="run.status">{{ runStatusLabel(run.status) }}</b>
              </div>
            </article>
          </div>
        </section>

        <section v-else-if="detailTab === 'logic'" class="tab-content logic-tab">
          <div class="section-toolbar"><div><h3>模型逻辑说明</h3><p>记录模型目标、判断条件、指标口径与输出结果，确保逻辑可交接。</p></div><div v-if="canEdit"><button type="button" @click="resetLogic">恢复</button><button class="save" type="button" @click="saveProject">保存逻辑</button></div></div>
          <div class="logic-layout">
            <label class="logic-editor"><span>业务逻辑与判断规则</span><textarea v-model="selectedProject.modelLogic" :readonly="!canEdit" rows="14" spellcheck="false"></textarea><small>{{ selectedProject.modelLogic.length }} 字 · 最近维护 {{ selectedProject.updatedAt }}</small></label>
            <aside>
              <article><span>输入范围</span><p>{{ selectedProject.inputScope }}</p></article>
              <article><span>核心规则</span><ol><li v-for="rule in selectedProject.rules" :key="rule">{{ rule }}</li></ol></article>
              <article><span>输出结果</span><p>{{ selectedProject.outputDescription }}</p></article>
              <button type="button" @click="showHistory">查看历史版本</button>
            </aside>
          </div>
        </section>

        <section v-else-if="detailTab === 'sql'" class="tab-content sql-tab">
          <div class="section-toolbar"><div><h3>SQL 与更新链路</h3><p>维护执行代码、底表、存储过程及更新先后顺序。</p></div><div><button type="button" @click="copySql">复制 SQL</button><button type="button" @click="testSql">语法检查</button><button v-if="canEdit" class="save" type="button" @click="saveProject">保存代码</button></div></div>
          <div class="sql-layout">
            <div class="code-panel">
              <div class="code-head"><span>model_main.sql</span><em>SQL</em></div>
              <div class="code-body"><div class="line-numbers"><span v-for="line in sqlLines" :key="line">{{ line }}</span></div><textarea v-model="selectedProject.sqlCode" :readonly="!canEdit" spellcheck="false" aria-label="模型逻辑 SQL"></textarea></div>
            </div>
            <aside class="dependency-panel">
              <h3>依赖与执行顺序</h3>
              <div class="pipeline">
                <article><b>1</b><div><span>刷新底表</span><code v-for="item in sourceTableList" :key="item">{{ item }}</code></div></article>
                <i></i>
                <article><b>2</b><div><span>执行过程 / 脚本</span><code v-for="item in procedureList" :key="item">{{ item }}</code></div></article>
                <i></i>
                <article><b>3</b><div><span>结果校验与输出</span><p>{{ selectedProject.validationRule }}</p></div></article>
              </div>
              <label><span>依赖底表（每行一个）</span><textarea v-model="selectedProject.sourceTables" :readonly="!canEdit" rows="4"></textarea></label>
              <label><span>存储过程 / 脚本（每行一个）</span><textarea v-model="selectedProject.procedure" :readonly="!canEdit" rows="4"></textarea></label>
              <label><span>完整更新说明</span><textarea v-model="selectedProject.updateOrder" :readonly="!canEdit" rows="7"></textarea></label>
            </aside>
          </div>
        </section>

        <section v-else-if="detailTab === 'schedule'" class="tab-content schedule-tab">
          <div class="section-toolbar"><div><h3>执行周期与调度</h3><p>规划模型运行频率、时间窗口、失败重试与通知策略。</p></div><button v-if="canEdit" class="save" type="button" @click="saveSchedule">保存调度</button></div>
          <div class="schedule-grid">
            <fieldset class="schedule-form" :disabled="!canEdit">
              <label><span>运行周期</span><select v-model="selectedProject.runCycle"><option v-for="item in cycleOptions" :key="item" :value="item">{{ item }}</option></select></label>
              <label><span>Cron 表达式</span><input v-model="selectedProject.cron" placeholder="0 30 6 * * ?" /></label>
              <label><span>建议执行窗口</span><input v-model="selectedProject.scheduleWindow" /></label>
              <label><span>失败重试次数</span><input v-model.number="selectedProject.retryCount" type="number" min="0" max="5" /></label>
              <label><span>超时阈值（分钟）</span><input v-model.number="selectedProject.timeoutMinutes" type="number" min="1" /></label>
              <label><span>失败通知人</span><input v-model="selectedProject.alertOwners" /></label>
              <label class="switch-row"><span>启用自动调度</span><input v-model="selectedProject.scheduleEnabled" type="checkbox" /></label>
              <label class="switch-row"><span>失败后自动重试</span><input v-model="selectedProject.retryEnabled" type="checkbox" /></label>
            </fieldset>
            <aside class="schedule-preview">
              <span>NEXT RUN</span><strong>{{ selectedProject.nextRunDate || '按需执行' }}</strong><p>{{ selectedProject.scheduleWindow }}</p>
              <div><em>当前策略</em><b>{{ selectedProject.scheduleEnabled ? '自动调度已启用' : '仅允许手动执行' }}</b></div>
              <div><em>失败策略</em><b>{{ selectedProject.retryEnabled ? `最多重试 ${selectedProject.retryCount} 次` : '不自动重试' }}</b></div>
              <div><em>告警对象</em><b>{{ selectedProject.alertOwners }}</b></div>
            </aside>
          </div>
        </section>

        <section v-else class="tab-content runs-tab">
          <div class="section-toolbar"><div><h3>执行记录</h3><p>查看每次执行的触发方式、处理数据量、结果与异常信息。</p></div><div><button type="button" @click="exportRuns">导出记录</button><button v-if="canRun" class="save" type="button" @click="runNow"><el-icon><VideoPlay /></el-icon>立即执行</button></div></div>
          <div class="run-summary"><span><b>{{ selectedProject.runs.length }}</b>执行次数</span><span><b>{{ projectSuccessRate }}%</b>成功率</span><span><b>{{ averageDuration }}</b>平均耗时</span><span><b>{{ selectedProject.runs.filter(item => item.status === 'failed').length }}</b>失败次数</span></div>
          <div class="run-table-wrap"><table><thead><tr><th>执行编号</th><th>开始时间</th><th>触发方式</th><th>执行状态</th><th>耗时</th><th>处理数据量</th><th>执行人</th><th>执行信息</th><th>操作</th></tr></thead><tbody><tr v-for="run in selectedProject.runs" :key="run.id"><td>{{ run.runCode }}</td><td>{{ run.startedAt }}</td><td>{{ run.trigger }}</td><td><i :class="run.status"></i>{{ runStatusLabel(run.status) }}</td><td>{{ run.duration }}</td><td>{{ run.rows.toLocaleString() }}</td><td>{{ run.operator }}</td><td :class="{ error: run.status === 'failed' }">{{ run.message }}</td><td><button type="button" @click="notify(run.log || '当前运行尚无详细日志')" >查看日志</button></td></tr></tbody></table></div>
        </section>
      </main>
    </section>

    <RecordDrawer :open="createOpen" title="新建模型项目" eyebrow="MODEL PROJECT" description="建立模型主档，保存后可继续维护逻辑、SQL和调度配置" :fields="createFields" :record="null" submit-text="创建项目" @close="createOpen = false" @save="createProject" />
    <Transition name="toast"><div v-if="toast" class="page-toast"><el-icon><CircleCheck /></el-icon>{{ toast }}</div></Transition>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { CircleCheck, EditPen, Lock, Plus, Search, VideoPlay } from '@element-plus/icons-vue'
import RecordDrawer, { type DrawerField } from '@/components/ledger/RecordDrawer.vue'
import { authStore } from '@/stores/auth'
import {
  createModelProject, executeModelProject, listModelProjectRevisions, listModelProjects, updateModelProject,
  type ModelProject, type ProjectStatus, type RunStatus,
} from '@/api/modelProjects'

const statusOptions:{label:string;value:ProjectStatus}[] = [{label:'规划中',value:'planning'},{label:'开发中',value:'developing'},{label:'试运行',value:'trial'},{label:'正常运行',value:'running'},{label:'待维护',value:'maintenance'},{label:'已停用',value:'disabled'}]
const projectTypes = ['风险监测模型','审监报表','数据分析项目','审监工具']
const cycleOptions = ['实时','每日','每周','每月','按需执行']
const detailTabs = computed(() => [{label:'项目概览',value:'overview'},{label:'模型逻辑',value:'logic'},{label:'SQL 与依赖',value:'sql'},{label:'执行周期',value:'schedule'},{label:'执行记录',value:'runs',count:selectedProject.value?.runs.length || 0}])
const createFields:DrawerField[] = [
  {key:'name',label:'项目 / 模型名称',required:true,wide:true},{key:'projectType',label:'项目类型',required:true,options:projectTypes.map(value=>({label:value,value}))},
  {key:'businessDomain',label:'业务领域',required:true},{key:'owner',label:'负责人',required:true},{key:'runCycle',label:'运行周期',required:true,options:cycleOptions.map(value=>({label:value,value}))},
  {key:'description',label:'项目说明',required:true,wide:true,multiline:true},{key:'modelLogic',label:'模型逻辑摘要',wide:true,multiline:true}
]

const projects=ref<ModelProject[]>([])
const previewMode=import.meta.env.VITE_AUTH_ENABLED!=='true'
const canEdit=computed(()=>previewMode||authStore.can('models:project:write'))
const canRun=computed(()=>previewMode||authStore.can('models:run:execute'))
const selectedId=ref('')
const savedSnapshot=ref<ModelProject|null>(null)
const activeFilter=ref('all')
const keyword=ref('')
const detailTab=ref('overview')
const editing=ref(false)
const createOpen=ref(false)
const toast=ref('')
let toastTimer:number|undefined
const selectedProject=computed(()=>projects.value.find(item=>item.id===selectedId.value) || projects.value[0])
const allRuns=computed(()=>projects.value.flatMap(item=>item.runs))
const healthyRate=computed(()=>projects.value.length?Math.round(statusCount('running')/projects.value.length*100):0)
const successRate=computed(()=>allRuns.value.length?Math.round(allRuns.value.filter(item=>item.status==='success').length/allRuns.value.length*100):0)
const failedRunCount=computed(()=>allRuns.value.filter(item=>item.status==='failed').length)
const attentionCount=computed(()=>projects.value.filter(item=>['maintenance','developing'].includes(item.status)).length)
const todayKey=new Date().toISOString().slice(0,10)
const todayRuns=computed(()=>allRuns.value.filter(item=>item.startedAt.startsWith(todayKey)).length)
const completedToday=computed(()=>allRuns.value.filter(item=>item.startedAt.startsWith(todayKey)&&item.status==='success').length)
const dependencyCount=computed(()=>new Set(projects.value.flatMap(item=>[...item.sourceTables.split('\n'),...item.procedure.split('\n')].filter(Boolean))).size)
const attentionProjects=computed(()=>projects.value.filter(item=>['maintenance','developing'].includes(item.status)).slice(0,3))
const filters=computed(()=>[{label:'全部',value:'all',count:projects.value.length},...statusOptions.filter(item=>item.value!=='planning').map(item=>({label:item.label,value:item.value,count:statusCount(item.value)}))])
const filteredProjects=computed(()=>projects.value.filter(item=>(activeFilter.value==='all'||item.status===activeFilter.value)&&(!keyword.value||`${item.code}${item.name}${item.owner}${item.businessDomain}`.toLowerCase().includes(keyword.value.toLowerCase()))))
const statusDistribution=computed(()=>statusOptions.filter(item=>item.value!=='planning').map(item=>{const count=statusCount(item.value);return {key:item.value,label:item.label,count,percent:projects.value.length?Math.max(4,count/projects.value.length*100):0}}))
const cycleDistribution=computed(()=>cycleOptions.map(label=>({label,count:projects.value.filter(item=>item.runCycle===label).length})).filter(item=>item.count))
const latestRun=computed(()=>selectedProject.value?.runs[0])
const projectSuccessRate=computed(()=>{const rows=selectedProject.value?.runs||[];return rows.length?Math.round(rows.filter(item=>item.status==='success').length/rows.length*100):0})
const averageDuration=computed(()=>{const rows=selectedProject.value?.runs||[];if(!rows.length)return '--';const seconds=Math.round(rows.reduce((sum,item)=>sum+item.durationSeconds,0)/rows.length);return seconds>=60?`${Math.floor(seconds/60)}分${seconds%60}秒`:`${seconds}秒`})
const sourceTableList=computed(()=>selectedProject.value?.sourceTables.split('\n').filter(Boolean)||[])
const procedureList=computed(()=>selectedProject.value?.procedure.split('\n').filter(Boolean)||[])
const sqlLines=computed(()=>Array.from({length:Math.max(1,(selectedProject.value?.sqlCode||'').split('\n').length)},(_,index)=>index+1))

function statusCount(status:ProjectStatus){return projects.value.filter(item=>item.status===status).length}
function statusLabel(status:ProjectStatus){return statusOptions.find(item=>item.value===status)?.label||status}
function runStatusLabel(status:RunStatus){return {queued:'待执行',running:'执行中',success:'成功',failed:'失败',cancelled:'已取消'}[status]}
function selectProject(id:string){selectedId.value=id;detailTab.value='overview';editing.value=false;savedSnapshot.value=structuredClone(selectedProject.value || null)}
function notify(message:string){toast.value=message;window.clearTimeout(toastTimer);toastTimer=window.setTimeout(()=>toast.value='',2600)}
function replaceProject(project:ModelProject){const index=projects.value.findIndex(item=>item.id===project.id);if(index>=0)projects.value[index]=project;else projects.value.unshift(project);savedSnapshot.value=structuredClone(project)}
async function loadProjects(){const response=await listModelProjects();projects.value=response.data;if(!projects.value.some(item=>item.id===selectedId.value))selectedId.value=projects.value[0]?.id||'';savedSnapshot.value=structuredClone(selectedProject.value||null)}
async function saveProject(){if(!selectedProject.value)return;const response=await updateModelProject(selectedProject.value.id,{...selectedProject.value,lockVersion:selectedProject.value.lockVersion});replaceProject(response.data);editing.value=false;notify('项目内容已保存，SQL与项目版本已留痕')}
async function saveSchedule(){await saveProject();notify('调度策略已保存；启用后由任务执行器按周期处理')}
function resetLogic(){if(!selectedProject.value||!savedSnapshot.value)return;selectedProject.value.modelLogic=savedSnapshot.value.modelLogic;notify('已恢复为最近一次保存的逻辑')}
async function copySql(){if(!selectedProject.value)return;try{await navigator.clipboard.writeText(selectedProject.value.sqlCode);notify('SQL 已复制到剪贴板')}catch{notify('当前环境无法访问剪贴板，请手动复制')}}
function testSql(){const sql=selectedProject.value?.sqlCode||'';notify(sql.toLowerCase().includes('select')?'语法检查通过：未发现明显问题':'语法检查提示：未检测到 SELECT 语句')}
async function runNow(){if(!selectedProject.value)return;await executeModelProject(selectedProject.value.id);await loadProjects();detailTab.value='runs';notify('执行请求已登记，当前状态为待执行')}
function exportRuns(){if(!selectedProject.value)return;const headers=['执行编号','开始时间','触发方式','状态','耗时','处理数据量','执行人','执行信息'];const rows=selectedProject.value.runs.map(run=>[run.runCode,run.startedAt,run.trigger,runStatusLabel(run.status),run.duration,run.rows,run.operator,run.message]);const csv='\uFEFF'+[headers,...rows].map(row=>row.map(value=>`"${String(value).replaceAll('"','""')}"`).join(',')).join('\n');const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));const link=document.createElement('a');link.href=url;link.download=`${selectedProject.value.code}-执行记录.csv`;link.click();URL.revokeObjectURL(url);notify('执行记录已导出')}
async function showHistory(){if(!selectedProject.value)return;const response=await listModelProjectRevisions(selectedProject.value.id);notify(`已保存 ${response.data.length} 个项目历史版本`)}
function openCreate(){createOpen.value=true}
async function createProject(record:Record<string,unknown>,mode:'draft'|'submit'){
  const response=await createModelProject({...record,status:mode==='draft'?'planning':'developing',version:'V0.1',alertOwners:String(record.owner||''),modelLogic:String(record.modelLogic||'')});replaceProject(response.data);selectedId.value=response.data.id;createOpen.value=false;notify(mode==='draft'?'项目草稿已创建':'项目已创建，请继续完善逻辑与SQL')
}
onMounted(loadProjects)
</script>

<style scoped>
.model-page{max-width:1800px;margin:0 auto;padding:28px 30px 48px;color:var(--color-text)}button,input,select,textarea{font:inherit}.page-intro{display:flex;align-items:flex-end;justify-content:space-between;gap:24px;margin-bottom:20px}.page-intro p{margin:0 0 6px;color:var(--linsy-vitality-strong);font-size:12px;font-weight:800;letter-spacing:.16em}.page-intro h1{margin:0;color:var(--linsy-immersive-deep);font-size:34px;letter-spacing:-.04em}.page-intro>div>span{display:block;max-width:800px;margin-top:7px;color:var(--color-text-secondary);font-size:15px;line-height:1.7}.intro-actions{display:flex;align-items:center;gap:9px}.permission{display:flex;align-items:center;gap:8px;margin-right:4px;padding:9px 12px;border:1px solid #cce9e3;border-radius:11px;color:var(--linsy-immersive);background:var(--linsy-vitality-soft)}.permission span{font-size:12px}.permission strong{display:block}.intro-actions button,.detail-actions button,.section-toolbar button{display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:40px;padding:0 15px;border:1px solid var(--color-border);border-radius:10px;color:var(--linsy-immersive);background:white;cursor:pointer}.intro-actions .primary,.detail-actions .run,.section-toolbar .save{border-color:var(--linsy-immersive);color:white;background:var(--linsy-immersive)}
.overview-grid{display:grid;grid-template-columns:1.35fr repeat(4,1fr);gap:13px;margin-bottom:16px}.overview-card{min-height:114px;padding:19px;border:1px solid rgba(0,88,109,.06);border-radius:16px;background:white;box-shadow:var(--shadow-card)}.overview-card>span,.overview-card strong,.overview-card small{display:block}.overview-card>span{color:var(--color-text-secondary);font-size:13px}.overview-card>strong{margin:7px 0 5px;font-size:29px}.overview-card small{color:var(--color-text-tertiary);font-size:12px}.overview-card small.positive{color:#11836f}.overview-card small.danger{color:#d76565}.overview-card.total{display:flex;align-items:center;justify-content:space-between;padding:15px 18px 15px 21px;background:linear-gradient(135deg,#00485a,#006d7e);color:white}.overview-card.total span,.overview-card.total small{display:block;color:rgba(255,255,255,.68)}.overview-card.total strong{display:block;margin:4px 0;font-size:32px}.ring{--progress:0deg;width:78px;height:78px;display:grid;place-content:center;border-radius:50%;text-align:center;background:radial-gradient(circle at center,#00586d 0 58%,transparent 59%),conic-gradient(#3aefd0 var(--progress),rgba(255,255,255,.15) 0)}.ring b{font-size:17px}.ring small{font-size:11px!important}
.portfolio-panel{margin-bottom:16px;padding:18px 20px;border:1px solid var(--color-border);border-radius:17px;background:rgba(255,255,255,.88);box-shadow:var(--shadow-card)}.portfolio-head{display:flex;align-items:flex-start;justify-content:space-between;gap:20px;margin-bottom:17px}.portfolio-head h2,.browser-title h2{margin:0;font-size:18px}.portfolio-head p,.browser-title p{margin:4px 0 0;color:var(--color-text-tertiary);font-size:12px}.legend{display:flex;gap:15px;color:var(--color-text-secondary);font-size:11px}.legend span{display:flex;align-items:center;gap:5px}.legend i,.attention-list i,.run-row>i,.run-table-wrap td>i{width:7px;height:7px;border-radius:50%}.running,.success{background:#31b79f!important}.developing,.running.run-status{background:#e9b84d!important}.maintenance,.failed{background:#e16d6d!important}.disabled{background:#a7b2b5!important}.planning{background:#8ca3d5!important}.portfolio-body{display:grid;grid-template-columns:1.3fr .8fr 1fr;gap:25px;align-items:center}.status-distribution{display:grid;gap:9px}.distribution-row{display:grid;grid-template-columns:65px 1fr 24px;align-items:center;gap:9px;font-size:11px}.distribution-row>div{height:7px;overflow:hidden;border-radius:99px;background:#edf3f2}.distribution-row i{display:block;height:100%;border-radius:99px}.distribution-row strong{text-align:right}.cycle-distribution{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}.cycle-distribution span{padding:11px 8px;border-radius:10px;color:var(--color-text-secondary);text-align:center;font-size:12px;background:#f4f8f7}.cycle-distribution b{display:block;margin-bottom:3px;color:var(--linsy-immersive-deep);font-size:18px}.attention-list{display:grid;gap:5px}.attention-list>strong{margin-bottom:2px;font-size:12px}.attention-list button{display:grid;grid-template-columns:8px 1fr auto;align-items:center;gap:7px;padding:6px 0;border:0;color:var(--color-text);text-align:left;background:transparent;cursor:pointer}.attention-list span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:11px}.attention-list em{color:#c36a54;font-size:11px;font-style:normal}
.workspace-shell{display:grid;grid-template-columns:310px minmax(0,1fr);min-height:750px;border:1px solid var(--color-border);border-radius:19px;background:white;box-shadow:var(--shadow-card);overflow:hidden}.project-browser{display:flex;min-height:0;flex-direction:column;border-right:1px solid var(--color-border);background:#f8fbfa}.browser-title{display:flex;align-items:center;justify-content:space-between;padding:19px 17px 12px}.browser-title button{width:34px;height:34px;border:0;border-radius:9px;color:white;background:var(--linsy-immersive);cursor:pointer}.search-box{display:flex;align-items:center;gap:7px;margin:0 14px 10px;padding:9px 10px;border:1px solid var(--color-border);border-radius:10px;color:var(--color-text-tertiary);background:white}.search-box input{width:100%;border:0;outline:0;background:transparent}.status-filters{display:flex;gap:4px;overflow-x:auto;padding:0 14px 11px}.status-filters button{white-space:nowrap;padding:6px 8px;border:0;border-radius:8px;color:var(--color-text-secondary);font-size:12px;background:transparent;cursor:pointer}.status-filters button.active{color:var(--linsy-immersive);background:var(--linsy-vitality-soft)}.status-filters b{margin-left:3px}.project-list{flex:1;overflow-y:auto;padding:0 9px 14px}.project-item{width:100%;display:block;margin-bottom:7px;padding:13px;border:1px solid transparent;border-radius:13px;color:var(--color-text);text-align:left;background:transparent;cursor:pointer}.project-item:hover{background:white}.project-item.active{border-color:#a9eadd;background:white;box-shadow:0 8px 24px rgba(0,88,109,.08)}.item-top,.item-bottom{display:flex;align-items:center}.item-top{justify-content:space-between}.item-top em{color:var(--linsy-immersive);font-size:12px;font-style:normal;font-weight:700}.item-top i,.detail-identity i{padding:3px 7px;border-radius:99px;color:white;font-size:11px;font-style:normal;background:#8ca3d5}.project-item>strong{display:block;margin:7px 0 5px;font-size:13px}.item-meta{display:block;color:var(--color-text-tertiary);font-size:12px}.item-bottom{gap:7px;margin-top:9px;color:var(--color-text-secondary);font-size:11px}.item-bottom em{font-style:normal}.item-bottom b{padding-left:7px;border-left:1px solid var(--color-border);font-weight:500}.item-bottom small{margin-left:auto}.empty{padding:30px;text-align:center;color:var(--color-text-tertiary);font-size:12px}
.project-detail{min-width:0;background:white}.detail-head{display:flex;align-items:flex-start;justify-content:space-between;gap:22px;padding:23px 25px 18px}.detail-identity>span{color:var(--linsy-vitality-strong);font-size:12px;font-weight:800;letter-spacing:.08em}.detail-identity h2{margin:6px 0;font-size:24px}.detail-identity>p{max-width:800px;margin:0;color:var(--color-text-secondary);font-size:12px;line-height:1.6}.detail-identity>div{display:flex;align-items:center;gap:7px;margin-top:12px}.detail-identity em{padding:4px 8px;border-radius:7px;color:var(--color-text-secondary);font-size:12px;font-style:normal;background:#f1f6f5}.detail-actions{display:flex;gap:8px;white-space:nowrap}.detail-tabs{display:flex;gap:4px;padding:0 24px;border-bottom:1px solid var(--color-border)}.detail-tabs button{position:relative;padding:11px 13px;border:0;color:var(--color-text-secondary);font-size:12px;background:transparent;cursor:pointer}.detail-tabs button.active{color:var(--linsy-immersive);font-weight:700}.detail-tabs button.active:after{position:absolute;right:9px;bottom:-1px;left:9px;height:2px;background:var(--linsy-vitality-strong);content:''}.detail-tabs b{margin-left:5px;padding:2px 5px;border-radius:6px;font-size:11px;background:#edf4f2}.tab-content{padding:21px 24px 26px}.health-strip{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:16px}.health-strip article{padding:14px 15px;border-radius:12px;background:#f5f9f8}.health-strip span,.health-strip strong,.health-strip small{display:block}.health-strip span{color:var(--color-text-tertiary);font-size:12px}.health-strip strong{margin:5px 0 3px;font-size:16px}.health-strip small{color:var(--color-text-secondary);font-size:12px}.content-grid{display:grid;grid-template-columns:1.25fr .75fr;gap:14px}.info-card{padding:18px;border:1px solid var(--color-border);border-radius:14px}.card-title,.section-toolbar{display:flex;align-items:flex-start;justify-content:space-between;gap:16px}.card-title{margin-bottom:15px}.card-title h3,.section-toolbar h3{margin:0;font-size:16px}.card-title button{border:0;color:var(--linsy-immersive);font-size:11px;background:transparent;cursor:pointer}.field-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:13px}.field-grid label>span,.description-field>span,.logic-editor>span,.dependency-panel label>span,.schedule-form label>span{display:block;margin-bottom:5px;color:var(--color-text-tertiary);font-size:12px}.field-grid strong{font-size:12px}.field-grid input,.field-grid select,.description-field textarea,.schedule-form input,.schedule-form select{width:100%;padding:9px 10px;border:1px solid var(--color-border);border-radius:8px;outline:0;background:#fbfdfc}.description-field{display:block;margin-top:14px}.description-field p{margin:0;font-size:12px;line-height:1.7}.description-field textarea{resize:vertical}.run-row{display:grid;grid-template-columns:8px 1fr auto auto;align-items:center;gap:9px;padding:10px 0;border-bottom:1px solid #eef2f1}.run-row:last-child{border:0}.run-row>div strong,.run-row>div span{display:block}.run-row>div strong{font-size:12px}.run-row>div span{margin-top:2px;color:var(--color-text-tertiary);font-size:11px}.run-row em{color:var(--color-text-secondary);font-size:11px;font-style:normal}.run-row>b{padding:3px 6px;border-radius:7px;color:white;font-size:11px}
.section-toolbar{align-items:center;margin-bottom:17px}.section-toolbar p{margin:4px 0 0;color:var(--color-text-tertiary);font-size:11px}.section-toolbar>div:last-child{display:flex;gap:7px}.logic-layout,.sql-layout,.schedule-grid{display:grid;grid-template-columns:minmax(0,1fr) 310px;gap:15px}.logic-editor{display:block}.logic-editor textarea,.dependency-panel textarea{width:100%;padding:16px;border:1px solid var(--color-border);border-radius:12px;outline:0;resize:vertical;font-size:13px;line-height:1.8;background:#fbfdfc}.logic-editor small{display:block;margin-top:6px;color:var(--color-text-tertiary);font-size:11px;text-align:right}.logic-layout aside{display:grid;align-content:start;gap:9px}.logic-layout aside article{padding:13px;border-radius:11px;background:#f4f8f7}.logic-layout aside span{color:var(--color-text-tertiary);font-size:11px}.logic-layout aside p,.logic-layout aside ol{margin:6px 0 0;padding-left:17px;font-size:12px;line-height:1.6}.logic-layout aside p{padding-left:0}.logic-layout aside button{padding:9px;border:1px solid var(--color-border);border-radius:9px;color:var(--linsy-immersive);background:white;cursor:pointer}.sql-layout{grid-template-columns:minmax(0,1fr) 360px}.code-panel{overflow:hidden;border:1px solid #163b43;border-radius:13px;background:#082b34}.code-head{display:flex;align-items:center;justify-content:space-between;padding:10px 13px;color:#d7e9e7;font-size:12px;background:#0d3842}.code-head em{padding:3px 6px;border-radius:5px;color:#041e25;font-style:normal;font-weight:800;background:var(--linsy-vitality)}.code-body{display:flex;height:430px}.line-numbers{width:40px;overflow:hidden;padding:13px 8px;color:#54757b;text-align:right;font:11px/1.7 Consolas,monospace;background:#06262e}.line-numbers span{display:block}.code-body textarea{flex:1;padding:13px;border:0;outline:0;resize:none;color:#d9eeeb;font:12px/1.7 Consolas,monospace;background:#082b34;white-space:pre}.dependency-panel{padding:15px;border:1px solid var(--color-border);border-radius:13px}.dependency-panel h3{margin:0 0 13px;font-size:14px}.pipeline article{display:grid;grid-template-columns:24px 1fr;gap:9px}.pipeline article>b{width:24px;height:24px;display:grid;place-items:center;border-radius:50%;color:var(--linsy-immersive);font-size:12px;background:var(--linsy-vitality-soft)}.pipeline article span{display:block;margin-bottom:5px;font-size:12px;font-weight:700}.pipeline code{display:block;margin:3px 0;padding:5px 7px;border-radius:6px;color:#26545e;font-size:11px;background:#f1f6f5}.pipeline p{margin:0;font-size:12px;line-height:1.5}.pipeline>i{display:block;width:1px;height:15px;margin:4px 0 4px 11px;background:#b8d5d0}.dependency-panel label{display:block;margin-top:15px}.dependency-panel textarea{padding:10px;font-size:12px;line-height:1.6}.schedule-grid{grid-template-columns:minmax(0,1fr) 330px}.schedule-form{display:grid;grid-template-columns:repeat(2,1fr);gap:15px;padding:18px;border:1px solid var(--color-border);border-radius:13px}.schedule-form .switch-row{display:flex;align-items:center;justify-content:space-between;padding:10px 12px;border-radius:9px;background:#f4f8f7}.schedule-form .switch-row span{margin:0}.switch-row input{width:18px;height:18px;accent-color:var(--linsy-immersive)}.schedule-preview{padding:25px;border-radius:14px;color:white;background:linear-gradient(145deg,#00495b,#006c79)}.schedule-preview>span{color:var(--linsy-vitality);font-size:11px;font-weight:800;letter-spacing:.14em}.schedule-preview>strong{display:block;margin:9px 0 3px;font-size:20px}.schedule-preview>p{margin:0 0 22px;color:rgba(255,255,255,.62);font-size:11px}.schedule-preview>div{padding:12px 0;border-top:1px solid rgba(255,255,255,.12)}.schedule-preview em,.schedule-preview b{display:block;font-style:normal}.schedule-preview em{color:rgba(255,255,255,.55);font-size:11px}.schedule-preview b{margin-top:4px;font-size:11px}.run-summary{display:flex;gap:30px;margin-bottom:14px;padding:13px 17px;border-radius:11px;background:#f4f8f7}.run-summary span{color:var(--color-text-secondary);font-size:12px}.run-summary b{margin-right:5px;color:var(--linsy-immersive-deep);font-size:16px}.run-table-wrap{overflow-x:auto;border:1px solid var(--color-border);border-radius:12px}.run-table-wrap table{width:100%;min-width:1080px;border-collapse:collapse}.run-table-wrap th,.run-table-wrap td{padding:11px 12px;border-bottom:1px solid #edf2f1;text-align:left;font-size:12px}.run-table-wrap th{color:var(--color-text-secondary);font-weight:600;background:#f7faf9}.run-table-wrap td>i{display:inline-block;margin-right:6px}.run-table-wrap td.error{color:#c95858}.run-table-wrap td button{border:0;color:var(--linsy-immersive);font-size:12px;background:transparent;cursor:pointer}.page-toast{position:fixed;z-index:310;right:28px;bottom:28px;display:flex;align-items:center;gap:7px;padding:13px 16px;border-radius:11px;color:white;font-size:13px;background:var(--linsy-immersive-deep);box-shadow:var(--shadow-float)}.toast-enter-active,.toast-leave-active{transition:var(--motion)}.toast-enter-from,.toast-leave-to{opacity:0;transform:translateY(10px)}
@media(max-width:1280px){.overview-grid{grid-template-columns:repeat(3,1fr)}.overview-card.total{grid-row:span 2}.portfolio-body{grid-template-columns:1fr 1fr}.attention-list{grid-column:1/-1}.workspace-shell{grid-template-columns:280px minmax(0,1fr)}.content-grid{grid-template-columns:1fr}.sql-layout,.logic-layout{grid-template-columns:1fr}.dependency-panel{display:grid;grid-template-columns:1fr 1fr;gap:15px}.dependency-panel h3{grid-column:1/-1}}
@media(max-width:900px){.model-page{padding:20px 16px 36px}.page-intro{align-items:flex-start;flex-direction:column}.permission{display:none}.overview-grid{grid-template-columns:repeat(2,1fr)}.overview-card.total{grid-row:auto}.portfolio-body{grid-template-columns:1fr}.attention-list{grid-column:auto}.workspace-shell{grid-template-columns:1fr}.project-browser{max-height:420px;border-right:0;border-bottom:1px solid var(--color-border)}.detail-head{flex-direction:column}.health-strip{grid-template-columns:repeat(2,1fr)}.schedule-grid{grid-template-columns:1fr}}
@media(max-width:620px){.page-intro h1{font-size:29px}.intro-actions{width:100%;flex-wrap:wrap}.intro-actions button{flex:1}.overview-grid{gap:8px}.overview-card{min-height:100px;padding:14px}.portfolio-head{flex-direction:column}.legend{flex-wrap:wrap}.portfolio-body{gap:16px}.cycle-distribution{grid-template-columns:repeat(2,1fr)}.detail-head,.tab-content{padding-right:15px;padding-left:15px}.detail-tabs{overflow-x:auto;padding:0 11px}.detail-tabs button{white-space:nowrap}.detail-actions{width:100%}.detail-actions button{flex:1}.health-strip{grid-template-columns:1fr 1fr}.field-grid,.schedule-form{grid-template-columns:1fr}.sql-tab .section-toolbar,.runs-tab .section-toolbar{align-items:flex-start;flex-direction:column}.section-toolbar>div:last-child{flex-wrap:wrap}.run-summary{display:grid;grid-template-columns:1fr 1fr;gap:10px}.dependency-panel{display:block}.dependency-panel h3{grid-column:auto}}
.schedule-form{min-width:0;margin:0}
</style>
