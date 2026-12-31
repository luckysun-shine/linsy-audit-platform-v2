<template>
  <div class="requirement-page">
    <header class="page-head">
      <div><p>DATA DEMAND DELIVERY</p><h1>数据需求台账</h1><span>统一受理数据分析需求，跟踪口径确认、SQL 开发、交付验收和历史版本。</span></div>
      <div class="head-actions">
        <span class="permission"><el-icon><Lock /></el-icon>SQL 按权限查看与维护</span>
        <input ref="importInput" class="file-input" type="file" accept=".xlsx" @change="onImportFile" />
        <button class="secondary" type="button" :disabled="downloadingTemplate" @click="downloadTemplate">{{ downloadingTemplate ? '下载中…' : '下载导入模板' }}</button>
        <button v-if="canEdit" class="secondary" type="button" :disabled="importing" @click="importInput?.click()">{{ importing ? '导入中…' : '导入需求' }}</button>
        <button v-if="canEdit" class="primary" @click="createOpen=true"><el-icon><Plus /></el-icon>登记需求</button>
      </div>
    </header>

    <section class="summary-grid">
      <article class="total" :class="{active:!statusFilter&&!overdueOnly}" @click="applySummaryFilter('')"><div><span>需求总量</span><strong>{{ summary.total }}</strong><small>本月交付 {{ summary.deliveredThisMonth }} · 平均 {{ summary.averageDeliveryDays }} 天</small></div><i>{{ summary.completionRate }}%</i></article>
      <article :class="{active:statusFilter==='pending'}" @click="applySummaryFilter('pending')"><span>待确认</span><strong>{{ summary.pending }}</strong><small>需明确范围和口径</small></article>
      <article :class="{active:statusFilter==='processing'}" @click="applySummaryFilter('processing')"><span>分析开发中</span><strong>{{ summary.processing }}</strong><small>{{ summary.urgent }} 项紧急需求</small></article>
      <article :class="{active:statusFilter==='acceptance'}" @click="applySummaryFilter('acceptance')"><span>等待验收</span><strong>{{ summary.acceptance }}</strong><small>需业务确认结果</small></article>
      <article class="warning" :class="{active:overdueOnly}" @click="applySummaryFilter('overdue')"><span>交付预警</span><strong>{{ summary.overdue }}</strong><small>{{ summary.dueSoon }} 项七日内到期</small></article>
    </section>

    <section class="workspace-toolbar">
      <el-input
        v-model="keyword"
        :prefix-icon="Search"
        placeholder="搜索编号、需求、申请人或经办人"
        clearable
        style="width: 300px"
      />
      <el-select
        v-model="priorityFilter"
        filterable
        clearable
        placeholder="全部优先级"
        style="width: 156px"
      >
        <el-option v-for="item in priorityOptions" :key="item.value" :label="item.label" :value="item.value" />
      </el-select>
      <el-select
        v-model="statusFilter"
        filterable
        clearable
        placeholder="全部状态"
        style="width: 140px"
        @change="overdueOnly=false;page=1"
      >
        <el-option v-for="item in statusOptions" :key="item.value" :label="item.label" :value="item.value" />
      </el-select>
      <button class="refresh" @click="load"><el-icon><Refresh /></el-icon>刷新</button>
    </section>

    <section v-if="loadError" class="load-error" role="alert">
      <div><strong>数据暂时无法加载</strong><span>{{ loadError }}</span></div>
      <button @click="load">重新连接</button>
    </section>

    <section class="table-wrap">
      <table>
        <colgroup>
          <col class="col-code" /><col class="col-content" /><col class="col-owner" /><col class="col-priority" /><col class="col-assignee" /><col class="col-status" /><col class="col-date" /><col class="col-progress" />
        </colgroup>
        <thead><tr><th>需求编号</th><th>需求内容</th><th>申请部门 / 申请人</th><th>优先级</th><th>经办人</th><th>状态</th><th>期望日期</th><th>进度</th></tr></thead>
        <tbody>
          <tr v-for="row in pagedRows" :key="row.id" class="is-clickable" tabindex="0" :class="{selected:selectedId===row.id}" @click="select(row.id)" @keydown.enter.prevent="select(row.id)" @keydown.space.prevent="select(row.id)">
            <td class="code"><b>{{ row.code }}</b></td>
            <td class="content"><strong :title="row.title">{{ row.title }}</strong><small :title="row.dataScope">{{ row.dataScope }}</small></td>
            <td class="owner"><span :title="row.department">{{ row.department }}</span><small :title="row.requester">{{ row.requester }}</small></td>
            <td class="fit"><em :class="['priority',row.priority]">{{ priorityLabel(row.priority) }}</em></td>
            <td class="fit" :title="row.assignee || '待分配'">{{ row.assignee || '待分配' }}</td>
            <td class="fit"><span :class="['status',row.status]">{{ statusLabel(row.status) }}</span></td>
            <td class="fit" :class="{danger:isOverdue(row)}">{{ row.expectedDate || '--' }}</td>
            <td class="fit"><div class="table-progress"><i :style="{width:`${row.progress}%`}"></i></div>{{ row.progress }}%</td>
          </tr>
        </tbody>
      </table>
      <AppEmpty v-if="!filteredRows.length" title="没有符合条件的数据需求" description="请调整筛选条件，或登记一条新需求。" />
      <footer v-if="filteredRows.length" class="table-pager">
        <span>共 {{ filteredRows.length }} 条，第 {{ page }} / {{ pageCount }} 页</span>
        <div>
          <button type="button" :disabled="page<=1" @click="page--">上一页</button>
          <button type="button" :disabled="page>=pageCount" @click="page++">下一页</button>
        </div>
      </footer>
    </section>

    <div v-if="selected" class="modal-mask" @click.self="closeDetail">
    <section class="detail-panel" role="dialog" aria-modal="true" aria-labelledby="requirement-detail-title">
      <header class="detail-head"><div><span>{{ selected.code }} · {{ priorityLabel(selected.priority) }}</span><h2 id="requirement-detail-title">{{ selected.title }}</h2><p>{{ selected.department }} · {{ selected.requester }} 提交，{{ selected.assignee || '尚未分配经办人' }}</p></div><div><span :class="['status',selected.status]">{{ statusLabel(selected.status) }}</span><button @click="closeDetail">关闭</button></div></header>
      <nav><button v-for="tab in tabs" :key="tab.value" :class="{active:activeTab===tab.value}" @click="changeTab(tab.value)">{{ tab.label }}<b v-if="tab.count!==undefined">{{ tab.count }}</b></button></nav>

      <div v-if="activeTab==='overview'" class="detail-content overview-layout">
        <article class="form-card"><div class="card-title"><h3>需求信息</h3><button v-if="canEdit" @click="save">保存修改</button></div><div class="form-grid">
          <label class="wide"><span>需求内容</span><input v-model="selected.title" :readonly="!canEdit" /></label>
          <label><span>申请人</span><input v-model="selected.requester" :readonly="!canEdit" /></label><label><span>申请部门</span><input v-model="selected.department" :readonly="!canEdit" /></label>
          <label><span>经办人</span><input v-model="selected.assignee" :readonly="!canEdit" /></label><label><span>优先级</span><el-select v-model="selected.priority" :disabled="!canEdit" filterable style="width:100%"><el-option v-for="item in priorityOptions" :key="item.value" :label="item.label" :value="item.value" /></el-select></label>
          <label class="wide"><span>关联监测项目</span><el-select v-model="selected.projectId" :disabled="!canEdit" filterable style="width:100%"><el-option label="不关联" value="" /><el-option v-for="item in projects" :key="item.id" :label="`${item.ledgerCategory} · ${item.name}`" :value="item.id" /></el-select></label>
          <label><span>需求日期</span><input v-model="selected.requestedOn" type="date" :readonly="!canEdit" /></label><label><span>期望日期</span><input v-model="selected.expectedDate" type="date" :readonly="!canEdit" /></label>
          <label class="wide"><span>数据范围</span><textarea v-model="selected.dataScope" :readonly="!canEdit" rows="3"></textarea></label>
          <label class="wide"><span>需求说明</span><textarea v-model="selected.description" :readonly="!canEdit" rows="3"></textarea></label>
          <label class="wide"><span>阻塞原因 / 协调事项</span><textarea v-model="selected.blockReason" :readonly="!canEdit" rows="2"></textarea></label>
        </div></article>
        <aside class="flow-card"><h3>状态与交付</h3><div class="flow-progress"><i :style="{width:`${selected.progress}%`}"></i></div><strong>{{ selected.progress }}%</strong><label><span>当前状态</span><el-select v-model="selected.status" :disabled="!canEdit" filterable style="width:100%"><el-option v-for="item in availableStatuses" :key="item.value" :label="item.label" :value="item.value" /></el-select></label><label><span>完成进度</span><input v-model.number="selected.progress" type="range" min="0" max="100" :disabled="!canEdit" /></label><label><span>交付结果</span><textarea v-model="selected.deliveryResult" :readonly="!canEdit" rows="4"></textarea></label><label><span>验收说明</span><textarea v-model="selected.acceptanceNote" :readonly="!canEdit" rows="4"></textarea></label><small>标记“已完成”前必须填写交付结果和验收说明。</small></aside>
      </div>

      <div v-else-if="activeTab==='sql'" class="detail-content sql-layout">
        <aside class="script-list">
          <button v-for="row in sqlRecords" :key="row.id" type="button" :class="{active:activeSqlId===row.id}" @click="openSql(row)"><strong>{{ row.title }}</strong><span>V{{ row.sqlVersion }}</span></button>
          <p v-if="!sqlRecords.length">还没有 SQL 记录</p>
        </aside>
        <article class="code-card">
          <header><span>{{ sqlDraft.title || '未命名 SQL' }}</span><b>SQL</b></header>
          <label class="sql-name"><span>名称</span><input v-model="sqlDraft.title" :readonly="!canEdit || !detailReady" placeholder="例如：返利明细提取" /></label>
          <textarea v-model="sqlDraft.sqlCode" :readonly="!canEdit || !detailReady" spellcheck="false" aria-label="SQL 记录"></textarea>
          <footer><span>{{ detailReady ? '可编辑' : '正在读取 SQL' }}</span><button @click="copySql">复制 SQL</button><button v-if="canEdit" @click="startSql">新增一条</button><button v-if="canEdit && activeSqlId" @click="removeSql">删除</button><button v-if="canEdit" @click="saveSql">保存这条 SQL</button></footer>
        </article>
      </div>

      <div v-else-if="activeTab==='delivery'" class="detail-content delivery-layout"><article><div class="card-title"><div><h3>交付节点</h3><p>记录口径确认、样例交付、正式交付与业务验收。</p></div></div><div class="timeline"><div v-for="row in nonSqlDeliveries" :key="row.id" :class="row.status"><i></i><section><header><strong>{{ row.title }}</strong><span>{{ deliveryStatusLabel(row.status) }}</span></header><p>{{ row.resultNote || '暂无结果说明' }}</p><small>计划 {{ row.plannedAt || '--' }} · 完成 {{ row.completedAt ? formatTime(row.completedAt) : '--' }}</small><button v-if="canEdit&&row.status!=='completed'" @click="completeDelivery(row)">标记完成</button></section></div><p v-if="!nonSqlDeliveries.length" class="empty">尚未设置交付节点</p></div></article><aside v-if="canEdit" class="add-node"><h3>新增交付节点</h3><label><span>节点名称</span><input v-model="deliveryDraft.title" placeholder="例如：业务口径确认" /></label><label><span>节点类型</span><el-select v-model="deliveryDraft.type" filterable style="width:100%"><el-option label="口径分析" value="analysis" /><el-option label="样例交付" value="sample" /><el-option label="正式交付" value="final" /><el-option label="业务验收" value="acceptance" /></el-select></label><label><span>计划日期</span><input v-model="deliveryDraft.plannedAt" type="date" /></label><button @click="addDelivery">添加节点</button></aside></div>

      <div v-else class="detail-content history"><div v-for="row in revisions" :key="row.id"><i></i><section><header><strong>版本 {{ row.revisionNo }}</strong><span>{{ formatTime(row.createdAt) }}</span></header><p>{{ row.changeNote }}</p><small>{{ actionLabel(row.action) }}</small></section></div><p v-if="!revisions.length" class="empty">暂无变更记录</p></div>
    </section>
    </div>

    <div v-if="createOpen" class="modal-mask" @click.self="createOpen=false"><form class="create-modal" role="dialog" aria-modal="true" aria-labelledby="requirement-create-title" @submit.prevent="create"><header><div><span>NEW DATA REQUIREMENT</span><h2 id="requirement-create-title">登记数据需求</h2></div><button type="button" @click="createOpen=false">×</button></header><div class="form-grid">
      <label class="wide"><span>需求内容 *</span><input v-model="createDraft.title" required /></label><label><span>申请人 *</span><input v-model="createDraft.requester" required /></label><label><span>申请部门 *</span><input v-model="createDraft.department" required /></label><label><span>经办人</span><input v-model="createDraft.assignee" /></label><label><span>优先级</span><el-select v-model="createDraft.priority" filterable style="width:100%"><el-option v-for="item in priorityOptions" :key="item.value" :label="item.label" :value="item.value" /></el-select></label><label><span>需求日期</span><input v-model="createDraft.requestedOn" type="date" /></label><label><span>期望日期</span><input v-model="createDraft.expectedDate" type="date" /></label><label class="wide"><span>数据范围 *</span><textarea v-model="createDraft.dataScope" rows="3" required></textarea></label><label class="wide"><span>需求说明</span><textarea v-model="createDraft.description" rows="3"></textarea></label>
    </div><footer><button type="button" @click="createOpen=false">取消</button><button class="primary" type="submit">创建需求</button></footer></form></div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { CircleCheck, Lock, Plus, Refresh, Search } from '@element-plus/icons-vue'
import { authStore } from '@/stores/auth'
import { dataRequirementApi, type DataRequirement, type RequirementDelivery, type RequirementPriority, type RequirementStatus } from '@/api/dataRequirements'
import { listModelProjects, type ModelProject } from '@/api/modelProjects'
import { notifyMessage } from '@/utils/feedback'
import { useQuerySync } from '@/composables/useQuerySync'
import AppEmpty from '@/components/common/AppEmpty.vue'

const route=useRoute()
const statusOptions:{label:string;value:RequirementStatus}[]=[{label:'待确认',value:'pending'},{label:'处理中',value:'processing'},{label:'待验收',value:'acceptance'},{label:'已完成',value:'completed'},{label:'已取消',value:'cancelled'}]
const priorityOptions:{label:string;value:RequirementPriority}[]=[{label:'低',value:'low'},{label:'普通',value:'normal'},{label:'高',value:'high'},{label:'紧急',value:'urgent'}]
const transitionMap:Record<RequirementStatus,RequirementStatus[]>={pending:['pending','processing','cancelled'],processing:['processing','acceptance','cancelled'],acceptance:['acceptance','processing','completed','cancelled'],completed:['completed'],cancelled:['cancelled','pending']}
const rows=ref<DataRequirement[]>([]),projects=ref<ModelProject[]>([]),selectedId=ref(''),keyword=ref(''),priorityFilter=ref(''),statusFilter=ref(''),overdueOnly=ref(false),page=ref(1),pageSize=20,activeTab=ref('overview'),createOpen=ref(false),toast=ref(''),loadError=ref(''),detailReady=ref(false),importing=ref(false),downloadingTemplate=ref(false)
const importInput=ref<HTMLInputElement|null>(null)
const summary=reactive({total:0,active:0,pending:0,processing:0,acceptance:0,completed:0,completionRate:0,overdue:0,dueSoon:0,urgent:0,deliveredThisMonth:0,averageDeliveryDays:0})
const revisions=ref<Array<{id:string;revisionNo:number;action:string;changeNote:string;createdAt:string}>>([])
const previewMode=import.meta.env.VITE_AUTH_ENABLED!=='true',canEdit=computed(()=>previewMode||authStore.can('models:requirement:write'))
const today=new Date().toISOString().slice(0,10)
const blankCreate=()=>({title:'',requester:'',department:'',assignee:'',priority:'normal' as RequirementPriority,requestedOn:today,expectedDate:'',dataScope:'',description:''})
const createDraft=reactive(blankCreate()),deliveryDraft=reactive({title:'',type:'analysis' as RequirementDelivery['type'],plannedAt:''})
let toastTimer:number|undefined
const selected=computed(()=>rows.value.find(row=>row.id===selectedId.value))
const filteredRows=computed(()=>rows.value.filter(row=>(!priorityFilter.value||row.priority===priorityFilter.value)&&(!statusFilter.value||row.status===statusFilter.value)&&(!overdueOnly.value||isOverdue(row))&&(!keyword.value||`${row.code}${row.title}${row.requester}${row.department}${row.assignee}`.toLowerCase().includes(keyword.value.toLowerCase()))))
const pageCount=computed(()=>Math.max(1,Math.ceil(filteredRows.value.length/pageSize)))
const pagedRows=computed(()=>filteredRows.value.slice((page.value-1)*pageSize,page.value*pageSize))
const hydrating=ref(true)
watch([keyword,priorityFilter,statusFilter,overdueOnly],()=>{if(!hydrating.value)page.value=1})
watch(pageCount,count=>{if(page.value>count)page.value=count})
useQuerySync({
  q:{get:()=>keyword.value,set:value=>{keyword.value=value}},
  priority:{get:()=>priorityFilter.value,set:value=>{priorityFilter.value=value}},
  status:{get:()=>statusFilter.value,set:value=>{statusFilter.value=value}},
  overdue:{get:()=>overdueOnly.value,set:value=>{overdueOnly.value=value==='1'||value==='true'}},
  page:{get:()=>page.value,set:value=>{page.value=Math.max(1,Number(value)||1)},empty:1},
  selected:{get:()=>selectedId.value,set:value=>{if(value&&value!==selectedId.value)select(value);else if(!value)selectedId.value=''}},
})
function applySummaryFilter(value:string){if(value==='overdue'){overdueOnly.value=!overdueOnly.value;statusFilter.value='';return}overdueOnly.value=false;statusFilter.value=statusFilter.value===value?'':value}
const activeSqlId=ref('')
const sqlDraft=ref({title:'',sqlCode:''})
const tabs=computed(()=>[{label:'需求概览',value:'overview'},{label:'SQL 记录',value:'sql',count:sqlRecords.value.length},{label:'交付节点',value:'delivery',count:nonSqlDeliveries.value.length},{label:'变更记录',value:'history'}])
const sqlRecords=computed(()=>selected.value?.deliveries.filter(row=>row.type==='sql').sort((a,b)=>a.sequenceNo-b.sequenceNo)||[])
const nonSqlDeliveries=computed(()=>selected.value?.deliveries.filter(row=>row.type!=='sql')||[])
const availableStatuses=computed(()=>statusOptions.filter(item=>selected.value&&transitionMap[selected.value.status].includes(item.value)))
function notify(message: string) { notifyMessage(message) }
function statusLabel(value:RequirementStatus){return statusOptions.find(item=>item.value===value)?.label||value}
function priorityLabel(value:RequirementPriority){return priorityOptions.find(item=>item.value===value)?.label||value}
function deliveryStatusLabel(value:string){return {pending:'待开始',in_progress:'进行中',completed:'已完成',blocked:'受阻'}[value]||value}
function actionLabel(value:string){return {create:'创建需求',update:'内容更新',transition:'状态流转',delivery:'交付节点变更'}[value]||value}
function formatTime(value:string){return value?new Date(value).toLocaleString('zh-CN',{month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'}):'--'}
function isOverdue(row:DataRequirement){return Boolean(row.expectedDate&&row.expectedDate<today&&!['completed','cancelled'].includes(row.status))}
function openSql(row:RequirementDelivery){activeSqlId.value=row.id;sqlDraft.value={title:row.title,sqlCode:row.sqlCode}}
function bindSql(item?:DataRequirement){const rows=(item?.deliveries||[]).filter(row=>row.type==='sql').sort((a,b)=>a.sequenceNo-b.sequenceNo);const current=rows.find(row=>row.id===activeSqlId.value)||rows[0];if(current)openSql(current);else{activeSqlId.value='';sqlDraft.value={title:'',sqlCode:''}}}
function closeDetail(){selectedId.value=''}
function select(id:string){selectedId.value=id;activeTab.value='overview';detailReady.value=false;activeSqlId.value='';sqlDraft.value={title:'',sqlCode:''};dataRequirementApi.get(id).then(result=>{replace(result.data);detailReady.value=true;bindSql(result.data)}).catch(()=>notify('需求详情加载失败'))}
function onKeydown(event:KeyboardEvent){if(event.key!=='Escape')return;if(createOpen.value){createOpen.value=false;return}if(selectedId.value)closeDetail()}
async function load(){loadError.value='';const current=selectedId.value;detailReady.value=false;try{const [listResult,summaryResult,projectResult]=await Promise.all([dataRequirementApi.list(),dataRequirementApi.summary(),listModelProjects().catch(()=>({data:[] as ModelProject[]}))]);rows.value=listResult.data;projects.value=projectResult.data;Object.assign(summary,summaryResult.data);const wanted=typeof route.query.selected==='string'?route.query.selected:current;if(wanted&&rows.value.some(row=>row.id===wanted))select(wanted);else selectedId.value=''}catch{loadError.value='数据需求暂时无法加载，请稍后重试。'}}
function replace(item:DataRequirement){const index=rows.value.findIndex(row=>row.id===item.id);if(index>=0)rows.value[index]=item;else rows.value.unshift(item)}
async function save(){if(!selected.value||!detailReady.value)return;const {sql: _sql,deliveries: _deliveries,...fields}=selected.value;const result=await dataRequirementApi.update(selected.value.id,{...fields,version:selected.value.version,changeNote:'页面保存'});replace(result.data);detailReady.value=true;bindSql(result.data);await refreshSummary();notify('需求已保存')}
async function refreshSummary(){Object.assign(summary,(await dataRequirementApi.summary()).data)}
async function create(){const result=await dataRequirementApi.create({...createDraft});replace(result.data);selectedId.value=result.data.id;detailReady.value=true;activeSqlId.value='';bindSql(result.data);createOpen.value=false;Object.assign(createDraft,blankCreate());await refreshSummary();notify('数据需求已登记')}
async function downloadTemplate(){
  downloadingTemplate.value=true
  try{
    const blob=await dataRequirementApi.downloadImportTemplate() as unknown as Blob
    const url=URL.createObjectURL(blob)
    const link=document.createElement('a')
    link.href=url
    link.download='数据需求台账导入模板.xlsx'
    link.click()
    URL.revokeObjectURL(url)
    notify('导入模板已下载')
  }catch{
    notify('导入模板下载失败')
  }finally{
    downloadingTemplate.value=false
  }
}
async function onImportFile(event:Event){
  const input=event.target as HTMLInputElement
  const file=input.files?.[0]
  input.value=''
  if(!file)return
  importing.value=true
  try{
    const response=await dataRequirementApi.importLedger(file)
    await load()
    const report=response.data
    notify(`已导入需求：新增 ${report.inserted||0}，更新 ${report.updated||0}，跳过 ${report.skipped||0}`)
  }catch{
    notify('需求导入失败，请先下载导入模板并按表头填写')
  }finally{
    importing.value=false
  }
}
async function changeTab(value:string){activeTab.value=value;if(value==='history'&&selected.value)revisions.value=(await dataRequirementApi.revisions(selected.value.id)).data}
async function addDelivery(){if(!selected.value||!deliveryDraft.title.trim()){notify('请填写交付节点名称');return}const result=await dataRequirementApi.addDelivery(selected.value.id,{...deliveryDraft,status:'pending'});replace(result.data);Object.assign(deliveryDraft,{title:'',type:'analysis',plannedAt:''});notify('交付节点已添加')}
async function completeDelivery(row:RequirementDelivery){if(!selected.value)return;const result=await dataRequirementApi.updateDelivery(selected.value.id,row.id,{status:'completed',resultNote:row.resultNote||'节点已完成'});replace(result.data);notify('交付节点已完成')}
async function copySql(){try{await navigator.clipboard.writeText(sqlDraft.value.sqlCode);notify('SQL 已复制')}catch{notify('当前环境无法访问剪贴板')}}
function startSql(){activeSqlId.value='';sqlDraft.value={title:'',sqlCode:''}}
async function saveSql(){if(!selected.value||!detailReady.value)return;const title=sqlDraft.value.title.trim();if(!title){notify('请先填写 SQL 名称');return}const creating=!activeSqlId.value;const payload={title,type:'sql' as const,status:'completed' as const,sqlCode:sqlDraft.value.sqlCode};const result=creating?await dataRequirementApi.addDelivery(selected.value.id,payload):await dataRequirementApi.updateDelivery(selected.value.id,activeSqlId.value,payload);if(creating){const created=result.data.deliveries.filter(row=>row.type==='sql').sort((a,b)=>a.sequenceNo-b.sequenceNo);activeSqlId.value=created.at(-1)?.id||''}replace(result.data);detailReady.value=true;bindSql(result.data);notify(creating?'SQL 记录已添加':'SQL 记录已保存')}
async function removeSql(){if(!selected.value||!activeSqlId.value)return;const result=await dataRequirementApi.deleteDelivery(selected.value.id,activeSqlId.value);activeSqlId.value='';replace(result.data);bindSql(result.data);notify('SQL 记录已删除')}
onMounted(()=>{load().finally(()=>{hydrating.value=false});window.addEventListener('keydown',onKeydown)})
onUnmounted(()=>window.removeEventListener('keydown',onKeydown))
</script>

<style scoped>
.requirement-page{max-width:1800px;margin:0 auto;padding:28px 30px 50px;color:var(--color-text)}button,input,select,textarea{font:inherit}.page-head{display:flex;align-items:flex-end;justify-content:space-between;gap:24px;margin-bottom:20px}.page-head p{margin:0 0 6px;color:var(--linsy-vitality-strong);font-size:12px;font-weight:800;letter-spacing:.15em}.page-head h1{margin:0;color:var(--linsy-immersive-deep);font-size:34px}.page-head>div>span{display:block;margin-top:7px;color:var(--color-text-secondary);font-size:15px}.head-actions{display:flex;align-items:center;gap:10px}.permission{display:flex!important;align-items:center;gap:6px!important;margin:0!important;padding:9px 12px;border:1px solid #cce9e3;border-radius:10px;color:var(--linsy-immersive);font-size:12px!important;background:var(--linsy-vitality-soft)}button{cursor:pointer}.file-input{position:absolute;width:1px;height:1px;opacity:0;pointer-events:none}.secondary,.primary{display:inline-flex;align-items:center;gap:6px;min-height:40px;padding:0 15px;border-radius:10px}.secondary{border:1px solid var(--color-border);color:var(--linsy-immersive);background:white}.primary{border:0;color:white;background:var(--linsy-immersive)}
.summary-grid{display:grid;grid-template-columns:1.25fr repeat(4,1fr);gap:16px;margin-bottom:16px}.summary-grid article{min-height:112px;padding:20px;border:1px solid var(--color-border);border-radius:16px;background:white;box-shadow:var(--shadow-card);cursor:pointer}.summary-grid article.active{border-color:var(--linsy-vitality-strong);box-shadow:inset 0 0 0 1px var(--linsy-vitality-strong)}.summary-grid span,.summary-grid strong,.summary-grid small{display:block}.summary-grid span{color:var(--color-text-secondary);font-size:13px;font-weight:650}.summary-grid strong{margin:8px 0 6px;font-size:32px;font-variant-numeric:tabular-nums;letter-spacing:-.04em;line-height:1}.summary-grid small{color:var(--color-text-tertiary);font-size:12px;line-height:1.5}.summary-grid .total{display:flex;align-items:center;justify-content:space-between;color:white;background:linear-gradient(145deg,#00485a,#006d7e)}.summary-grid .total span,.summary-grid .total small{color:rgba(255,255,255,.78)}.summary-grid .total i{width:64px;height:64px;display:grid;place-items:center;border:6px solid rgba(58,239,208,.72);border-radius:50%;font-size:13px;font-style:normal;font-weight:800}.summary-grid .warning strong{color:#b94a4a}
.workspace-toolbar{display:flex;align-items:center;gap:9px;margin-bottom:14px;padding:10px;border:1px solid var(--color-border);border-radius:13px;background:white}.search{display:flex;flex:1;align-items:center;gap:7px;padding:8px 10px;border:1px solid var(--color-border);border-radius:9px}.search input{width:100%;border:0;outline:0}.workspace-toolbar select,.refresh{padding:8px 11px;border:1px solid var(--color-border);border-radius:9px;background:white}.refresh{display:flex;align-items:center;gap:5px;color:var(--linsy-immersive)}
.load-error{display:flex;align-items:center;justify-content:space-between;gap:18px;margin-bottom:14px;padding:13px 15px;border:1px solid #f0c8a1;border-radius:12px;color:#754b24;background:#fff8ec}.load-error strong,.load-error span{display:block}.load-error strong{font-size:13px}.load-error span{margin-top:3px;font-size:12px}.load-error button{flex:0 0 auto;padding:7px 11px;border:1px solid #dfb27f;border-radius:8px;color:#754b24;background:white}
.priority{padding:3px 7px;border-radius:999px;font-size: 12px;font-style:normal;font-weight:700;background:#edf2f1}.priority.high{color:#8a5a10;background:#fff4dc}.priority.urgent{color:#9a3d3d;background:#fdecec}.priority.low{color:#5c6b6e;background:#eef2f2}.table-progress{height:6px;overflow:hidden;border-radius:99px;background:#edf3f1}.table-progress i{display:block;height:100%;border-radius:99px;background:#128f78}.danger{color:#b94a4a!important}.empty,.table-empty{padding:36px 12px;color:var(--color-text-tertiary);text-align:center;font-size:13px}
.table-wrap{max-height:min(720px,calc(100vh - 280px));overflow:auto;border:1px solid var(--color-border);border-radius:16px;background:white}.table-pager{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:12px 16px;border-top:1px solid var(--color-border);color:var(--color-text-secondary);font-size:13px}.table-pager div{display:flex;gap:8px}.table-pager button{padding:6px 12px;border:1px solid var(--color-border);border-radius:8px;background:white}.table-pager button:disabled{color:var(--color-text-tertiary);cursor:not-allowed}.table-wrap table{width:100%;min-width:1180px;border-collapse:collapse;table-layout:fixed}.col-code{width:140px}.col-owner{width:180px}.col-priority{width:84px}.col-assignee{width:108px}.col-status{width:96px}.col-date{width:120px}.col-progress{width:150px}.table-wrap th,.table-wrap td{padding:14px 16px;border-bottom:1px solid #e7f0ee;text-align:left;font-size:13px;vertical-align:middle}.table-wrap th{position:sticky;top:0;z-index:1;overflow:hidden;color:var(--color-text-secondary);font-size:12px;font-weight:650;white-space:nowrap;text-overflow:ellipsis;background:#f7faf9}.table-wrap td.fit,.table-wrap td.code{overflow:hidden;white-space:nowrap;text-overflow:ellipsis}.table-wrap td.content strong,.table-wrap td.content small,.table-wrap td.owner span,.table-wrap td.owner small{display:block;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}.table-wrap tr{cursor:pointer;transition:background .16s cubic-bezier(.16,1,.3,1)}.table-wrap tr:hover{background:#f4fbf8}.table-wrap tr.selected{background:#eef9f6;box-shadow:inset 3px 0 0 #128f78}.table-wrap td b{color:var(--linsy-immersive);font-variant-numeric:tabular-nums}.table-wrap td strong{font-size:14px;font-weight:700;line-height:1.4}.table-wrap td small{display:block;margin-top:4px;color:var(--color-text-tertiary);font-size:12px}.status{display:inline-flex;align-items:center;padding:4px 8px;border-radius:999px;color:#5c6b6e;font-size:12px;font-weight:700;background:#eef2f2}.status.processing{color:#1d6f99;background:#e4f3fb}.status.acceptance{color:#6a458f;background:#f3ebfb}.status.completed{color:#0f6b5c;background:#e3f6f1}.status.cancelled{color:#5c6b6e;background:#eef2f2}.table-progress{width:64px;display:inline-block;margin:0 8px 0 0;vertical-align:middle}
.detail-panel{width:min(1180px,100%);max-height:calc(100vh - 56px);overflow:auto;border:1px solid var(--color-border);border-radius:17px;background:white;box-shadow:var(--shadow-float)}.detail-head{display:flex;align-items:flex-start;justify-content:space-between;padding:20px 22px 15px}.detail-head>div:first-child>span{color:var(--linsy-vitality-strong);font-size: 12px;font-weight:800}.detail-head h2{margin:5px 0;font-size:22px}.detail-head p{margin:0;color:var(--color-text-secondary);font-size:12px}.detail-head>div:last-child{display:flex;align-items:center;gap:8px}.detail-head button{padding:6px 9px;border:1px solid var(--color-border);border-radius:7px;background:white}.detail-panel>nav{display:flex;padding:0 20px;border-bottom:1px solid var(--color-border)}.detail-panel>nav button{position:relative;padding:10px 13px;border:0;color:var(--color-text-secondary);background:transparent}.detail-panel>nav button.active{color:var(--linsy-immersive);font-weight:700}.detail-panel>nav button.active:after{position:absolute;right:10px;bottom:-1px;left:10px;height:2px;background:var(--linsy-vitality-strong);content:''}.detail-panel>nav b{margin-left:5px}.detail-content{padding:20px 22px}.overview-layout,.delivery-layout{display:grid;grid-template-columns:minmax(0,1fr) 330px;gap:14px}.sql-layout{display:grid;grid-template-columns:240px minmax(0,1fr);gap:14px}.form-card,.flow-card,.version-card,.delivery-layout>article,.add-node{padding:17px;border:1px solid var(--color-border);border-radius:13px}.card-title{display:flex;align-items:center;justify-content:space-between;margin-bottom:14px}.card-title h3,.flow-card h3,.version-card h3,.add-node h3{margin:0;font-size:15px}.card-title p{margin:4px 0 0;color:var(--color-text-tertiary);font-size: 12px}.card-title button,.add-node>button{padding:8px 12px;border:0;border-radius:8px;color:white;background:var(--linsy-immersive)}.form-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:12px}.form-grid .wide{grid-column:1/-1}.form-grid label>span,.flow-card label>span,.add-node label>span{display:block;margin-bottom:5px;color:var(--color-text-secondary);font-size: 12px}.form-grid input,.form-grid select,.form-grid textarea,.flow-card select,.flow-card textarea,.add-node input,.add-node select{width:100%;padding:9px;border:1px solid var(--color-border);border-radius:8px;outline:0;background:#fbfdfc}.form-grid textarea,.flow-card textarea{resize:vertical}.flow-card{display:grid;align-content:start;gap:11px}.flow-card label{display:block}.flow-progress{height:8px;overflow:hidden;border-radius:99px;background:#edf3f1}.flow-progress i{display:block;height:100%;background:var(--linsy-vitality-strong)}.flow-card>strong{font-size:22px}.flow-card>small{color:var(--color-text-tertiary);line-height:1.5}
.code-card{overflow:hidden;border-radius:13px;background:#082b34}.code-card header,.code-card footer{display:flex;align-items:center;gap:8px;padding:10px 13px;color:#cfe3e1;background:#0c3942}.code-card header{justify-content:space-between}.code-card header b{color:var(--linsy-vitality)}.script-list{display:grid;align-content:start;gap:6px;max-height:520px;overflow:auto}.script-list button{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:10px 12px;border:1px solid transparent;border-radius:10px;text-align:left;background:#f4f8f7}.script-list button.active{border-color:#7adbc9;background:white}.script-list strong{font-size:13px}.script-list span,.script-list p{color:var(--color-text-tertiary);font-size:12px}.sql-name{display:block;padding:10px 13px 0;background:#082b34}.sql-name span{display:block;margin-bottom:5px;color:#9fb8b6;font-size: 12px}.sql-name input{width:100%;padding:8px 10px;border:1px solid #3d6970;border-radius:8px;outline:0;color:#d8ece9;background:#0c3942}.code-card textarea{width:100%;height:360px;padding:14px;border:0;outline:0;resize:vertical;color:#d8ece9;font:12px/1.7 Consolas,monospace;background:#082b34}.code-card footer span{margin-right:auto}.code-card footer button{padding:6px 9px;border:1px solid #3d6970;border-radius:7px;color:#d8ece9;background:transparent}.version-card{align-self:start}.version-card>div{padding:10px 0;border-bottom:1px solid var(--color-border)}.version-card>div b,.version-card>div span{font-size: 12px}.version-card>div span{float:right;color:var(--color-text-tertiary)}.version-card p{margin:5px 0 0;color:var(--color-text-secondary);font-size: 12px}.timeline>div{position:relative;display:grid;grid-template-columns:15px 1fr;gap:10px;padding-bottom:17px}.timeline>div>i{width:10px;height:10px;margin-top:4px;border:2px solid white;border-radius:50%;background:#89a2a5;box-shadow:0 0 0 2px #dbe6e4}.timeline>div.completed>i{background:#2bb49b}.timeline section header{display:flex;justify-content:space-between}.timeline section p{margin:5px 0;color:var(--color-text-secondary);font-size:12px}.timeline section small{color:var(--color-text-tertiary)}.timeline section button{float:right;padding:4px 7px;border:1px solid var(--color-border);border-radius:6px;color:var(--linsy-immersive);background:white}.add-node{display:grid;align-content:start;gap:11px}.add-node label{display:block}.history>div{display:grid;grid-template-columns:12px 1fr;gap:10px;padding:0 0 18px}.history>div>i{width:9px;height:9px;margin-top:5px;border-radius:50%;background:var(--linsy-vitality-strong)}.history header{display:flex;justify-content:space-between}.history p{margin:4px 0;font-size:12px}.history small,.history header span{color:var(--color-text-tertiary);font-size: 12px}
.modal-mask{position:fixed;z-index:300;inset:0;display:grid;place-items:center;padding:20px;background:rgba(0,42,52,.42);backdrop-filter:blur(4px)}.create-modal{width:min(720px,100%);max-height:90vh;overflow:auto;padding:22px;border-radius:17px;background:white;box-shadow:var(--shadow-float)}.create-modal>header{display:flex;align-items:flex-start;justify-content:space-between;margin-bottom:18px}.create-modal header span{color:var(--linsy-vitality-strong);font-size: 12px;font-weight:800;letter-spacing:.15em}.create-modal h2{margin:4px 0}.create-modal header button{border:0;font-size:24px;background:transparent}.create-modal>footer{display:flex;justify-content:flex-end;gap:8px;margin-top:18px}.create-modal>footer>button{padding:9px 16px;border:1px solid var(--color-border);border-radius:9px;background:white}.create-modal>footer .primary{border:0;background:var(--linsy-immersive)}.toast{position:fixed;z-index:320;right:28px;bottom:28px;display:flex;align-items:center;gap:7px;padding:13px 16px;border-radius:10px;color:white;background:var(--linsy-immersive-deep)}.toast-enter-active,.toast-leave-active{transition:var(--motion)}.toast-enter-from,.toast-leave-to{opacity:0;transform:translateY(8px)}
@media(max-width:1200px){.summary-grid{grid-template-columns:repeat(3,1fr)}.overview-layout,.sql-layout,.delivery-layout{grid-template-columns:1fr}}
@media(max-width:760px){.requirement-page{padding:20px 14px 40px}.page-head{align-items:flex-start;flex-direction:column}.head-actions{width:100%;flex-wrap:wrap}.summary-grid{grid-template-columns:repeat(2,1fr)}.workspace-toolbar{align-items:stretch;flex-wrap:wrap}.search{flex-basis:100%}.detail-head{flex-direction:column;gap:12px}.detail-panel>nav{overflow-x:auto}.detail-panel>nav button{white-space:nowrap}.form-grid{grid-template-columns:1fr}.form-grid .wide{grid-column:auto}}
</style>
