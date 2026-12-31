<template>
  <div class="tool-center">
    <header class="tool-hero">
      <div>
        <p>AUDIT &amp; SUPERVISION TOOLKIT</p>
        <h1>审监工具中心</h1>
        <span>集中使用数据查询、数据核验、图像取证与经营分析工具，原有工具能力和操作流程已迁移至新平台。</span>
      </div>
      <label class="tool-search">
        <el-icon><Search /></el-icon>
        <input v-model.trim="keyword" type="search" placeholder="搜索工具名称或使用场景" />
      </label>
    </header>

    <nav class="category-tabs" aria-label="工具分类">
      <button v-for="item in categories" :key="item.value" type="button" :class="{ active: category === item.value }" @click="selectCategory(item.value)">
        {{ item.label }}<b>{{ item.count }}</b>
      </button>
    </nav>

    <section class="shortcut-section">
      <header><div><span>MY TOOL SHORTCUTS</span><h2>我的工具快捷入口</h2><p>订阅常用工具后会显示在这里，减少重复查找。</p></div><strong>{{ subscribedTools.length }} 项订阅</strong></header>
      <div v-if="subscribedTools.length" class="featured-grid">
      <article v-for="tool in subscribedTools" :key="tool.id" :class="['featured-card', tool.theme]" @click="openTool(tool.path)">
        <div class="tool-icon"><el-icon><component :is="tool.icon" /></el-icon></div>
        <div class="featured-copy"><span>{{ tool.eyebrow }}</span><h2>{{ tool.title }}</h2><p>{{ tool.description }}</p></div>
        <div class="featured-meta"><em>{{ tool.capabilities[0] }}</em><em>{{ tool.capabilities[1] }}</em></div>
        <div class="featured-actions"><button type="button" class="unsubscribe" @click.stop="toggleToolSubscription(tool.id)">取消订阅</button><button type="button">进入工具 <el-icon><ArrowRight /></el-icon></button></div>
      </article>
      </div>
      <div v-else class="shortcut-empty"><div>☆</div><strong>还没有订阅工具</strong><span>在下方工具目录点击“订阅”，常用工具就会出现在这里。</span></div>
    </section>

    <section v-if="operationWorkspace" class="task-overview">
      <header><div><span>UNIFIED TASK CENTER</span><h2>统一任务与额度</h2><p>集中查看四项工具的今日配额、执行进度、失败重试及结果保留期。</p></div><strong>{{ operationWorkspace.summary.running }} 个任务运行中</strong></header>
      <div class="quota-grid"><article v-for="quota in operationWorkspace.catalog" :key="quota.id"><div><strong>{{ quota.name }}</strong><span>结果保留 {{ quota.retentionDays }} 天</span></div><b>{{ quota.quota.remaining.toLocaleString() }}</b><small>剩余 / {{ quota.quota.daily.toLocaleString() }}</small><div><i :style="{width:`${Math.round(quota.quota.used/quota.quota.daily*100)}%`}"></i></div></article></div>
      <div class="task-list"><article v-for="task in operationWorkspace.tasks" :key="task.code"><div><strong>{{ task.name }}</strong><span>{{ task.code }} · {{ task.operator }}</span></div><div class="task-progress"><i :style="{width:`${task.progress}%`}"></i></div><em :class="task.status">{{ taskStatus(task.status) }} {{ task.progress }}%</em><small>保留至 {{ task.retentionUntil }}</small><button v-if="task.resultReady" @click="downloadTask(task)">下载</button><button v-else-if="task.status==='queued'||task.status==='running'" @click="operateTask(task.code,'cancel')">取消</button><button v-else-if="task.status==='failed'" @click="operateTask(task.code,'retry')">重试</button></article></div>
    </section>

    <section class="tool-catalog">
      <header><div><h2>全部工具</h2><p>按业务场景选择工具，进入后可沿用旧版完整操作流程。</p></div><span>共 {{ filteredTools.length }} 项</span></header>
      <div v-if="filteredTools.length" class="tool-grid">
        <article v-for="tool in filteredTools" :key="tool.id" class="tool-card" @click="openTool(tool.path)">
          <div :class="['tool-icon', tool.theme]"><el-icon><component :is="tool.icon" /></el-icon></div>
          <div class="tool-status"><i></i> 已迁移</div>
          <h3>{{ tool.title }}</h3><p>{{ tool.description }}</p>
          <div class="capabilities"><span v-for="item in tool.capabilities" :key="item">{{ item }}</span></div>
          <footer><small>{{ tool.categoryLabel }}</small><div><button type="button" :class="{subscribed:toolSubscriptions.includes(tool.id)}" @click.stop="toggleToolSubscription(tool.id)">{{ toolSubscriptions.includes(tool.id)?'已订阅':'＋ 订阅' }}</button><button type="button">打开 <el-icon><ArrowRight /></el-icon></button></div></footer>
        </article>
      </div>
      <div v-else class="empty-state">没有找到匹配的工具</div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, type Component } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowRight, Folder, Location, Picture, Search, Shop, Tickets } from '@element-plus/icons-vue'
import { usePersistentSelection } from '@/composables/usePersistentSelection'
import { reportToolOperationsRepository, type OperationTask, type ToolWorkspace } from '@/api/reportToolOperations'

type ToolCategory = 'all' | 'data' | 'forensics' | 'analysis'
interface ToolItem { id:string; title:string; eyebrow:string; description:string; category:Exclude<ToolCategory,'all'>; categoryLabel:string; path:string; icon:Component; theme:string; capabilities:string[] }

const router = useRouter()
const keyword = ref('')
const category = ref<ToolCategory>('all')
const toolSubscriptions = usePersistentSelection('linsy.tool.subscriptions.v1')
const operationWorkspace=ref<ToolWorkspace|null>(null)
const tools:ToolItem[] = [
  { id:'ip', title:'IP 地址归属地查询', eyebrow:'IP INTELLIGENCE', description:'批量导入 IP 地址，解析国家、省市和运营商，支持缓存、离线兜底与结果导出。', category:'data', categoryLabel:'数据查询', path:'/tools/ip-query', icon:Location, theme:'blue', capabilities:['Excel / CSV 批量导入','实时进度与结果导出'] },
  { id:'ps', title:'图片 PS 篡改验证', eyebrow:'IMAGE FORENSICS', description:'检测图片编辑痕迹、ELA 像素异常和疑似贴章风险，支持批量检测与对比查看。', category:'forensics', categoryLabel:'图像取证', path:'/tools/ps-check', icon:Picture, theme:'teal', capabilities:['文件或文件夹上传','ELA 与印章检测'] },
  { id:'competitor', title:'门店周边竞品分析', eyebrow:'STORE ANALYSIS', description:'导入门店位置，检索指定半径内竞品，支持品牌白名单、地图查看与分析报告导出。', category:'analysis', categoryLabel:'经营分析', path:'/tools/competitor-analysis', icon:Shop, theme:'amber', capabilities:['竞品品牌维护','门店明细与地图下钻'] },
  { id:'invoice', title:'发票真伪与红冲查验', eyebrow:'INVOICE VERIFY', description:'批量上传发票图片或 PDF，识别关键要素并查验真伪、红冲状态与异常风险。', category:'data', categoryLabel:'数据核验', path:'/tools/invoice-red-check', icon:Tickets, theme:'coral', capabilities:['图片 / PDF 批量识别','任务记录与报告导出'] },
  { id:'excel', title:'Excel 表格整合/拆分', eyebrow:'TABLE WORKBENCH', description:'多份表格纵向合并，或按列、按行、按工作表拆分，支持 xlsx 与 csv。', category:'data', categoryLabel:'数据整理', path:'/tools/excel', icon:Folder, theme:'amber', capabilities:['多文件纵向合并','按列 / 按行 / 按表拆分'] }
]
const categories = computed(() => [
  { label:'全部工具', value:'all', count:tools.length },
  { label:'数据查询与核验', value:'data', count:tools.filter(t=>t.category==='data').length },
  { label:'图像取证', value:'forensics', count:tools.filter(t=>t.category==='forensics').length },
  { label:'经营分析', value:'analysis', count:tools.filter(t=>t.category==='analysis').length }
])
const filteredTools = computed(() => tools.filter(tool => {
  const matchCategory = category.value === 'all' || tool.category === category.value
  const text = `${tool.title}${tool.description}${tool.capabilities.join('')}`.toLowerCase()
  return matchCategory && text.includes(keyword.value.toLowerCase())
}))
const subscribedTools = computed(() => toolSubscriptions.value.map(id=>tools.find(tool=>tool.id===id)).filter((item):item is ToolItem=>Boolean(item)))
function openTool(path:string){ router.push(path) }
function selectCategory(value:string){ category.value = value as ToolCategory }
async function toggleToolSubscription(id:string){const enabled=!toolSubscriptions.value.includes(id);toolSubscriptions.value=enabled?[...toolSubscriptions.value,id]:toolSubscriptions.value.filter(item=>item!==id);try{await reportToolOperationsRepository.subscribeTool(id,enabled)}catch{toolSubscriptions.value=enabled?toolSubscriptions.value.filter(item=>item!==id):[...toolSubscriptions.value,id]}}
function taskStatus(status:string){return status==='completed'?'已完成':status==='failed'?'失败':status==='cancelled'?'已取消':status==='queued'?'排队中':'运行中'}
async function operateTask(code:string,action:'cancel'|'retry'){const response=await reportToolOperationsRepository.toolTaskAction(code,action);if(!operationWorkspace.value)return;const index=operationWorkspace.value.tasks.findIndex(item=>item.code===code);if(index>=0)operationWorkspace.value.tasks[index]=response.data.task}
async function downloadTask(task:OperationTask){
  try{
    const blob=await reportToolOperationsRepository.downloadToolResult(task.code) as unknown as Blob
    const url=URL.createObjectURL(blob)
    const link=document.createElement('a')
    link.href=url
    link.download=task.resultFileName||`${task.code}.csv`
    link.click()
    URL.revokeObjectURL(url)
  }catch{/* 保持静默，任务列表仍可操作 */}
}
let pollTimer:number|undefined
async function loadWorkspace(){try{const response=await reportToolOperationsRepository.tools();operationWorkspace.value=response.data;if(!toolSubscriptions.value.length)toolSubscriptions.value=[...response.data.subscriptions];const running=response.data.tasks.some(item=>item.status==='queued'||item.status==='running');if(running&&!pollTimer)pollTimer=window.setInterval(()=>{void refreshWhileRunning()},6500);if(!running&&pollTimer){window.clearInterval(pollTimer);pollTimer=undefined}}catch{/* 旧工具入口仍可独立使用 */}}
async function refreshWhileRunning(){try{const response=await reportToolOperationsRepository.tools();operationWorkspace.value=response.data;const running=response.data.tasks.some(item=>item.status==='queued'||item.status==='running');if(!running&&pollTimer){window.clearInterval(pollTimer);pollTimer=undefined}}catch{/* ignore */}}
onMounted(()=>{void loadWorkspace()})
onUnmounted(()=>{if(pollTimer)window.clearInterval(pollTimer)})
</script>

<style scoped>
.task-overview{margin-bottom:14px;padding:20px;border:1px solid var(--color-border);border-radius:18px;background:white;box-shadow:var(--shadow-card)}.task-overview>header{display:flex;align-items:flex-start;justify-content:space-between;margin-bottom:14px}.task-overview>header span{color:var(--linsy-vitality-strong);font-size: 12px;font-weight:800;letter-spacing:.14em}.task-overview>header h2{margin:4px 0 3px;font-size:19px}.task-overview>header p{margin:0;color:var(--color-text-tertiary);font-size:12px}.task-overview>header>strong{color:var(--linsy-immersive);font-size:12px}.quota-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:9px}.quota-grid article{padding:12px;border-radius:11px;background:#f6f9f8}.quota-grid article>div:first-child{display:flex;justify-content:space-between;gap:8px}.quota-grid strong,.quota-grid span{font-size: 12px}.quota-grid span,.quota-grid small{color:var(--color-text-tertiary)}.quota-grid b{display:block;margin-top:10px;color:var(--linsy-immersive);font-size:22px}.quota-grid article>div:last-child,.task-progress{height:5px;margin-top:8px;overflow:hidden;border-radius:9px;background:#dfe9e7}.quota-grid i,.task-progress i{display:block;height:100%;border-radius:9px;background:linear-gradient(90deg,var(--linsy-immersive),var(--linsy-vitality))}.task-list{margin-top:12px;border-top:1px solid var(--color-border)}.task-list article{display:grid;grid-template-columns:1.4fr 1fr 100px 150px 58px;align-items:center;gap:12px;padding:11px 3px;border-bottom:1px solid var(--color-border)}.task-list strong,.task-list span{display:block}.task-list strong{font-size:12px}.task-list span,.task-list small{color:var(--color-text-tertiary);font-size: 12px}.task-list em{font-size: 12px;font-style:normal}.task-list em.failed{color:#cf5b59}.task-list em.completed{color:#16826e}.task-list button{padding:6px;border:0;border-radius:7px;color:var(--linsy-immersive);background:var(--linsy-vitality-soft);cursor:pointer}
.tool-center{max-width:1680px;margin:0 auto;padding:30px 32px 56px;color:var(--color-text)}.tool-hero{display:flex;align-items:flex-end;justify-content:space-between;gap:28px;margin-bottom:20px}.tool-hero p{margin:0 0 7px;color:var(--linsy-vitality-strong);font-size:12px;font-weight:800;letter-spacing:.16em}.tool-hero h1{margin:0;color:var(--linsy-immersive-deep);font-size:34px;letter-spacing:-.04em}.tool-hero>div>span{display:block;max-width:820px;margin-top:8px;color:var(--color-text-secondary);font-size:15px;line-height:1.7}.tool-search{width:340px;height:44px;display:flex;align-items:center;gap:9px;padding:0 13px;border:1px solid var(--color-border);border-radius:13px;color:var(--color-text-tertiary);background:white;box-shadow:var(--shadow-card)}.tool-search input{flex:1;min-width:0;border:0;outline:0;background:transparent}.category-tabs{width:max-content;display:flex;gap:5px;margin-bottom:14px;padding:5px;border:1px solid var(--color-border);border-radius:12px;background:rgba(255,255,255,.82)}.category-tabs button{padding:8px 13px;border:0;border-radius:8px;color:var(--color-text-secondary);background:transparent;cursor:pointer}.category-tabs button.active{color:var(--linsy-immersive);font-weight:700;background:var(--linsy-vitality-soft)}.category-tabs b{margin-left:5px;font-size: 12px}.shortcut-section{margin-bottom:14px;padding:20px;border:1px solid rgba(0,88,109,.1);border-radius:18px;background:linear-gradient(135deg,rgba(0,88,109,.045),rgba(58,239,208,.08));box-shadow:var(--shadow-card)}.shortcut-section>header{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;margin-bottom:14px}.shortcut-section>header span{color:var(--linsy-vitality-strong);font-size: 12px;font-weight:800;letter-spacing:.14em}.shortcut-section>header h2{margin:4px 0 3px;color:var(--linsy-immersive-deep);font-size:19px}.shortcut-section>header p{margin:0;color:var(--color-text-tertiary);font-size:12px}.shortcut-section>header>strong{padding:6px 9px;border-radius:8px;color:var(--linsy-immersive);font-size: 12px;background:white}.featured-grid{display:grid;grid-template-columns:1.2fr 1fr;gap:14px}.featured-card{position:relative;display:grid;grid-template-columns:auto 1fr auto;align-items:start;gap:16px;min-height:190px;padding:24px;overflow:hidden;border-radius:18px;color:white;box-shadow:var(--shadow-card);cursor:pointer}.featured-card::after{content:'';position:absolute;width:230px;height:230px;right:-80px;bottom:-140px;border:45px solid rgba(255,255,255,.07);border-radius:50%}.featured-card.teal{background:linear-gradient(125deg,#004957,#007778 72%,#04a58f)}.featured-card.blue{background:linear-gradient(125deg,#123e63,#176a8a 72%,#239bb0)}.featured-card.amber{background:linear-gradient(125deg,#76500b,#a97613 72%,#c69432)}.featured-card.coral{background:linear-gradient(125deg,#74413d,#a75d57 72%,#cf7971)}.tool-icon{width:48px;height:48px;display:grid;place-items:center;border-radius:14px;font-size:23px;background:rgba(255,255,255,.13)}.featured-copy span{color:var(--linsy-vitality);font-size: 12px;font-weight:800;letter-spacing:.14em}.featured-copy h2{margin:6px 0 8px;font-size:22px}.featured-copy p{max-width:640px;margin:0;color:rgba(255,255,255,.72);font-size:12px;line-height:1.7}.featured-meta{grid-column:2;display:flex;gap:7px;align-self:end}.featured-meta em{padding:5px 8px;border:1px solid rgba(255,255,255,.12);border-radius:7px;font-size: 12px;font-style:normal;background:rgba(255,255,255,.07)}.featured-actions{position:relative;z-index:1;grid-column:3;grid-row:1/3;align-self:end;display:flex;flex-direction:column;align-items:stretch;gap:7px}.featured-actions button{display:flex;align-items:center;justify-content:center;gap:6px;padding:9px 13px;border:0;border-radius:9px;color:#004d5d;font-weight:700;background:var(--linsy-vitality);cursor:pointer}.featured-actions button.unsubscribe{border:1px solid rgba(255,255,255,.2);color:white;background:rgba(255,255,255,.08)}.shortcut-empty{display:flex;min-height:112px;align-items:center;justify-content:center;flex-direction:column;border:1px dashed rgba(0,88,109,.2);border-radius:13px;color:var(--color-text-tertiary);background:rgba(255,255,255,.58)}.shortcut-empty div{color:var(--linsy-vitality-strong);font-size:25px}.shortcut-empty strong{margin:3px 0 4px;color:var(--linsy-immersive);font-size:13px}.shortcut-empty span{font-size: 12px}.tool-catalog{border:1px solid var(--color-border);border-radius:18px;background:white;box-shadow:var(--shadow-card)}.tool-catalog>header{display:flex;align-items:center;justify-content:space-between;padding:18px 20px;border-bottom:1px solid var(--color-border)}.tool-catalog h2{margin:0;font-size:19px}.tool-catalog header p{margin:5px 0 0;color:var(--color-text-tertiary);font-size: 12px}.tool-catalog>header>span{color:var(--color-text-tertiary);font-size: 12px}.tool-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;padding:14px}.tool-card{position:relative;display:flex;min-height:245px;flex-direction:column;padding:18px;border:1px solid var(--color-border);border-radius:14px;cursor:pointer;transition:var(--motion)}.tool-card:hover{transform:translateY(-2px);border-color:rgba(58,239,208,.65);box-shadow:0 14px 30px rgba(0,70,80,.09)}.tool-card .tool-icon{color:var(--linsy-immersive);background:var(--linsy-vitality-soft)}.tool-card .tool-icon.blue{color:#176a8a;background:#e3f3f7}.tool-card .tool-icon.purple{color:#705cad;background:#eeeafd}.tool-card .tool-icon.amber{color:#a86e0a;background:#fff1ce}.tool-card .tool-icon.coral{color:#b65f59;background:#ffe9e6}.tool-status{position:absolute;top:18px;right:18px;color:#31816f;font-size: 12px}.tool-status i{display:inline-block;width:6px;height:6px;margin-right:4px;border-radius:50%;background:#42c9ad}.tool-card h3{margin:16px 0 7px;font-size:16px}.tool-card>p{margin:0;color:var(--color-text-secondary);font-size: 12px;line-height:1.7}.capabilities{display:flex;flex-wrap:wrap;gap:6px;margin-top:13px}.capabilities span{padding:5px 7px;border-radius:7px;color:var(--color-text-secondary);font-size: 12px;background:#f2f6f5}.tool-card footer{display:flex;align-items:center;justify-content:space-between;margin-top:auto;padding-top:15px}.tool-card footer small{color:var(--color-text-tertiary)}.tool-card footer>div{display:flex;align-items:center;gap:7px}.tool-card footer button{display:flex;align-items:center;gap:4px;border:0;color:var(--linsy-immersive);font-size:12px;font-weight:700;background:transparent;cursor:pointer}.tool-card footer button:first-child{padding:5px 8px;border-radius:7px;color:var(--color-text-secondary);background:#f1f5f4}.tool-card footer button:first-child.subscribed{color:#087866;background:var(--linsy-vitality-soft)}.empty-state{padding:64px;text-align:center;color:var(--color-text-tertiary)}
@media(max-width:1100px){.featured-grid{grid-template-columns:1fr}.tool-grid{grid-template-columns:repeat(2,1fr)}}@media(max-width:760px){.tool-center{padding:22px 16px 40px}.tool-hero{align-items:flex-start;flex-direction:column}.tool-search{width:100%}.category-tabs{width:100%;overflow-x:auto}.category-tabs button{white-space:nowrap}.tool-grid{grid-template-columns:1fr}.featured-card{grid-template-columns:auto 1fr}.featured-card>button{grid-column:2;grid-row:auto;justify-self:start}.featured-meta{display:none}}
</style>
