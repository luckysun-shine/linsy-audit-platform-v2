<template>
  <section class="risk-workbench">
    <header>
      <div><p>RISK CONFIGURATION CONTRACT</p><h3>{{ title }}配置工作台</h3><span>统一维护指标权重、分级阈值、版本发布与试算。当前操作仅生成迁移预览，不写入数据库。</span></div>
      <em>{{ config?.versionCode || '加载中' }} · {{ config?.status || '—' }}</em>
    </header>
    <div v-if="config" class="workbench-grid">
      <article class="weights">
        <div class="section-title"><strong>指标权重</strong><span>合计 {{ weightTotal }}%</span></div>
        <label v-for="(_,name) in config.weights" :key="name"><span>{{ name }}</span><input v-model.number="config.weights[name]" type="number" min="0" max="100" /><i :style="{width:`${config.weights[name]}%`}"></i></label>
      </article>
      <article>
        <div class="section-title"><strong>风险分级阈值</strong><span>0—100 分</span></div>
        <div class="threshold"><label>中风险起点<input v-model.number="config.thresholds.medium" type="number" min="1" max="99" /></label><label>高风险起点<input v-model.number="config.thresholds.high" type="number" min="2" max="100" /></label></div>
        <div class="levels"><span>低风险 &lt; {{ config.thresholds.medium }}</span><span>中风险 {{ config.thresholds.medium }}—{{ config.thresholds.high-1 }}</span><span>高风险 ≥ {{ config.thresholds.high }}</span></div>
      </article>
      <article class="indicators">
        <div class="section-title"><strong>启用指标</strong><span>{{ config.indicators.filter(i=>i.enabled).length }} / {{ config.indicators.length }}</span></div>
        <div v-for="item in config.indicators" :key="item.code"><code>{{ item.code }}</code><span><strong>{{ item.name }}</strong><small>{{ item.dimension }} · 权重 {{ item.weight }} · 阈值 {{ item.threshold }}</small></span><input v-model="item.enabled" type="checkbox" /></div>
      </article>
      <article class="simulation">
        <div class="section-title"><strong>配置试算</strong><span>{{ simulation ? `${simulation.sampleCount} 个样本` : '尚未试算' }}</span></div>
        <div v-if="simulation" class="distribution"><span><b>{{ simulation.distribution.high }}</b>高风险</span><span><b>{{ simulation.distribution.medium }}</b>中风险</span><span><b>{{ simulation.distribution.low }}</b>低风险</span></div>
        <p v-else>发布前使用校准样本验证分级分布，避免阈值或权重变更造成风险等级异常跃迁。</p>
        <div class="actions"><button @click="validate">校验草稿</button><button @click="simulate">运行试算</button><button class="primary" @click="publish">发布预演</button></div>
      </article>
    </div>
    <article v-if="subject==='partner'" class="scheduler">
      <div><p>ASSESSMENT SCHEDULER</p><h3>合作商风险评估任务</h3><span>支持全量、增量和失败记录重跑；执行记录保留任务口径与操作者。</span></div>
      <div class="schedule-actions"><button @click="schedule('incremental')">安排增量评估</button><button class="primary" @click="schedule('full')">安排全量评估</button></div>
      <div class="task-table"><div class="task head"><span>任务编号</span><span>模式</span><span>计划时间</span><span>处理结果</span><span>状态</span><span>操作</span></div><div v-for="task in tasks" :key="task.code" class="task"><strong>{{ task.code }}</strong><span>{{ task.modeLabel }}</span><span>{{ task.scheduledAt }}</span><span>{{ task.success }} 成功 / {{ task.failed }} 失败</span><em :class="task.statusCode">{{ task.status }}</em><button :disabled="!task.failed" @click="retry(task)">失败重跑</button></div></div>
    </article>
    <Transition name="toast"><div v-if="toast" class="workbench-toast">{{ toast }}</div></Transition>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { riskGovernanceRepository, type AssessmentTask, type RiskConfig } from '@/api/riskGovernance'

const props=defineProps<{subject:'partner'|'employee'}>()
const config=ref<RiskConfig|null>(null);const tasks=ref<AssessmentTask[]>([]);const simulation=ref<{sampleCount:number;distribution:Record<'high'|'medium'|'low',number>}|null>(null);const toast=ref('');let timer:number|undefined
const title=computed(()=>props.subject==='partner'?'合作商风险评估':'员工风险评估')
const weightTotal=computed(()=>Object.values(config.value?.weights||{}).reduce((sum,value)=>sum+Number(value),0))
function notify(message:string){toast.value=message;window.clearTimeout(timer);timer=window.setTimeout(()=>toast.value='',2600)}
async function validate(){if(!config.value)return;try{await riskGovernanceRepository.validateConfig(props.subject,config.value);notify('配置校验通过，权重与阈值口径有效')}catch(e:any){notify(e?.response?.data?.message||'配置校验未通过')}}
async function simulate(){if(!config.value)return;try{const result=await riskGovernanceRepository.simulateConfig(props.subject,{...config.value,samples:[{code:'样本-A',score:82},{code:'样本-B',score:58},{code:'样本-C',score:31},{code:'样本-D',signals:2},{code:'样本-E',signals:0}]});simulation.value=result.data;notify('试算完成，结果仅用于配置校准')}catch(e:any){notify(e?.response?.data?.message||'试算失败')}}
async function publish(){if(!config.value)return;try{const result=await riskGovernanceRepository.publishConfig(props.subject,{...config.value,versionCode:`${config.value.versionCode}-PREVIEW`,publishNote:'Sprint 8 页面发布预演'});config.value=result.data.record;notify('发布校验通过；正式迁移前未写入数据库')}catch(e:any){notify(e?.response?.data?.message||'发布校验失败')}}
async function schedule(mode:'full'|'incremental'){try{const scheduledAt=new Date(Date.now()+3600000).toISOString();const result=await riskGovernanceRepository.scheduleAssessment({mode,scheduledAt});tasks.value.unshift(result.data.record);notify(`${result.data.record.modeLabel}任务预览已生成`)}catch(e:any){notify(e?.response?.data?.message||'任务安排失败')}}
async function retry(task:AssessmentTask){try{const result=await riskGovernanceRepository.retryAssessment(task.code);tasks.value.unshift(result.data.record);notify(`已生成 ${result.data.record.total} 条失败记录重跑任务`)}catch(e:any){notify(e?.response?.data?.message||'当前任务不可重跑')}}
onMounted(async()=>{try{const result=await riskGovernanceRepository.workspace();config.value=structuredClone(result.data.configs[props.subject]);tasks.value=result.data.assessmentTasks.filter(item=>item.subject===props.subject)}catch{notify('风险配置接口暂不可用')}})
</script>

<style scoped>
.risk-workbench{position:relative;margin-top:18px;padding:18px;border:1px solid rgba(0,88,109,.1);border-radius:18px;background:linear-gradient(145deg,#fff 0%,#f4fbf9 100%);box-shadow:var(--shadow-card)}.risk-workbench>header,.scheduler{display:flex;align-items:flex-start;justify-content:space-between;gap:20px}.risk-workbench p{margin:0 0 5px;color:var(--linsy-vitality-strong);font-size:11px;font-weight:800;letter-spacing:.12em}.risk-workbench h3{margin:0 0 5px;font-size:19px}.risk-workbench header span,.scheduler>div>span{color:var(--color-text-secondary);font-size:12px}.risk-workbench header em{padding:6px 9px;border-radius:8px;color:var(--linsy-immersive);font-size:11px;font-style:normal;background:var(--linsy-vitality-soft)}.workbench-grid{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:16px}.workbench-grid>article{padding:15px;border:1px solid var(--color-border);border-radius:13px;background:#fff}.section-title{display:flex;justify-content:space-between;margin-bottom:12px}.section-title span{color:var(--color-text-tertiary);font-size:11px}.weights label{position:relative;display:grid;grid-template-columns:1fr 58px;gap:10px;margin:8px 0;padding-bottom:6px;font-size:12px}.weights input,.threshold input{width:100%;padding:6px;border:1px solid var(--color-border);border-radius:7px}.weights i{position:absolute;bottom:0;left:0;height:3px;max-width:100%;border-radius:3px;background:var(--linsy-vitality-strong)}.threshold{display:grid;grid-template-columns:1fr 1fr;gap:12px}.threshold label{color:var(--color-text-secondary);font-size:11px}.threshold input{display:block;margin-top:6px}.levels{display:flex;gap:6px;margin-top:12px}.levels span{flex:1;padding:7px;border-radius:7px;color:var(--color-text-secondary);font-size:10px;text-align:center;background:#f3f7f6}.indicators>div:not(.section-title){display:flex;align-items:center;gap:9px;padding:8px 0;border-top:1px solid #edf2f1}.indicators code{color:var(--linsy-immersive);font-size:10px}.indicators div>span{flex:1}.indicators strong,.indicators small{display:block;font-size:11px}.indicators small{margin-top:3px;color:var(--color-text-tertiary)}.simulation p{min-height:42px;color:var(--color-text-secondary);font-size:12px;line-height:1.7}.distribution{display:grid;grid-template-columns:repeat(3,1fr);gap:7px}.distribution span{padding:9px;border-radius:9px;text-align:center;background:#f4f8f7}.distribution b{display:block;font-size:20px}.actions,.schedule-actions{display:flex;gap:7px;margin-top:12px}.actions button,.schedule-actions button,.task button{padding:7px 10px;border:1px solid var(--color-border);border-radius:8px;color:var(--linsy-immersive);background:white}.actions .primary,.schedule-actions .primary{border-color:var(--linsy-immersive);color:white;background:var(--linsy-immersive)}.scheduler{flex-wrap:wrap;margin-top:13px;padding:15px;border:1px solid var(--color-border);border-radius:13px;background:#fff}.task-table{width:100%;overflow-x:auto}.task{min-width:940px;display:grid;grid-template-columns:1.5fr .7fr 1.2fr 1fr .6fr .6fr;align-items:center;gap:8px;padding:9px;border-top:1px solid #edf2f1;font-size:11px}.task.head{color:var(--color-text-tertiary);background:#f7faf9}.task em{font-style:normal}.task em.failed{color:var(--color-danger)}.task em.completed{color:#088876}.task button:disabled{cursor:not-allowed;opacity:.45}.workbench-toast{position:fixed;z-index:400;right:28px;bottom:28px;padding:12px 15px;border-radius:10px;color:#fff;background:var(--linsy-immersive-deep);box-shadow:var(--shadow-float)}@media(max-width:900px){.workbench-grid{grid-template-columns:1fr}.risk-workbench>header,.scheduler{flex-direction:column}.task{min-width:760px}}
</style>
