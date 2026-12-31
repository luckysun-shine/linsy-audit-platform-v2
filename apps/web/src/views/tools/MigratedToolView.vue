<template>
  <div class="migrated-tool-view">
    <header class="tool-return-bar">
      <button type="button" @click="router.push('/tools')"><el-icon><ArrowLeft /></el-icon> 返回工具中心</button>
      <div><span>{{ current.eyebrow }}</span><strong>{{ current.title }}</strong></div>
      <em>旧版完整功能已迁移</em>
    </header>
    <section class="unified-task-bar">
      <div><span>UNIFIED TASK</span><strong>统一任务记录</strong><small v-if="quota">今日剩余额度 {{ quota.quota.remaining.toLocaleString() }} · 结果保留 {{ quota.retentionDays }} 天</small></div>
      <label>本次处理量 <input v-model.number="taskTotal" type="number" min="1" /></label>
      <button type="button" :disabled="creating" @click="createTask">{{ creating?'正在提交…':'创建任务记录' }}</button>
      <div v-if="latestTask" class="latest-task"><span>{{ latestTask.code }}</span><strong>{{ statusLabel(latestTask.status) }} · {{ latestTask.progress }}%</strong><small>保留至 {{ latestTask.retentionUntil }}</small><button v-if="latestTask.status==='running'" @click="operate('cancel')">取消</button><button v-else-if="latestTask.status==='failed'" @click="operate('retry')">重试</button></div>
    </section>
    <component :is="current.component" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowLeft } from '@element-plus/icons-vue'
import IpLookup from '@/views/legacy-tools/ip-lookup/index.vue'
import PsCheck from '@/views/legacy-tools/photo-ps-check/index.vue'
import StoreCompetitor from '@/views/legacy-tools/store-competitor/index.vue'
import InvoiceVerify from '@/views/legacy-tools/invoice-verify/index.vue'
import ExcelTool from '@/views/legacy-tools/excel-tool/index.vue'
import { reportToolOperationsRepository, type OperationTask, type ToolWorkspace } from '@/api/reportToolOperations'

const props = defineProps<{ tool:'ip'|'ps'|'competitor'|'invoice'|'excel' }>()
const router = useRouter()
const definitions = {
  ip:{ title:'IP 地址归属地查询', eyebrow:'IP INTELLIGENCE', component:IpLookup },
  ps:{ title:'图片 PS 篡改验证', eyebrow:'IMAGE FORENSICS', component:PsCheck },
  competitor:{ title:'门店周边竞品分析', eyebrow:'STORE ANALYSIS', component:StoreCompetitor },
  invoice:{ title:'发票真伪与红冲查验', eyebrow:'INVOICE VERIFY', component:InvoiceVerify },
  excel:{ title:'Excel 表格整合/拆分', eyebrow:'TABLE WORKBENCH', component:ExcelTool }
}
const current = computed(() => definitions[props.tool])
const workspace=ref<ToolWorkspace|null>(null),latestTask=ref<OperationTask|null>(null),taskTotal=ref(1),creating=ref(false)
const quota=computed(()=>workspace.value?.catalog.find(item=>item.id===props.tool))
function statusLabel(status:string){return status==='completed'?'已完成':status==='failed'?'失败':status==='cancelled'?'已取消':status==='queued'?'排队中':'运行中'}
async function createTask(){creating.value=true;try{const filters=props.tool==='excel'?{operation:'merge'}:{legacyBridge:'pending'};const response=await reportToolOperationsRepository.createToolTask(props.tool,taskTotal.value,filters);latestTask.value=response.data.task}finally{creating.value=false}}
async function operate(action:'cancel'|'retry'){if(!latestTask.value)return;const response=await reportToolOperationsRepository.toolTaskAction(latestTask.value.code,action);latestTask.value=response.data.task}
let pollTimer:number|undefined
async function refreshTask(){try{const response=await reportToolOperationsRepository.tools();workspace.value=response.data;const currentTask=response.data.tasks.find(item=>item.toolId===props.tool)||null;latestTask.value=currentTask;const busy=currentTask&&(currentTask.status==='queued'||currentTask.status==='running');if(busy&&!pollTimer)pollTimer=window.setInterval(()=>{void refreshTask()},6500);if(!busy&&pollTimer){window.clearInterval(pollTimer);pollTimer=undefined}}catch{/* 不阻断旧工具使用 */}}
onMounted(()=>{void refreshTask()})
onUnmounted(()=>{if(pollTimer)window.clearInterval(pollTimer)})
</script>

<style scoped>
.unified-task-bar{max-width:1500px;display:grid;grid-template-columns:1fr auto auto minmax(360px,1fr);align-items:center;gap:14px;margin:0 auto 12px;padding:12px 14px;border:1px solid rgba(0,88,109,.12);border-radius:13px;background:linear-gradient(100deg,rgba(0,88,109,.04),rgba(58,239,208,.08))}.unified-task-bar>div:first-child span,.unified-task-bar>div:first-child strong,.unified-task-bar>div:first-child small{display:block}.unified-task-bar>div:first-child span{color:var(--linsy-vitality-strong);font-size: 12px;font-weight:800;letter-spacing:.12em}.unified-task-bar>div:first-child strong{font-size:13px}.unified-task-bar small{color:var(--color-text-tertiary);font-size: 12px}.unified-task-bar label{color:var(--color-text-secondary);font-size: 12px}.unified-task-bar input{width:70px;margin-left:6px;padding:7px;border:1px solid var(--color-border);border-radius:7px}.unified-task-bar>button,.latest-task button{padding:8px 11px;border:0;border-radius:8px;color:white;background:var(--linsy-immersive);cursor:pointer}.latest-task{display:grid;grid-template-columns:1fr auto;gap:2px 12px;padding-left:14px;border-left:1px solid var(--color-border)}.latest-task span,.latest-task strong{font-size: 12px}.latest-task small{grid-column:1}.latest-task button{grid-column:2;grid-row:1/3;padding:5px 9px}
.migrated-tool-view{padding:18px 22px 45px}.tool-return-bar{max-width:1500px;display:flex;align-items:center;gap:16px;margin:0 auto 10px;padding:11px 14px;border:1px solid var(--color-border);border-radius:13px;background:rgba(255,255,255,.88);box-shadow:var(--shadow-card)}.tool-return-bar button{display:flex;align-items:center;gap:6px;padding:8px 10px;border:0;border-radius:8px;color:var(--linsy-immersive);font-weight:700;background:var(--linsy-vitality-soft);cursor:pointer}.tool-return-bar>div{padding-left:15px;border-left:1px solid var(--color-border)}.tool-return-bar span,.tool-return-bar strong{display:block}.tool-return-bar span{color:var(--linsy-vitality-strong);font-size: 12px;font-weight:800;letter-spacing:.13em}.tool-return-bar strong{margin-top:2px;font-size:13px}.tool-return-bar em{margin-left:auto;padding:5px 8px;border-radius:7px;color:#237866;font-size: 12px;font-style:normal;background:#e3f7f2}.migrated-tool-view :deep(.ip-lookup-page),.migrated-tool-view :deep(.photo-ps-check-container),.migrated-tool-view :deep(.invoice-verify-container),.migrated-tool-view :deep(.store-competitor-page),.migrated-tool-view :deep(.excel-tool-page){padding:0;background:transparent;min-height:0}@media(max-width:760px){.migrated-tool-view{padding:12px}.tool-return-bar>div,.tool-return-bar em{display:none}}
</style>
