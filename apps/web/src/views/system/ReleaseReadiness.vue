<template>
  <div class="release-page">
    <header class="release-hero">
      <div><span>RELEASE CONTROL CENTER</span><h1>上线准备中心</h1><p>集中管理 UAT、生产参数、初始化预演、灰度切换、旧入口策略、回滚窗口与联合签署。</p></div>
      <aside><em>当前决策</em><strong>{{ cutover?.decision||readiness?.decision||'检查中' }}</strong><small>未满足全部门禁前禁止生产切换</small></aside>
    </header>

    <section class="boundary"><strong>迁移安全边界</strong><span>当前所有操作均为预演，persisted: false；不会建表、写旧数据库或切换真实流量。</span><button @click="evaluate">重新评估门禁</button></section>

    <div v-if="cutover" class="summary-grid">
      <article><span>UAT 通过</span><strong>{{ cutover.uat.passed }}/{{ cutover.uat.total }}</strong><small>需六类角色完整验收</small></article>
      <article><span>阻断 / 高危缺陷</span><strong>{{ cutover.defects.blocker }} / {{ cutover.defects.high }}</strong><small>当前无阻断及高危缺陷</small></article>
      <article><span>生产参数</span><strong>{{ passedProduction }}/{{ cutover.productionChecks.length }}</strong><small>仍有 {{ cutover.productionChecks.length-passedProduction }} 项待确认</small></article>
      <article><span>并行试运行</span><strong>{{ cutover.parallelRun.completedDays }}/{{ cutover.parallelRun.requiredDays }} 天</strong><small>{{ statusLabel(cutover.parallelRun.status) }}</small></article>
      <article class="danger"><span>D4 迁移</span><strong>{{ statusLabel(cutover.migration.baseline) }}</strong><small>{{ cutover.migration.reason }}</small></article>
    </div>

    <section v-if="readiness" class="gate-panel panel">
      <header><div><span>RELEASE GATES</span><h2>上线门禁</h2></div><b>{{ readiness.summary.passed||0 }} 项通过</b></header>
      <div class="gate-grid"><article v-for="gate in readiness.gates" :key="gate.code" :class="gate.status"><i></i><div><strong>{{ gate.name }}</strong><span>{{ gate.evidence }}</span></div><em>{{ statusLabel(gate.status) }}</em></article></div>
    </section>

    <div v-if="cutover" class="workspace-grid">
      <section class="panel uat-panel">
        <header><div><span>BUSINESS ACCEPTANCE</span><h2>UAT 验收进度</h2></div><b>{{ Math.round(cutover.uat.passed/cutover.uat.total*100) }}%</b></header>
        <div class="uat-list"><article v-for="item in cutover.uat.cases" :key="item.code"><div class="uat-code">{{ item.code }}</div><div><strong>{{ item.scenario }}</strong><span>{{ item.role }} · {{ item.owner }}</span></div><em :class="item.status">{{ statusLabel(item.status) }}</em><button v-if="item.status!=='passed'" @click="previewUat(item)">记录预演</button></article></div>
      </section>

      <section class="panel production-panel">
        <header><div><span>PRODUCTION PREFLIGHT</span><h2>生产参数预检</h2></div><button @click="preflight">执行预检</button></header>
        <div class="check-list"><article v-for="item in cutover.productionChecks" :key="item.code"><i :class="item.status"></i><div><strong>{{ item.name }}</strong><span>{{ item.source }}</span></div><em>{{ statusLabel(item.status) }}</em></article></div>
        <div class="init-card"><div><span>初始化预演</span><strong>{{ cutover.initialization.users }} 用户 · {{ cutover.initialization.roles }} 角色 · {{ cutover.initialization.organizations }} 组织</strong><small>{{ cutover.initialization.unmatched }} 项待匹配，不会写入数据库</small></div><button @click="previewInitialization">校验</button></div>
      </section>
    </div>

    <section v-if="cutover" class="panel rollout-panel">
      <header><div><span>GRADUAL ROLLOUT</span><h2>灰度与正式切换路径</h2></div><button @click="previewRollout">校验灰度计划</button></header>
      <div class="rollout-flow"><article v-for="(stage,index) in cutover.rollout" :key="stage.stage" :class="stage.status"><div class="step">{{ index+1 }}</div><span>{{ stage.name }}</span><strong>{{ stage.traffic }}%</strong><small>观察 {{ stage.durationHours }} 小时</small><em>{{ statusLabel(stage.status) }}</em></article></div>
      <div class="legacy-card"><div><span>旧入口策略</span><strong>读写 → 只读 → 跳转</strong><small>保留 {{ cutover.legacyEntries.rollbackWindowHours }} 小时回滚窗口</small></div><button @click="previewLegacy('readonly')">预演只读</button><button @click="previewLegacy('redirect')">预演跳转</button></div>
    </section>

    <section v-if="cutover" class="panel sign-panel">
      <header><div><span>JOINT SIGN-OFF</span><h2>联合上线签署</h2></div><b>{{ approvedSignOffs }}/{{ cutover.signOffs.length }} 已批准</b></header>
      <div class="sign-grid"><article v-for="item in cutover.signOffs" :key="item.role" :class="item.status"><div>{{ item.name.slice(0,1) }}</div><strong>{{ item.name }}</strong><span>{{ statusLabel(item.status) }}</span><button v-if="item.status!=='approved'" @click="previewSign(item.role)">签署预演</button></article></div>
    </section>

    <section v-if="cutover" class="blocker-panel"><header><h2>当前阻断项</h2><strong>{{ cutover.blockers.length }}</strong></header><ol><li v-for="item in cutover.blockers" :key="item">{{ item }}</li></ol></section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { releaseReadinessRepository, type CutoverWorkspace, type ReleaseWorkspace, type UatCase } from '@/api/releaseReadiness'

const readiness=ref<ReleaseWorkspace|null>(null),cutover=ref<CutoverWorkspace|null>(null)
const passedProduction=computed(()=>cutover.value?.productionChecks.filter(item=>item.status==='passed').length||0)
const approvedSignOffs=computed(()=>cutover.value?.signOffs.filter(item=>item.status==='approved').length||0)
function statusLabel(value:string){return({passed:'已通过',approved:'已批准',pending:'待完成',blocked:'阻断',failed:'失败',ready:'就绪',not_started:'未开始',read_write:'读写'} as Record<string,string>)[value]||value}
async function load(){const [gate,workspace]=await Promise.all([releaseReadinessRepository.readiness(),releaseReadinessRepository.cutover()]);readiness.value=gate.data;cutover.value=workspace.data}
async function previewUat(item:UatCase){const response=await releaseReadinessRepository.recordUat(item.code,{status:'passed',evidence:'界面预演证据，正式签署前需上传真实记录'});ElMessage.success(`${response.data.case.code} 预演通过，未持久化`)}
async function preflight(){if(!cutover.value)return;const checks=Object.fromEntries(cutover.value.productionChecks.map(item=>[item.code,item.status]));const response=await releaseReadinessRepository.productionPreflight(checks);ElMessage.info(`预检结果：${statusLabel(response.data.status)}，${response.data.blockers.length} 项待处理`)}
async function previewInitialization(){if(!cutover.value)return;const i=cutover.value.initialization;const response=await releaseReadinessRepository.initializationPreview({users:i.users,roles:i.roles,organizations:i.organizations,dataScopes:i.dataScopes,unmatched:i.unmatched});ElMessage.info(`初始化预演：${String(response.data.status)}，写入 0 条`)}
async function previewRollout(){if(!cutover.value)return;await releaseReadinessRepository.rolloutPreview(cutover.value.rollout.map(item=>({stage:item.stage,traffic:item.traffic})));ElMessage.success('灰度流量递增规则校验通过，未切换真实流量')}
async function previewLegacy(mode:'readonly'|'redirect'){await releaseReadinessRepository.legacyModePreview(mode);ElMessage.success(`旧入口${mode==='readonly'?'只读':'跳转'}策略预演通过，未实际应用`)}
async function previewSign(role:string){await releaseReadinessRepository.signOff(role,'approved','上线准备中心签署预演，正式签署需负责人确认');ElMessage.success('签署格式校验通过，未持久化')}
async function evaluate(){const response=await releaseReadinessRepository.evaluateCutover({zeroBlockers:false,productionReady:false,migrationPassed:false,uatPassed:false,parallelRunPassed:false,allSigned:false});ElMessage.warning(`当前决策：${response.data.decision}，仍有 ${response.data.blockers.length} 项门禁未通过`)}
onMounted(load)
</script>

<style scoped>
.release-page{max-width:1680px;margin:0 auto;padding:28px 30px 60px;color:var(--color-text)}button{font:inherit}.release-hero{display:flex;align-items:stretch;justify-content:space-between;gap:24px;margin-bottom:14px}.release-hero>div{padding:8px 0}.release-hero span,.panel header span{color:var(--linsy-vitality-strong);font-size:11px;font-weight:800;letter-spacing:.15em}.release-hero h1{margin:7px 0 5px;color:var(--linsy-immersive-deep);font-size:34px}.release-hero p{margin:0;color:var(--color-text-secondary);font-size:14px}.release-hero aside{width:260px;padding:18px 22px;border-radius:17px;color:white;background:linear-gradient(135deg,#713f46,#a45555)}.release-hero aside em,.release-hero aside strong,.release-hero aside small{display:block}.release-hero aside em{font-size:11px;font-style:normal;opacity:.7}.release-hero aside strong{margin:7px 0;font-size:30px}.release-hero aside small{opacity:.72}.boundary{display:flex;align-items:center;gap:12px;margin-bottom:14px;padding:12px 15px;border:1px solid #eed6ad;border-radius:12px;color:#72500f;background:#fff9e9}.boundary strong{font-size:12px}.boundary span{flex:1;font-size:11px}.boundary button,.panel header button,.legacy-card button,.init-card button,.uat-list button,.sign-grid button{padding:7px 10px;border:0;border-radius:8px;color:var(--linsy-immersive);font-weight:700;background:var(--linsy-vitality-soft);cursor:pointer}.summary-grid{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin-bottom:14px}.summary-grid article{padding:15px;border:1px solid var(--color-border);border-radius:14px;background:white;box-shadow:var(--shadow-card)}.summary-grid span,.summary-grid strong,.summary-grid small{display:block}.summary-grid span{color:var(--color-text-secondary);font-size:11px}.summary-grid strong{margin:7px 0;color:var(--linsy-immersive);font-size:23px}.summary-grid small{color:var(--color-text-tertiary);font-size:10px}.summary-grid .danger strong{color:#bf5757}.panel{margin-bottom:14px;border:1px solid var(--color-border);border-radius:17px;background:white;box-shadow:var(--shadow-card)}.panel>header{display:flex;align-items:center;justify-content:space-between;padding:16px 18px;border-bottom:1px solid var(--color-border)}.panel h2{margin:4px 0 0;font-size:18px}.panel header b{color:var(--linsy-immersive);font-size:12px}.gate-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:9px;padding:13px}.gate-grid article{display:grid;grid-template-columns:auto 1fr auto;align-items:center;gap:10px;padding:12px;border-radius:11px;background:#f6f9f8}.gate-grid i,.check-list i{width:8px;height:8px;border-radius:50%;background:#d0a744}.gate-grid .passed i,.check-list i.passed{background:#29b59c}.gate-grid .blocked i{background:#da6464}.gate-grid strong,.gate-grid span{display:block}.gate-grid strong{font-size:12px}.gate-grid span{margin-top:3px;color:var(--color-text-tertiary);font-size:10px}.gate-grid em{font-size:10px;font-style:normal}.workspace-grid{display:grid;grid-template-columns:1.25fr 1fr;gap:14px}.uat-list,.check-list{padding:5px 14px 12px}.uat-list article{display:grid;grid-template-columns:58px 1fr 65px 72px;align-items:center;gap:10px;padding:10px 3px;border-bottom:1px solid var(--color-border)}.uat-code{color:var(--linsy-immersive);font-size:10px;font-weight:800}.uat-list strong,.uat-list span{display:block}.uat-list strong{font-size:11px}.uat-list span{margin-top:3px;color:var(--color-text-tertiary);font-size:10px}.uat-list em,.check-list em{font-size:10px;font-style:normal}.uat-list em.passed{color:#16806b}.check-list article{display:grid;grid-template-columns:auto 1fr auto;align-items:center;gap:10px;padding:10px 3px;border-bottom:1px solid var(--color-border)}.check-list strong,.check-list span{display:block}.check-list strong{font-size:11px}.check-list span{color:var(--color-text-tertiary);font-size:10px}.init-card,.legacy-card{display:flex;align-items:center;gap:10px;margin:0 14px 14px;padding:13px;border-radius:11px;background:#f3f8f7}.init-card>div,.legacy-card>div{flex:1}.init-card span,.init-card strong,.init-card small,.legacy-card span,.legacy-card strong,.legacy-card small{display:block}.init-card span,.legacy-card span{color:var(--color-text-secondary);font-size:10px}.init-card strong,.legacy-card strong{margin:4px 0;font-size:11px}.init-card small,.legacy-card small{color:var(--color-text-tertiary);font-size:10px}.rollout-flow{display:grid;grid-template-columns:repeat(4,1fr);gap:0;padding:18px}.rollout-flow article{position:relative;padding:13px 14px 13px 42px;border-top:3px solid #d7e1df;background:#f6f9f8}.rollout-flow article.ready{border-color:var(--linsy-vitality-strong)}.rollout-flow .step{position:absolute;left:10px;top:12px;width:23px;height:23px;display:grid;place-items:center;border-radius:50%;color:white;font-size:10px;background:var(--linsy-immersive)}.rollout-flow span,.rollout-flow strong,.rollout-flow small,.rollout-flow em{display:block}.rollout-flow span{font-size:10px}.rollout-flow strong{margin:4px 0;font-size:22px}.rollout-flow small,.rollout-flow em{color:var(--color-text-tertiary);font-size:9px;font-style:normal}.legacy-card{margin:0 18px 18px}.sign-grid{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;padding:14px}.sign-grid article{display:grid;grid-template-columns:36px 1fr;gap:4px 9px;padding:12px;border:1px solid var(--color-border);border-radius:11px}.sign-grid article>div{grid-row:1/3;width:36px;height:36px;display:grid;place-items:center;border-radius:11px;color:white;background:#8ca09c}.sign-grid article.approved>div{background:var(--linsy-immersive)}.sign-grid strong{font-size:11px}.sign-grid span{color:var(--color-text-tertiary);font-size:10px}.sign-grid button{grid-column:1/3;margin-top:5px}.blocker-panel{padding:16px 18px;border:1px solid #efd8d8;border-radius:16px;background:#fff8f8}.blocker-panel header{display:flex;align-items:center;justify-content:space-between}.blocker-panel h2{margin:0;font-size:17px}.blocker-panel header strong{color:#c95858;font-size:22px}.blocker-panel ol{display:grid;grid-template-columns:repeat(2,1fr);gap:8px;margin:12px 0 0;padding-left:21px}.blocker-panel li{color:#704d4d;font-size:11px}@media(max-width:1100px){.summary-grid{grid-template-columns:repeat(3,1fr)}.workspace-grid{grid-template-columns:1fr}.gate-grid{grid-template-columns:repeat(2,1fr)}}@media(max-width:720px){.release-page{padding:20px 14px 40px}.release-hero{flex-direction:column}.release-hero aside{width:auto}.summary-grid,.gate-grid,.rollout-flow,.sign-grid,.blocker-panel ol{grid-template-columns:1fr}.boundary{align-items:flex-start;flex-direction:column}.uat-list article{grid-template-columns:50px 1fr 58px}.uat-list button{grid-column:2/4}}
</style>
