<template>
  <div class="risk-library-page">
    <header class="page-hero">
      <div>
        <p>RISK TAXONOMY LIBRARY</p>
        <h1>风险类型库</h1>
        <span>统一维护一级、二级、三级风险类型，为案件、审计问题、模型规则和风险覆盖率提供标准分类口径。</span>
      </div>
      <div class="hero-actions">
        <button v-if="canWrite" type="button" @click="importVisible = true"><el-icon><Upload /></el-icon>批量导入</button>
        <button v-if="canWrite" class="primary" type="button" @click="openCreate"><el-icon><Plus /></el-icon>新增风险类型</button>
      </div>
    </header>

    <section class="metric-grid" aria-label="风险类型库概览">
      <article><span>一级风险</span><strong>{{ level1Options.length }}</strong><small>企业风险主分类</small><i class="green"><el-icon><Collection /></el-icon></i></article>
      <article><span>二级风险</span><strong>{{ level2Total }}</strong><small>业务风险领域</small><i class="blue"><el-icon><Files /></el-icon></i></article>
      <article><span>三级风险</span><strong>{{ records.length }}</strong><small>可引用风险类型</small><i class="purple"><el-icon><Connection /></el-icon></i></article>
      <article><span>本月变更</span><strong>{{ changeCount }}</strong><small>均已保留版本记录</small><i class="orange"><el-icon><Clock /></el-icon></i></article>
    </section>

    <section class="library-shell">
      <aside class="taxonomy-panel">
        <header><div><h2>分类导航</h2><p>点击分类快速筛选明细</p></div><button title="清除分类筛选" @click="clearCategory"><el-icon><Refresh /></el-icon></button></header>
        <button class="all-category" :class="{active:!filters.level1}" @click="clearCategory">
          <span><el-icon><Grid /></el-icon>全部风险类型</span><b>{{ records.length }}</b>
        </button>
        <div v-for="group in taxonomy" :key="group.name" class="tree-group">
          <button :class="{active:filters.level1===group.name&&!filters.level2}" @click="selectLevel1(group.name)">
            <i :class="group.tone"></i><span><strong>{{ group.name }}</strong><small>{{ group.children.length }} 个二级风险</small></span><b>{{ group.count }}</b><el-icon><ArrowRight /></el-icon>
          </button>
          <div v-if="filters.level1===group.name">
            <button v-for="child in group.children" :key="child.name" :class="{active:filters.level2===child.name}" @click="selectLevel2(group.name,child.name)">
              <span>{{ child.name }}</span><b>{{ child.count }}</b>
            </button>
          </div>
        </div>
        <footer><el-icon><InfoFilled /></el-icon><span>风险类型被其他业务引用后仍可调整，系统会保留每次修改前的历史版本。</span></footer>
      </aside>

      <main class="content-panel">
        <div class="content-head">
          <div><h2>{{ filters.level2 || filters.level1 || '全部风险类型' }}</h2><p>当前显示 {{ filteredRecords.length }} 条风险类型记录</p></div>
          <div class="view-switch" role="tablist" aria-label="风险类型库视图">
            <button :class="{active:viewMode==='table'}" @click="viewMode='table'"><el-icon><List /></el-icon>明细列表</button>
            <button :class="{active:viewMode==='cards'}" @click="viewMode='cards'"><el-icon><Grid /></el-icon>分类卡片</button>
          </div>
        </div>

        <div class="filter-bar">
          <el-input
            v-model="filters.keyword"
            class="search-control"
            clearable
            :prefix-icon="Search"
            placeholder="搜索一、二、三级风险、备注或案例"
          />
          <el-select
            v-model="filters.level1"
            filterable
            clearable
            value-on-clear=""
            placeholder="全部一级风险"
            style="width: 170px"
            @change="filters.level2 = ''"
          >
            <el-option value="" label="全部一级风险" />
            <el-option v-for="item in level1Options" :key="item" :value="item" :label="item" />
          </el-select>
          <el-select
            v-model="filters.level2"
            filterable
            clearable
            value-on-clear=""
            placeholder="全部二级风险"
            style="width: 170px"
          >
            <el-option value="" label="全部二级风险" />
            <el-option v-for="item in filteredLevel2Options" :key="item" :value="item" :label="item" />
          </el-select>
          <button class="reset" @click="resetFilters"><el-icon><Refresh /></el-icon>重置</button>
        </div>

        <div v-if="viewMode==='table'" class="table-wrap">
          <table>
            <thead><tr><th>一级风险</th><th>二级风险</th><th>三级风险类型</th><th>备注 / 适用场景</th><th>典型案例</th><th>版本</th><th>调整人</th><th>更新时间</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="row in filteredRecords" :key="row.id" @click="selectedId=row.id">
                <td><span class="level-one"><i :class="toneFor(row.level1)"></i>{{ row.level1 }}</span></td>
                <td>{{ row.level2 }}</td>
                <td><strong>{{ row.level3 }}</strong></td>
                <td><span class="ellipsis" :title="row.remark">{{ row.remark || '—' }}</span></td>
                <td><span class="ellipsis" :title="row.example">{{ row.example || '—' }}</span></td>
                <td><em class="version">V{{ row.version }}</em></td>
                <td>{{ row.adjuster }}</td>
                <td>{{ row.updatedAt }}</td>
                <td class="actions"><button @click.stop="openHistory(row)">历史</button><button v-if="canWrite" @click.stop="openEdit(row)">编辑</button><button v-if="canWrite" class="danger" @click.stop="removeRecord(row)">删除</button></td>
              </tr>
              <tr v-if="!filteredRecords.length"><td colspan="9" class="empty"><el-icon><FolderDelete /></el-icon><strong>没有匹配的风险类型</strong><span>请调整筛选条件或新增风险类型。</span></td></tr>
            </tbody>
          </table>
        </div>

        <div v-else class="risk-card-grid">
          <article v-for="row in filteredRecords" :key="row.id" @click="canWrite ? openEdit(row) : openHistory(row)">
            <header><span><i :class="toneFor(row.level1)"></i>{{ row.level1 }}</span><em>V{{ row.version }}</em></header>
            <small>{{ row.level2 }}</small><h3>{{ row.level3 }}</h3><p>{{ row.remark || '暂无补充说明' }}</p>
            <footer><span>{{ row.adjuster }} · {{ row.updatedAt }}</span><button @click.stop="openHistory(row)">版本历史</button></footer>
          </article>
        </div>
      </main>
    </section>

    <el-dialog v-model="editorVisible" :title="editingId ? '编辑风险类型' : '新增风险类型'" width="720px" destroy-on-close>
      <div class="editor-hint"><el-icon><InfoFilled /></el-icon><span>一级 + 二级 + 三级风险组合不可重复；编辑保存后将自动生成新的历史版本。</span></div>
      <form class="risk-form" @submit.prevent="saveRecord">
        <label><span>一级风险 <b>*</b></span><input v-model.trim="form.level1" required list="level1-list" placeholder="例如：经营管理风险" /><datalist id="level1-list"><option v-for="item in level1Options" :key="item" :value="item" /></datalist></label>
        <label><span>二级风险 <b>*</b></span><input v-model.trim="form.level2" required placeholder="例如：渠道管理" /></label>
        <label class="wide"><span>三级风险类型 <b>*</b></span><input v-model.trim="form.level3" required placeholder="请输入可被业务引用的具体风险类型" /></label>
        <label class="wide"><span>备注 / 适用场景</span><textarea v-model.trim="form.remark" rows="3" placeholder="说明风险定义、识别口径和适用业务场景"></textarea></label>
        <label class="wide"><span>典型案例</span><textarea v-model.trim="form.example" rows="3" placeholder="补充典型案例，帮助业务人员理解分类口径"></textarea></label>
        <label><span>调整人</span><input v-model.trim="form.adjuster" placeholder="请输入调整人" /></label>
        <label><span>修改说明 <b v-if="editingId">*</b></span><input v-model.trim="form.modifyDescription" :required="Boolean(editingId)" placeholder="说明本次新增或调整原因" /></label>
      </form>
      <template #footer><button class="dialog-cancel" @click="editorVisible=false">取消</button><button class="dialog-save" @click="saveRecord">{{ editingId ? '保存并生成新版本' : '创建风险类型' }}</button></template>
    </el-dialog>

    <el-dialog v-model="historyVisible" title="风险类型版本历史" width="900px">
      <div v-if="historyTarget" class="history-summary"><div><span>风险类型</span><strong>{{ historyTarget.level1 }} / {{ historyTarget.level2 }} / {{ historyTarget.level3 }}</strong></div><em>当前 V{{ historyTarget.version }}</em></div>
      <div class="timeline">
        <article v-for="item in currentHistory" :key="item.historyId || `current-${item.version}`" :class="{current:item.version===historyTarget?.version}">
          <i></i><div><header><strong>版本 V{{ item.version }}</strong><span>{{ item.version===historyTarget?.version ? '当前版本' : '历史版本' }}</span><time>{{ item.updatedAt }}</time></header><p>{{ item.modifyDescription || '创建风险类型记录' }}</p><dl><div><dt>三级风险</dt><dd>{{ item.level3 }}</dd></div><div><dt>调整人</dt><dd>{{ item.adjuster }}</dd></div><div class="wide"><dt>备注</dt><dd>{{ item.remark || '—' }}</dd></div></dl><footer v-if="item.version!==historyTarget?.version && canWrite"><button @click="compareVersion=item">版本对比</button><button @click="rollback(item)">回滚至此版本</button></footer></div>
        </article>
      </div>
    </el-dialog>

    <el-dialog v-model="compareVisible" title="版本字段对比" width="860px">
      <div v-if="compareVersion&&historyTarget" class="compare-grid"><section><span>历史版本 V{{ compareVersion.version }}</span><h3>{{ compareVersion.level3 }}</h3><p>{{ compareVersion.remark || '—' }}</p><small>{{ compareVersion.adjuster }} · {{ compareVersion.updatedAt }}</small></section><section class="current"><span>当前版本 V{{ historyTarget.version }}</span><h3>{{ historyTarget.level3 }}</h3><p>{{ historyTarget.remark || '—' }}</p><small>{{ historyTarget.adjuster }} · {{ historyTarget.updatedAt }}</small></section></div>
    </el-dialog>

    <el-dialog v-model="importVisible" title="批量导入风险类型" width="560px">
      <div class="upload-zone"><el-icon><UploadFilled /></el-icon><strong>拖拽 Excel 文件到此处</strong><span>支持 .xlsx。列名使用一级风险、二级风险、三级风险，备注和例子可选。</span><input type="file" accept=".xlsx" @change="chooseImportFile" /><em v-if="importFileName">已选择：{{ importFileName }}</em></div>
      <button class="template-button" @click="downloadTemplate"><el-icon><Download /></el-icon>下载导入模板</button>
      <template #footer><button class="dialog-cancel" @click="importVisible=false">取消</button><button class="dialog-save" :disabled="!importFileName" @click="completeImport">开始导入</button></template>
    </el-dialog>

    <Transition name="toast"><div v-if="toast" class="toast"><el-icon><CircleCheck /></el-icon>{{ toast }}</div></Transition>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ArrowRight, CircleCheck, Clock, Collection, Connection, Download, Files, FolderDelete, Grid, InfoFilled, List, Plus, Refresh, Search, Upload, UploadFilled } from '@element-plus/icons-vue'
import { riskGovernanceRepository, type RiskTypeRecord } from '@/api/riskGovernance'
import { authStore } from '@/stores/auth'

const authRequired = import.meta.env.VITE_AUTH_ENABLED !== 'false'
const canWrite = computed(() => !authRequired || authStore.can('risk:governance:write'))
const seeds:RiskTypeRecord[]=[
  {id:1,level1:'廉洁风险',level2:'利益冲突',level3:'员工与供应商存在未申报关联关系',remark:'适用于采购、招商、经销商管理等涉及外部合作方的业务活动。',example:'员工近亲属实际控制的公司参与公司采购项目。',modifyDescription:'初始化风险分类口径',adjuster:'林智远',version:3,updatedAt:'2026-11-02',status:'active',referenceCount:18},
  {id:2,level1:'廉洁风险',level2:'商业贿赂',level3:'收受合作方财物或不当利益',remark:'识别员工利用职务便利收受现金、礼品、回扣或其他利益。',example:'供应商通过购物卡、旅游安排影响采购决策。',modifyDescription:'补充识别案例',adjuster:'何静',version:2,updatedAt:'2026-10-28',status:'active',referenceCount:12},
  {id:3,level1:'经营管理风险',level2:'渠道管理',level3:'经销商业绩跨区域转移',remark:'识别通过调整订单归属、客户归属等方式转移业绩的行为。',example:'将 A 区域订单录入 B 区域门店以规避考核。',modifyDescription:'新增渠道管理分类',adjuster:'阿元',version:1,updatedAt:'2026-10-25',status:'active',referenceCount:9},
  {id:4,level1:'经营管理风险',level2:'采购管理',level3:'采购询比价过程不充分',remark:'适用于采购立项、寻源、询价、定标过程。',example:'采购项目仅有单一报价且无合理说明。',modifyDescription:'调整分类表述',adjuster:'林智远',version:4,updatedAt:'2026-11-01',status:'active',referenceCount:24}
]
const records=ref<RiskTypeRecord[]>([])
const filters=reactive({keyword:'',level1:'',level2:''})
const viewMode=ref<'table'|'cards'>('table');const editorVisible=ref(false);const historyVisible=ref(false);const importVisible=ref(false);const compareVisible=ref(false)
const editingId=ref<number|null>(null);const historyTarget=ref<RiskTypeRecord|null>(null);const compareVersion=ref<RiskTypeRecord|null>(null);const selectedId=ref<number|null>(null);const importFileName=ref('');const importFile=ref<File|null>(null);const toast=ref('');let timer:number|undefined
const form=reactive({level1:'',level2:'',level3:'',remark:'',example:'',modifyDescription:'',adjuster:''})
const historyStore=reactive<Record<number,RiskTypeRecord[]>>({})
const monthKey=`${new Date().getFullYear()}-${String(new Date().getMonth()+1).padStart(2,'0')}`
const level1Options=computed(()=>[...new Set(records.value.map(item=>item.level1))])
const filteredLevel2Options=computed(()=>[...new Set(records.value.filter(item=>!filters.level1||item.level1===filters.level1).map(item=>item.level2))])
const level2Total=computed(()=>new Set(records.value.map(item=>`${item.level1}/${item.level2}`)).size)
const changeCount=computed(()=>records.value.filter(item=>item.updatedAt.startsWith(monthKey)).length)
const filteredRecords=computed(()=>{const key=filters.keyword.trim().toLowerCase();return records.value.filter(item=>(!filters.level1||item.level1===filters.level1)&&(!filters.level2||item.level2===filters.level2)&&(!key||[item.level1,item.level2,item.level3,item.remark,item.example].some(value=>value.toLowerCase().includes(key))))})
const taxonomy=computed(()=>level1Options.value.map((name,index)=>{const group=records.value.filter(item=>item.level1===name);const children=[...new Set(group.map(item=>item.level2))].map(child=>({name:child,count:group.filter(item=>item.level2===child).length}));return{name,count:group.length,children,tone:['coral','blue','amber','purple'][index%4]}}))
const currentHistory=computed(()=>historyTarget.value ? [historyTarget.value,...(historyStore[historyTarget.value.id]||[])].sort((a,b)=>b.version-a.version):[])
watch(compareVersion,value=>{compareVisible.value=Boolean(value)})
function toneFor(name:string){return taxonomy.value.find(item=>item.name===name)?.tone||'green'}
function clearCategory(){filters.level1='';filters.level2=''}
function selectLevel1(value:string){filters.level1=value;filters.level2=''}
function selectLevel2(parent:string,value:string){filters.level1=parent;filters.level2=value}
function resetFilters(){filters.keyword='';clearCategory()}
function resetForm(){Object.assign(form,{level1:'',level2:'',level3:'',remark:'',example:'',modifyDescription:'',adjuster:''})}
function openCreate(){editingId.value=null;resetForm();editorVisible.value=true}
function openEdit(row:RiskTypeRecord){editingId.value=row.id;Object.assign(form,row);editorVisible.value=true}
function chooseImportFile(event:Event){const file=(event.target as HTMLInputElement).files?.[0]||null;importFile.value=file;importFileName.value=file?.name||''}
async function loadRecords(){const result=await riskGovernanceRepository.workspace();records.value=(result.data.taxonomy||[]).filter(item=>item.status==='active')}
async function saveRecord(){if(!form.level1||!form.level2||!form.level3||editingId.value&& !form.modifyDescription){notify('请完整填写必填项');return}try{const result=await riskGovernanceRepository.upsertTaxonomy({...form,id:editingId.value||undefined,modifyDescription:form.modifyDescription||'创建风险类型'});const index=records.value.findIndex(item=>item.id===result.data.record.id);if(index>=0)records.value.splice(index,1,result.data.record);else records.value.unshift(result.data.record);delete historyStore[result.data.record.id];editorVisible.value=false;notify(`已保存，当前版本 V${result.data.record.version}`)}catch(error:any){notify(error?.response?.data?.message||error?.message||'风险类型保存失败')}}
async function removeRecord(row:RiskTypeRecord){const quoted=`“${row.level3}”`;const message=row.referenceCount?`${quoted}已被 ${row.referenceCount} 个业务引用。停用后不再出现在分类中，历史引用会保留。确认停用？`:`确认停用${quoted}？历史版本会保留。`;if(!window.confirm(message))return;try{await riskGovernanceRepository.disableTaxonomy(row.id,{reason:'用户在风险类型库执行停用',action:'disable'});records.value=records.value.filter(item=>item.id!==row.id);delete historyStore[row.id];notify('已停用，历史版本已保留')}catch(error:any){notify(error?.response?.data?.message||error?.message||'风险类型停用失败')}}
async function openHistory(row:RiskTypeRecord){historyTarget.value=row;historyVisible.value=true;try{const result=await riskGovernanceRepository.taxonomyHistory(row.id);historyStore[row.id]=result.data.items;const current=records.value.find(item=>item.id===row.id);if(current)historyTarget.value=current}catch(error:any){notify(error?.response?.data?.message||error?.message||'版本历史加载失败')}}
async function rollback(item:RiskTypeRecord){if(!historyTarget.value)return;if(!window.confirm(`确认回滚到版本 V${item.version}？当前内容会先写入历史。`))return;try{const result=await riskGovernanceRepository.rollbackTaxonomy(historyTarget.value.id,item.version,item.historyId);const index=records.value.findIndex(row=>row.id===historyTarget.value!.id);if(index>=0)records.value.splice(index,1,result.data.record);historyTarget.value=result.data.record;const history=await riskGovernanceRepository.taxonomyHistory(result.data.record.id);historyStore[result.data.record.id]=history.data.items;notify(`已回滚，当前版本 V${result.data.record.version}`)}catch(error:any){notify(error?.response?.data?.message||error?.message||'目标版本无法回滚')}}
async function downloadTemplate(){try{const blob=await riskGovernanceRepository.downloadTaxonomyTemplate() as unknown as Blob;const url=URL.createObjectURL(blob);const link=document.createElement('a');link.href=url;link.download='风险类型导入模板.xlsx';link.click();URL.revokeObjectURL(url)}catch{notify('导入模板下载失败')}}
async function completeImport(){if(!importFile.value)return;try{const result=await riskGovernanceRepository.importTaxonomy(importFile.value);await loadRecords();importVisible.value=false;importFile.value=null;importFileName.value='';const failed=result.data.failed?`，失败 ${result.data.failed}`:'';notify(`导入完成：新增 ${result.data.created}，更新 ${result.data.updated}${failed}`)}catch(error:any){notify(error?.response?.data?.message||error?.message||'风险类型导入失败')}}
function notify(message:string){toast.value=message;window.clearTimeout(timer);timer=window.setTimeout(()=>toast.value='',2600)}
onMounted(async()=>{try{await loadRecords()}catch{records.value=structuredClone(seeds);notify('风险类型接口暂不可用，当前展示内置样例')}})
</script>

<style scoped>
.risk-library-page{max-width:1760px;margin:0 auto;padding:30px 32px 56px;color:var(--color-text)}.page-hero{display:flex;align-items:flex-end;justify-content:space-between;gap:24px;margin-bottom:18px}.page-hero p{margin:0 0 7px;color:var(--linsy-vitality-strong);font-size:12px;font-weight:800;letter-spacing:.16em}.page-hero h1{margin:0;color:var(--linsy-immersive-deep);font-size:34px;letter-spacing:-.04em}.page-hero span{display:block;max-width:860px;margin-top:9px;color:var(--color-text-secondary);font-size:14px;line-height:1.7}.hero-actions{display:flex;gap:9px}.hero-actions button,.dialog-cancel,.dialog-save{height:42px;display:inline-flex;align-items:center;justify-content:center;gap:7px;padding:0 15px;border:1px solid var(--color-border);border-radius:11px;background:white;cursor:pointer}.hero-actions .primary,.dialog-save{border-color:var(--linsy-immersive);color:white;background:var(--linsy-immersive);box-shadow:0 9px 20px rgba(0,88,109,.16)}.metric-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:13px;margin-bottom:15px}.metric-grid article{position:relative;min-height:116px;padding:18px 20px;overflow:hidden;border:1px solid rgba(0,88,109,.07);border-radius:16px;background:white;box-shadow:var(--shadow-card)}.metric-grid span,.metric-grid strong,.metric-grid small{display:block}.metric-grid span{color:var(--color-text-secondary);font-size:13px}.metric-grid strong{margin:7px 0 3px;font-size:27px}.metric-grid small{color:var(--color-text-tertiary);font-size:12px}.metric-grid article>i{position:absolute;top:20px;right:20px;width:40px;height:40px;display:grid;place-items:center;border-radius:12px;font-size:18px;font-style:normal}.metric-grid article>i .el-icon{position:static;width:auto;height:auto;display:inline-flex}.metric-grid .green{color:#078d77;background:var(--linsy-vitality-soft)}.metric-grid .blue{color:#3579bd;background:var(--color-info-soft)}.metric-grid .purple{color:#7962b1;background:#eeeafd}.metric-grid .orange{color:#bd7419;background:var(--color-warning-soft)}
.library-shell{display:grid;grid-template-columns:300px minmax(0,1fr);gap:15px;align-items:start}.taxonomy-panel,.content-panel{border:1px solid rgba(0,88,109,.07);border-radius:18px;background:white;box-shadow:var(--shadow-card)}.taxonomy-panel{position:sticky;top:16px;padding:15px}.taxonomy-panel>header,.content-head{display:flex;align-items:center;justify-content:space-between}.taxonomy-panel>header{padding:4px 5px 13px}.taxonomy-panel h2,.content-head h2{margin:0;font-size:19px}.taxonomy-panel header p,.content-head p{margin:5px 0 0;color:var(--color-text-tertiary);font-size:12px}.taxonomy-panel header button{width:34px;height:34px;display:grid;place-items:center;border:1px solid var(--color-border);border-radius:9px;background:white}.all-category,.tree-group>button{width:100%;display:flex;align-items:center;gap:9px;padding:11px;border:0;border-radius:10px;text-align:left;background:transparent;cursor:pointer}.all-category span{display:flex;align-items:center;gap:8px;flex:1}.all-category b,.tree-group b{min-width:24px;padding:3px 6px;border-radius:7px;color:var(--color-text-secondary);font-size:11px;text-align:center;background:#edf3f2}.all-category.active,.tree-group>button.active{color:var(--linsy-immersive);font-weight:700;background:var(--linsy-vitality-soft)}.tree-group{margin-top:3px}.tree-group>button>i,.level-one i,.risk-card-grid header i{width:8px;height:8px;flex:0 0 8px;border-radius:50%}.coral{background:#e56f68}.blue{background:#4d87ad}.amber{background:#dda347}.purple{background:#826db4}.green{background:#27a88d}.tree-group>button>span{min-width:0;flex:1}.tree-group strong,.tree-group small{display:block}.tree-group strong{font-size:13px}.tree-group small{margin-top:3px;color:var(--color-text-tertiary);font-size:11px;font-weight:400}.tree-group>div{margin:2px 0 7px 29px;padding-left:9px;border-left:1px solid #dbe8e5}.tree-group>div button{width:100%;display:flex;justify-content:space-between;padding:8px 9px;border:0;border-radius:8px;color:var(--color-text-secondary);font-size:12px;text-align:left;background:transparent}.tree-group>div button.active{color:var(--linsy-immersive);font-weight:700;background:#f0faf7}.taxonomy-panel>footer{display:flex;gap:8px;margin:16px 4px 2px;padding:12px;border-radius:10px;color:var(--color-text-secondary);font-size:11px;line-height:1.6;background:#f3f8f7}.taxonomy-panel>footer .el-icon{flex:0 0 auto;margin-top:2px;color:var(--linsy-immersive)}
.content-panel{min-width:0;overflow:hidden}.content-head{padding:19px 21px;border-bottom:1px solid var(--color-border)}.view-switch{display:flex;padding:4px;border-radius:10px;background:#edf3f2}.view-switch button{display:flex;align-items:center;gap:6px;padding:7px 11px;border:0;border-radius:7px;color:var(--color-text-secondary);background:transparent}.view-switch button.active{color:var(--linsy-immersive);font-weight:700;background:white;box-shadow:0 2px 7px rgba(0,65,75,.07)}.filter-bar{display:flex;align-items:flex-end;gap:9px;padding:13px 20px;background:#f7faf9}.filter-bar label{display:block}.filter-bar label>span{display:block;margin-bottom:5px;color:var(--color-text-secondary);font-size:11px}.filter-bar select,.search{height:40px;border:1px solid var(--color-border);border-radius:10px;background:white}.filter-bar select{min-width:160px;padding:0 10px;color:var(--color-text-secondary)}.search{width:min(380px,34vw);display:flex;align-items:center;gap:8px;padding:0 11px;color:var(--color-text-tertiary)}.search input{width:100%;border:0;outline:0;background:transparent}.reset{height:40px;display:flex;align-items:center;gap:5px;padding:0 12px;border:1px solid var(--color-border);border-radius:10px;background:white}.table-wrap{overflow-x:auto;overflow-y:hidden;scrollbar-width:thin;scrollbar-color:rgba(0,88,109,.28) transparent}.table-wrap table{width:100%;min-width:1420px;border-collapse:collapse;table-layout:fixed}.table-wrap th{height:48px;padding:0 13px;border-bottom:1px solid var(--color-border);color:var(--color-text-secondary);font-size:12px;text-align:left;background:#fbfdfc}.table-wrap th:nth-child(1){width:145px}.table-wrap th:nth-child(2){width:130px}.table-wrap th:nth-child(3){width:220px}.table-wrap th:nth-child(4),.table-wrap th:nth-child(5){width:230px}.table-wrap th:nth-child(6){width:75px}.table-wrap th:nth-child(7){width:90px}.table-wrap th:nth-child(8){width:110px}.table-wrap th:nth-child(9){width:160px}.table-wrap td{height:64px;padding:10px 13px;border-bottom:1px solid #edf2f1;font-size:12px}.table-wrap tbody tr{cursor:pointer}.table-wrap tbody tr:hover{background:#f5fbf9}.level-one{display:flex;align-items:center;gap:7px}.ellipsis{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.version{padding:4px 7px;border-radius:7px;color:var(--linsy-immersive);font-style:normal;background:var(--linsy-vitality-soft)}.actions{white-space:nowrap}.actions button{padding:4px 6px;border:0;color:var(--linsy-immersive);background:transparent}.actions .danger{color:#d34f59}.empty{height:260px!important;color:var(--color-text-tertiary);text-align:center!important}.empty .el-icon,.empty strong,.empty span{display:block;margin:7px auto}.empty .el-icon{font-size:30px}.risk-card-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:11px;padding:15px}.risk-card-grid article{min-width:0;padding:16px;border:1px solid var(--color-border);border-radius:13px;cursor:pointer;transition:var(--motion)}.risk-card-grid article:hover{transform:translateY(-2px);border-color:#9bded1;box-shadow:0 12px 25px rgba(0,70,80,.08)}.risk-card-grid header,.risk-card-grid footer{display:flex;align-items:center;justify-content:space-between}.risk-card-grid header span{display:flex;align-items:center;gap:7px;color:var(--color-text-secondary);font-size:12px}.risk-card-grid header em{padding:3px 6px;border-radius:6px;color:var(--linsy-immersive);font-size:11px;font-style:normal;background:var(--linsy-vitality-soft)}.risk-card-grid>article>small{display:block;margin-top:14px;color:var(--color-text-tertiary)}.risk-card-grid h3{margin:5px 0 8px;font-size:16px}.risk-card-grid p{height:42px;display:-webkit-box;overflow:hidden;margin:0;color:var(--color-text-secondary);font-size:12px;line-height:1.7;-webkit-box-orient:vertical;-webkit-line-clamp:2}.risk-card-grid footer{margin-top:14px;padding-top:12px;border-top:1px solid var(--color-border);color:var(--color-text-tertiary);font-size:11px}.risk-card-grid footer button{border:0;color:var(--linsy-immersive);background:transparent}
.editor-hint{display:flex;gap:8px;margin-bottom:17px;padding:11px;border-radius:10px;color:var(--color-text-secondary);font-size:12px;background:var(--linsy-immersive-soft)}.risk-form{display:grid;grid-template-columns:1fr 1fr;gap:15px}.risk-form label.wide{grid-column:1/-1}.risk-form label>span{display:block;margin-bottom:6px;color:var(--color-text-secondary);font-size:12px}.risk-form b{color:var(--color-danger)}.risk-form input,.risk-form textarea{width:100%;padding:10px 11px;border:1px solid var(--color-border);border-radius:9px;outline:0;background:#fbfdfc}.risk-form input:focus,.risk-form textarea:focus{border-color:var(--linsy-vitality-strong);box-shadow:0 0 0 3px rgba(58,239,208,.12)}.dialog-cancel,.dialog-save{height:40px}.history-summary{display:flex;align-items:center;justify-content:space-between;margin-bottom:15px;padding:14px;border-radius:11px;background:#f3f8f7}.history-summary span,.history-summary strong{display:block}.history-summary span{color:var(--color-text-tertiary);font-size:11px}.history-summary strong{margin-top:4px}.history-summary em{padding:5px 8px;border-radius:7px;color:var(--linsy-immersive);font-style:normal;background:var(--linsy-vitality-soft)}.timeline{max-height:540px;overflow-y:auto;padding:3px}.timeline article{position:relative;display:grid;grid-template-columns:18px 1fr;gap:10px;padding-bottom:16px}.timeline article>i{position:relative;width:11px;height:11px;margin-top:17px;border:3px solid white;border-radius:50%;background:#87aaa4;box-shadow:0 0 0 2px #c9dbd8}.timeline article>i:after{content:'';position:absolute;top:10px;left:2px;width:1px;height:calc(100% + 115px);background:#dbe7e5}.timeline article:last-child>i:after{display:none}.timeline article.current>i{background:var(--linsy-vitality-strong);box-shadow:0 0 0 2px var(--linsy-immersive)}.timeline article>div{padding:14px;border:1px solid var(--color-border);border-radius:12px}.timeline header{display:flex;align-items:center;gap:8px}.timeline header span{padding:3px 6px;border-radius:6px;color:var(--linsy-immersive);font-size:11px;background:var(--linsy-vitality-soft)}.timeline time{margin-left:auto;color:var(--color-text-tertiary);font-size:11px}.timeline p{color:var(--color-text-secondary);font-size:12px}.timeline dl{display:grid;grid-template-columns:1fr 1fr;gap:7px;margin:0}.timeline dl div{padding:8px;border-radius:8px;background:#f7faf9}.timeline dl .wide{grid-column:1/-1}.timeline dt{color:var(--color-text-tertiary);font-size:11px}.timeline dd{margin:4px 0 0;font-size:12px}.timeline footer{text-align:right}.timeline footer button{margin:10px 0 0 7px;padding:6px 9px;border:1px solid var(--color-border);border-radius:7px;color:var(--linsy-immersive);background:white}.compare-grid{display:grid;grid-template-columns:1fr 1fr;gap:12px}.compare-grid section{padding:18px;border:1px solid var(--color-border);border-radius:13px}.compare-grid section.current{border-color:#a9e5d9;background:#f3fcf9}.compare-grid span{color:var(--color-text-tertiary);font-size:11px}.compare-grid h3{margin:8px 0}.compare-grid p{min-height:54px;color:var(--color-text-secondary);font-size:12px;line-height:1.7}.compare-grid small{color:var(--color-text-tertiary)}.upload-zone{position:relative;display:grid;place-items:center;padding:30px;border:1px dashed #a7c9c3;border-radius:13px;text-align:center;background:#f7fbfa}.upload-zone>.el-icon{color:var(--linsy-immersive);font-size:38px}.upload-zone strong{margin:10px 0 5px}.upload-zone span{color:var(--color-text-secondary);font-size:12px}.upload-zone input{position:absolute;inset:0;opacity:0;cursor:pointer}.upload-zone em{margin-top:10px;color:var(--linsy-immersive);font-size:12px;font-style:normal}.template-button{display:flex;align-items:center;gap:6px;margin-top:12px;border:0;color:var(--linsy-immersive);background:transparent}.toast{position:fixed;z-index:310;right:28px;bottom:28px;display:flex;align-items:center;gap:7px;padding:13px 16px;border-radius:11px;color:white;font-size:13px;background:var(--linsy-immersive-deep);box-shadow:var(--shadow-float)}.toast-enter-active,.toast-leave-active{transition:var(--motion)}.toast-enter-from,.toast-leave-to{opacity:0;transform:translateY(10px)}
@media(max-width:1200px){.library-shell{grid-template-columns:250px minmax(0,1fr)}.risk-card-grid{grid-template-columns:1fr 1fr}.filter-bar{flex-wrap:wrap}.search{width:100%}}
@media(max-width:820px){.risk-library-page{padding:22px 16px 40px}.page-hero{align-items:flex-start;flex-direction:column}.hero-actions{width:100%}.hero-actions button{flex:1}.metric-grid{grid-template-columns:1fr 1fr}.library-shell{grid-template-columns:1fr}.taxonomy-panel{position:static}.risk-card-grid{grid-template-columns:1fr}.risk-form,.compare-grid{grid-template-columns:1fr}.risk-form label.wide{grid-column:auto}.filter-bar label{flex:1}.filter-bar select{width:100%}}
@media(max-width:520px){.metric-grid{grid-template-columns:1fr}.view-switch{display:none}.page-hero h1{font-size:29px}.filter-bar{display:grid}.filter-bar label{width:100%}.hero-actions button:first-child{display:none}}
</style>
