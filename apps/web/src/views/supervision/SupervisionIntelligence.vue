<template>
  <div :class="['supervision-page',`mode-${mode}`]">
    <template v-if="workspace">
      <header class="special-head"><button @click="router.push(basePath())">← 返回{{ config.title }}</button><div><p>{{ special.eyebrow }}</p><h1>{{ special.title }}</h1><span>{{ special.description }}</span></div><button class="primary" @click="notify(special.action+'功能已打开')">{{ special.action }}</button></header>
      <section class="special-metrics"><article v-for="metric in special.metrics" :key="metric.label"><small>{{ metric.label }}</small><strong>{{ metric.value }}</strong><em>{{ metric.note }}</em></article></section>
      <section v-if="workspace==='relation-graph'" class="graph-workspace panel">
        <PanelHead eyebrow="RELATION GRAPH" title="合作商穿透关系图谱" note="对接 Neo4j 图库；连接失败时展示空态，不使用假数据冒充线上结果"/>
        <div class="graph-toolbar">
          <input v-model="graphCompanyId" placeholder="公司 ID / company_id" />
          <button type="button" class="primary" :disabled="graphLoading" @click="loadCompanyGraph">查询关系网</button>
          <em :class="graphHealthStatus">{{ graphHealthText }}</em>
        </div>
        <div v-if="graphError" class="graph-empty"><strong>图谱不可用</strong><span>{{ graphError }}</span></div>
        <div v-else-if="!graphOption" class="graph-empty"><strong>等待查询</strong><span>输入公司 ID 后加载深度≤2 的关系网络</span></div>
        <AppEChart v-else class="graph-chart" :option="graphOption" />
      </section>
      <section v-else-if="workspace==='person-search'" class="person-search panel"><PanelHead eyebrow="PERSON REVERSE SEARCH" title="自然人关联合作商反查" note="输入姓名、手机号或证件信息，反查任职、持股、受益和内部关联"/><label><el-icon><Search /></el-icon><input v-model="keyword" placeholder="输入自然人姓名或手机号"/><button @click="runReversePerson">开始反查</button></label><div class="person-result"><div class="avatar">周</div><span><strong>周某</strong><small>{{ reverseCount ? `契约命中 ${reverseCount} 个关系节点` : '等待输入条件进行反查' }}</small></span><button @click="router.push('/supervision/partners/BP-001')">查看关联图谱 →</button></div></section>
      <section v-else class="special-list panel"><header><label><el-icon><Search /></el-icon><input v-model="keyword" :placeholder="special.search"/></label><button @click="notify('当前结果已导出')">导出</button></header><div><button v-for="item in specialItems" :key="item.id" @click="openDetail(item.id)"><b :class="item.tone">{{ item.score }}</b><span><small>{{ item.code }} · {{ item.category }}</small><strong>{{ item.name }}</strong><em>{{ item.meta }}</em></span><i :class="item.tone">{{ item.status }}</i><el-icon><ArrowRight /></el-icon></button></div></section>
    </template>
    <template v-else-if="!selectedId">
      <header class="page-hero"><div><p>{{ config.eyebrow }}</p><h1>{{ config.title }}</h1><span>{{ config.description }}</span></div><div><button @click="notify('分析数据已刷新')"><el-icon><Refresh /></el-icon>刷新分析</button><button class="primary" @click="notify(config.action+'功能已打开')"><el-icon><Plus /></el-icon>{{ config.action }}</button></div></header>
      <nav class="view-tabs"><button v-for="tab in config.tabs" :key="tab" :class="{active:view===tab}" @click="view=tab">{{ tab }}</button><span>数据更新于 今天 10:30</span></nav>

      <section class="filter-strip">
        <el-input v-model="keyword" clearable :prefix-icon="Search" :placeholder="config.search" style="flex: 1; min-width: 220px" />
        <el-select v-model="period" filterable placeholder="时间周期" style="width: 120px">
          <el-option value="近30天" label="近30天" />
          <el-option value="本季度" label="本季度" />
          <el-option value="本年度" label="本年度" />
        </el-select>
        <el-select v-model="risk" filterable placeholder="风险等级" style="width: 140px">
          <el-option value="全部风险等级" label="全部风险等级" />
          <el-option value="高风险" label="高风险" />
          <el-option value="中风险" label="中风险" />
          <el-option value="低风险" label="低风险" />
        </el-select>
        <el-select v-model="department" filterable placeholder="所属部门" style="width: 150px">
          <el-option value="全部部门" label="全部部门" />
          <el-option value="产品中心" label="产品中心" />
          <el-option value="财经中心" label="财经中心" />
          <el-option value="渠道运营中心" label="渠道运营中心" />
        </el-select>
        <button @click="reset">重置</button>
      </section>

      <section v-if="mode!=='clues'" class="legacy-shortcuts">
        <button v-for="item in legacyShortcuts" :key="item.workspace" @click="goWorkspace(item.workspace)"><span><el-icon><component :is="item.icon" /></el-icon></span><div><strong>{{ item.label }}</strong><small>{{ item.note }}</small></div><el-icon><ArrowRight /></el-icon></button>
      </section>

      <section class="metric-grid"><button v-for="metric in config.metrics" :key="metric.label" :class="metric.tone" @click="applyMetric(metric.filter)"><span><small>{{ metric.label }}</small><strong>{{ metric.value }}</strong><em>{{ metric.note }}</em></span><i><el-icon><component :is="metric.icon" /></el-icon></i><b>{{ metric.delta }}</b></button></section>

      <section v-if="view==='分析总览'" class="analysis-layout">
        <article class="panel trend-panel">
          <PanelHead eyebrow="RISK TREND" :title="config.trendTitle" :note="config.trendNote"/>
          <AppEChart :option="trendChartOption" height="236px" />
        </article>
        <article class="panel structure-panel">
          <PanelHead eyebrow="STRUCTURE" :title="config.structureTitle" :note="config.structureNote"/>
          <div class="structure-content">
            <div class="structure-chart-box">
              <AppEChart :option="structureChartOption" height="196px" @chart-click="onStructureChartClick" />
            </div>
            <div class="structure-legend-list">
              <button v-for="item in config.structure" :key="item.label" @click="applyMetric(item.label)">
                <i :style="{background:item.color}"></i>
                <span>{{ item.label }}</span>
                <strong>{{ item.value }}</strong>
                <em>{{ item.ratio }}</em>
              </button>
            </div>
          </div>
        </article>
        <article class="panel focus-panel"><PanelHead eyebrow="PRIORITY QUEUE" :title="config.focusTitle" note="综合敏感程度、风险分值和办理时限排序"/><div class="focus-list"><button v-for="item in filteredItems.slice(0,4)" :key="item.id" @click="openDetail(item.id)"><b :class="item.tone">{{ item.score }}</b><span><strong>{{ item.name }}</strong><small>{{ item.meta }}</small></span><em :class="item.tone">{{ item.status }}</em><el-icon><ArrowRight /></el-icon></button></div><button class="panel-link" @click="view='全部明细'">查看全部明细 <el-icon><ArrowRight /></el-icon></button></article>
        <article class="panel ranking-panel"><PanelHead eyebrow="MANAGEMENT VIEW" :title="config.rankingTitle" :note="config.rankingNote"/><div class="ranking-list"><button v-for="item in config.ranking" :key="item.label" @click="department=item.label"><span><strong>{{ item.label }}</strong><small>{{ item.note }}</small></span><i><em :style="{width:`${item.value}%`}"></em></i><b>{{ item.result }}</b></button></div></article>
      </section>

      <section v-if="view==='分析总览'&&mode==='employees'" class="domain-analysis-grid">
        <article class="panel dimension-panel radar-panel"><PanelHead eyebrow="SIX RISK DIMENSIONS" title="员工六大风险维度雷达" note="当前风险与上期基线对比；点击维度查看指标解读"/><RiskRadarChart :indicators="employeeRadar" :comparison="[72,66,74,69,79,60]" series-name="本期风险" comparison-name="上期基线" @drilldown="openRadarDimension"/></article>
        <article class="panel behavior-panel"><PanelHead eyebrow="BEHAVIOR MONITOR" title="行为风险监测专题" note="差旅、财务和系统操作异常联动"/><div><button v-for="item in behaviorTopics" :key="item.label"><span :class="item.tone"><el-icon><component :is="item.icon" /></el-icon></span><div><strong>{{ item.label }}</strong><small>{{ item.note }}</small></div><b>{{ item.value }}</b></button></div><button class="panel-link" @click="goWorkspace('monitor-list')">进入员工监控列表 →</button></article>
      </section>

      <section v-if="view==='分析总览'&&mode==='partners'" class="domain-analysis-grid">
        <article class="panel assessment-panel radar-panel"><PanelHead eyebrow="FIVE-DIMENSION ASSESSMENT" title="合作商五维风险雷达" note="与同类合作商基线对比；突出交易、人员关系和供应链暴露"/><RiskRadarChart :indicators="partnerRadar" :comparison="[32,41,48,39,45]" series-name="当前合作商群体" comparison-name="同类基线" @drilldown="openRadarDimension"/></article>
        <article class="panel industry-panel"><PanelHead eyebrow="BUSINESS STATUS" title="经营状态与行业分布" note="工商在业状态和合作商行业领域分析"/><div class="status-summary"><span><strong>3,012</strong><small>在业</small></span><span><strong>186</strong><small>存续</small></span><span><strong>42</strong><small>注销/吊销</small></span></div><div class="industry-list"><button v-for="item in industries" :key="item.label"><span>{{ item.label }}</span><i><em :style="{width:`${item.value}%`}"></em></i><b>{{ item.count }}</b></button></div></article>
      </section>

      <section v-if="view!=='分析总览'" class="records-panel"><header><div><h2>{{ view }}</h2><p>共 {{ filteredItems.length }} 条，点击记录进入独立分析详情页。</p></div><button @click="notify('已导出当前筛选结果')">导出结果</button></header><div class="record-grid"><button v-for="item in filteredItems" :key="item.id" @click="openDetail(item.id)"><span class="score" :class="item.tone">{{ item.score }}</span><div><small>{{ item.code }} · {{ item.category }}</small><strong>{{ item.name }}</strong><p>{{ item.description }}</p><footer><span>{{ item.meta }}</span><em :class="item.tone">{{ item.status }}</em></footer></div><el-icon><ArrowRight /></el-icon></button></div></section>
    </template>

    <template v-else-if="selected">
      <header class="detail-head"><button @click="back">← 返回{{ config.title }}</button><div><span>{{ selected.code }} · {{ selected.category }}</span><h1>{{ selected.name }}</h1><p>{{ selected.description }}</p></div><div><button @click="toggleWatch"><el-icon><Star /></el-icon>重点关注</button><button class="primary" @click="executeProfileAction">{{ config.detailAction }}</button></div></header>
      <section class="identity-strip"><div class="risk-score" :class="selected.tone"><strong>{{ selected.score }}</strong><span>风险评分</span></div><div v-for="fact in selected.facts" :key="fact.label"><small>{{ fact.label }}</small><strong>{{ fact.value }}</strong></div><em :class="selected.tone">{{ selected.status }}</em></section>
      <nav class="detail-tabs"><button v-for="tab in config.detailTabs" :key="tab" :class="{active:detailTab===tab}" @click="detailTab=tab">{{ tab }}</button></nav>
      <section v-if="detailTab===config.detailTabs[0]" class="detail-grid">
        <article class="panel detail-main"><PanelHead eyebrow="RISK ASSESSMENT" :title="config.assessmentTitle" :note="config.assessmentNote"/><div class="signal-list"><button v-for="signal in selected.signals" :key="signal.title"><i :class="signal.tone"></i><span><strong>{{ signal.title }}</strong><small>{{ signal.detail }}</small></span><em :class="signal.tone">{{ signal.level }}</em></button></div></article>
        <article class="panel action-card"><PanelHead eyebrow="NEXT ACTION" title="建议处置动作" note="根据当前规则和关联信息生成"/><div><button v-for="action in selected.actions" :key="action"><el-icon><CircleCheck /></el-icon>{{ action }}</button></div><footer><button class="primary" @click="notify('处置任务已创建并记录操作日志')">创建处置任务</button></footer></article>
        <article class="panel relation-card"><PanelHead eyebrow="RELATION GRAPH" :title="config.relationTitle" note="关联人员、合作商、案件和风险事件"/><div class="relation-map"><span class="center">{{ selected.short }}</span><span v-for="(node,index) in selected.relations" :key="node" :class="`node n${index+1}`">{{ node }}</span></div></article>
        <article class="panel timeline-card"><PanelHead eyebrow="ACTIVITY" title="近期动态与处置记录" note="所有操作保留人员和时间"/><div class="timeline"><article v-for="event in selected.timeline" :key="event.title"><i></i><span><strong>{{ event.title }}</strong><p>{{ event.detail }}</p><small>{{ event.time }} · {{ event.user }}</small></span></article></div></article>
        <article v-if="mode==='employees'" class="panel legacy-detail-wide"><PanelHead eyebrow="POSITION & BEHAVIOR RISK" title="岗位风险与行为风险" note="岗位敏感度、关键系统权限以及差旅、财务、操作风险"/><div class="employee-risk-sections"><section><span>岗位敏感度</span><strong>高敏感岗位 · 4.5 / 5</strong><small>参与价格商定、合作商引入与采购决策</small></section><section><span>系统权限风险</span><strong>78 分 · 3 项关键权限</strong><small>供应商主数据修改、采购价格审批、合同查阅</small></section><section><span>差旅风险</span><strong>12 次出差 · 3 次异常</strong><small>费用超标、酒店选择异常</small></section><section><span>财务/操作风险</span><strong>2 条异常交易 · 4 次异常登录</strong><small>非工作时间访问与权限使用异常</small></section></div></article>
        <article v-if="mode==='partners'" class="panel legacy-detail-wide"><PanelHead eyebrow="RISK ASSESSMENT DETAIL" title="风险评估明细与判断证据" note="支持重新评估、查看评估历史并穿透风险因子"/><div class="partner-score-detail"><button v-for="item in partnerAssessments" :key="item.label"><span><strong>{{ item.label }}</strong><small>{{ item.factors }} 个风险因子</small></span><i><em :style="{width:`${item.score}%`}" :class="item.tone"></em></i><b>{{ item.score }}分</b></button></div><div class="risk-factor-box"><span><b>法人多企业任职</b><small>证据：法定代表人同时在 4 家企业担任主要人员</small></span><span><b>引入后短期大额下单</b><small>证据：准入后 30 天内订单金额达到 386 万元</small></span><span><b>工商主要人员频繁变更</b><small>证据：近 6 个月发生 2 次主要人员变更</small></span></div></article>
      </section>
      <section v-else class="subpage panel"><PanelHead :eyebrow="detailTab.toUpperCase()" :title="detailTab" note="独立详情工作区，支持继续下钻和办理"/><div class="subpage-grid"><article v-for="(signal,index) in selected.signals" :key="signal.title"><span>{{ String(index+1).padStart(2,'0') }}</span><div><strong>{{ signal.title }}</strong><p>{{ signal.detail }}</p><small>最近更新：今天 {{ 9+index }}:20</small></div><em :class="signal.tone">{{ signal.level }}</em><button @click="notify(`已打开${signal.title}详情`)">查看详情</button></article></div></section>
    </template>
    <Transition name="toast"><div v-if="toast" class="toast"><el-icon><CircleCheck /></el-icon>{{ toast }}</div></Transition>
  </div>
</template>

<script setup lang="ts">
import { computed, defineComponent, h, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowRight, Bell, CircleCheck, Connection, DataAnalysis, Document, Lock, Money, Plus, Refresh, Search, Share, Star, Suitcase, TrendCharts, User, Warning } from '@element-plus/icons-vue'
import AppEChart from '@/components/charts/AppEChart.vue'
import RiskRadarChart from '@/components/charts/RiskRadarChart.vue'
import { intelligenceKnowledgeRepository, type ProfileItem } from '@/api/intelligenceKnowledge'
import { graphRepository } from '@/api/graph'
import type { EChartsCoreOption } from 'echarts/core'
type Mode='clues'|'employees'|'partners'
interface Item{ id:string;code:string;name:string;short:string;category:string;description:string;meta:string;status:string;score:number;tone:string;facts:{label:string;value:string}[];signals:{title:string;detail:string;level:string;tone:string}[];actions:string[];relations:string[];timeline:{title:string;detail:string;time:string;user:string}[] }
const props=defineProps<{mode:Mode;workspace?:string}>();const route=useRoute();const router=useRouter();const view=ref('分析总览');const detailTab=ref('风险概览');const keyword=ref('');const period=ref('近30天');const risk=ref('全部风险等级');const department=ref('全部部门');const toast=ref('');const reverseCount=ref(0);let timer:number|undefined;const months=['6月','7月','8月','9月','10月','11月']
const workspace=computed(()=>props.workspace||'')
const PanelHead=defineComponent({props:{eyebrow:String,title:String,note:String},setup:p=>()=>h('header',{class:'panel-head'},[h('div',[h('small',p.eyebrow),h('h2',p.title),h('p',p.note)])])})
const graphCompanyId=ref('贝卡特纺织品（无锡）有限公司')
const graphLoading=ref(false)
const graphError=ref('')
const graphHealthText=ref('检测中…')
const graphHealthStatus=ref('pending')
const graphOption=ref<EChartsCoreOption|null>(null)
async function refreshGraphHealth(){
  try{
    const response=await graphRepository.health()
    const status=response.data.status
    graphHealthStatus.value=status==='UP'?'up':'down'
    graphHealthText.value=status==='UP'?'Neo4j 已连接':(response.data.message||'Neo4j 未连接')
  }catch{
    graphHealthStatus.value='down'
    graphHealthText.value='Neo4j 健康检查失败'
  }
}
async function loadCompanyGraph(){
  graphLoading.value=true
  graphError.value=''
  graphOption.value=null
  try{
    const response=await graphRepository.companyNetwork(graphCompanyId.value.trim()||'demo',2)
    if(response.data.available===false){
      graphError.value=response.data.message||'Neo4j 未连接'
      return
    }
    const nodes=response.data.graph?.nodes||[]
    const edges=response.data.graph?.edges||[]
    if(!nodes.length){
      graphError.value=response.data.message||'未查到关系网络节点'
      return
    }
    graphOption.value={
      tooltip:{},
      series:[{
        type:'graph',
        layout:'force',
        roam:true,
        data:nodes.map(node=>({id:node.id,name:node.name,symbolSize:node.focus?56:34,category:0})),
        links:edges.map(edge=>({source:edge.source,target:edge.target,label:{show:true,formatter:edge.type,fontSize:10}})),
        label:{show:true,fontSize:11},
        force:{repulsion:180,edgeLength:90},
        lineStyle:{color:'#7a9398',curveness:0.12},
      }],
    }
  }catch(error:any){
    graphError.value=error?.response?.data?.message||error?.message||'图谱查询失败'
  }finally{
    graphLoading.value=false
  }
}
watch(workspace,(value)=>{if(value==='relation-graph'){void refreshGraphHealth()}},{immediate:true})
const common=(id:string,code:string,name:string,short:string,category:string,description:string,meta:string,status:string,score:number,tone:string,facts:Item['facts'],signals:Item['signals'],actions:string[],relations:string[]):Item=>({id,code,name,short,category,description,meta,status,score,tone,facts,signals,actions,relations,timeline:[{title:'风险信息完成复核',detail:'核对关联数据、历史记录及业务反馈。',time:'今天 10:18',user:'何静'},{title:'新增一条关联信息',detail:'系统自动匹配相关案件和业务对象。',time:'昨天 16:42',user:'系统'},{title:'创建风险档案',detail:'由监察人员建立并纳入持续关注。',time:'10月28日',user:'陈立'}]})
const clueItems:Item[]=[common('CL-001','XL2026-041','匿名举报合作商利益输送','利益输送','实名/匿名举报','举报采购人员与材料供应商存在非正常利益往来，已完成工商及联系方式初步关联。','来源：线上举报 · 承办：何静','待研判',92,'danger',[{label:'接收日期',value:'2026-11-03'},{label:'敏感程度',value:'重大敏感'},{label:'办理时限',value:'剩余 1 天'},{label:'关联对象',value:'2人 / 1家'}],[{title:'联系方式存在交叉关联',detail:'员工紧急联系人与合作商历史联系人一致。',level:'高风险',tone:'danger'},{title:'近半年异常订单集中',detail:'相关供应商订单金额增长 186%。',level:'需核实',tone:'warning'},{title:'举报材料完整度',detail:'包含聊天截图、转账线索及合同编号。',level:'较完整',tone:'success'}],['24小时内完成有效性研判','调取员工利益冲突申报记录','转入案件前完成证据保全'],['采购员工张某','广州某材料商','关联订单 18笔','历史线索 1条']),common('CL-002','XL2026-039','客户投诉门店虚假承诺','虚假承诺','客户投诉','客户反映门店销售承诺赠品及售后服务未兑现，涉及多笔同类投诉。','来源：投诉热线 · 承办：生豪','调查中',78,'warning',[{label:'接收日期',value:'2026-11-01'},{label:'敏感程度',value:'较高'},{label:'办理时限',value:'剩余 3 天'},{label:'关联对象',value:'1店 / 3人'}],[{title:'同门店重复投诉',detail:'近90天出现6次相似投诉。',level:'中风险',tone:'warning'},{title:'销售话术不一致',detail:'录音内容与公司政策存在差异。',level:'待核实',tone:'info'}],['访谈门店负责人','核查活动政策和订单记录','反馈客户处理结果'],['佛山禅城门店','销售顾问李某','投诉订单 6笔']),common('CL-003','XL2026-035','员工反映费用报销违规','费用违规','内部反映','反映部门存在拆分报销、附件复用及审批流规避情况。','来源：内部转办 · 承办：嫣嫣','待分派',86,'danger',[{label:'接收日期',value:'2026-10-30'},{label:'敏感程度',value:'高'},{label:'办理时限',value:'已超 1 天'},{label:'关联对象',value:'4人'}],[{title:'附件疑似重复使用',detail:'3笔报销单据影像特征一致。',level:'高风险',tone:'danger'},{title:'拆分审批特征',detail:'同日同商户连续提交5笔费用。',level:'高风险',tone:'danger'}],['立即分派承办人员','冻结相关电子凭证','联动审计调取费用底表'],['财经中心','报销员工4人','费用单据12笔'])]
const employeeItems:Item[]=[common('EP-001','RY2026-018','张某｜采购中心','张某','关键采购岗位','负责原材料采购及供应商准入，近期出现合作商关联和异常业务集中信号。','采购中心 · 采购经理','高风险',88,'danger',[{label:'所属部门',value:'采购中心'},{label:'岗位',value:'采购经理'},{label:'入职年限',value:'6.4年'},{label:'关注状态',value:'重点关注'}],[{title:'合作商关系信号',detail:'紧急联系人与供应商历史联系人重合。',level:'高风险',tone:'danger'},{title:'业务集中度异常',detail:'经办供应商订单金额半年增长186%。',level:'高风险',tone:'danger'},{title:'利益冲突申报',detail:'年度申报未披露相关关联关系。',level:'待复核',tone:'warning'}],['发起利益冲突专项复核','核验关联合作商工商档案','持续监测订单和价格变化'],['广州某材料商','利益输送线索','采购订单18笔','部门同事李某']),common('EP-002','RY2026-026','李某｜渠道运营中心','李某','门店运营岗位','多次涉及门店费用真实性核查，存在异常审批和集中报销信号。','渠道运营中心 · 区域经理','中风险',72,'warning',[{label:'所属部门',value:'渠道运营中心'},{label:'岗位',value:'区域经理'},{label:'入职年限',value:'4.1年'},{label:'关注状态',value:'持续监测'}],[{title:'费用审批异常',detail:'审批门店费用异常率高于部门均值。',level:'中风险',tone:'warning'},{title:'关联案件记录',detail:'作为证人参与1起门店费用案件。',level:'关注',tone:'info'}],['持续监测费用审批','开展岗位廉洁提醒'],['门店费用案件','华南区域门店','费用单据32笔']),common('EP-003','RY2026-031','王某｜财经中心','王某','资金审核岗位','近期补卡、非工作时间登录和大额付款复核行为需要关注。','财经中心 · 资金专员','中风险',66,'warning',[{label:'所属部门',value:'财经中心'},{label:'岗位',value:'资金专员'},{label:'入职年限',value:'2.8年'},{label:'关注状态',value:'一般关注'}],[{title:'非工作时间系统登录',detail:'近30天出现4次深夜登录。',level:'关注',tone:'info'},{title:'异常考勤',detail:'本月补卡次数达到5次。',level:'中风险',tone:'warning'}],['向部门负责人核实异常登录','纳入下月持续监测'],['资金系统','异常登录4次','付款记录8笔'])]
const partnerItems:Item[]=[common('BP-001','HZ2026-012','贝卡特纺织品（无锡）有限公司','贝卡特','原材料供应商','床垫布来料克重偏离合同及质量标准，已关联监察案件和违约处罚。','合作 4.6年 · 年交易 2,860万','高风险',91,'danger',[{label:'合作类型',value:'原材料供应商'},{label:'合作年限',value:'4.6年'},{label:'年度交易',value:'2,860万'},{label:'当前状态',value:'限制合作'}],[{title:'质量违约风险',detail:'多个批次来料克重低于合同标准。',level:'高风险',tone:'danger'},{title:'关联监察案件',detail:'案件 JC2026065 正在结论审核。',level:'调查中',tone:'warning'},{title:'工商信息变化',detail:'近半年主要人员发生2次变更。',level:'需关注',tone:'info'}],['执行10万元违约处罚审批','完成问题批次差异金额核算','提高后续批次抽检比例'],['案件JC2026065','采购员工张某','产品中心','异常批次6个']),common('BP-002','HZ2026-019','佛山市中深爱的科技有限公司','中深爱的','成品供应商','存在原材料采购脱离指定供应体系的行为，处罚建议正在审批。','合作 3.2年 · 年交易 1,480万','高风险',84,'danger',[{label:'合作类型',value:'成品供应商'},{label:'合作年限',value:'3.2年'},{label:'年度交易',value:'1,480万'},{label:'当前状态',value:'整改观察'}],[{title:'采购脱管风险',detail:'海绵类材料未向指定供应商下单。',level:'高风险',tone:'danger'},{title:'违约处罚记录',detail:'2万元违约金正在审批。',level:'处理中',tone:'warning'}],['追溯异常采购批次','完善订单系统校验','三个月整改观察'],['案件JC2026066','供应商管理部','异常采购订单']),common('BP-003','HZ2026-027','杭州某经销商','杭州经销商','经销商','跨区域订单和业绩归属存在异常，已纳入定制业务业绩转移调查。','合作 5.8年 · 年交易 3,120万','中风险',74,'warning',[{label:'合作类型',value:'经销商'},{label:'合作年限',value:'5.8年'},{label:'年度交易',value:'3,120万'},{label:'当前状态',value:'调查中'}],[{title:'业绩转移风险',detail:'多个订单实际履约门店与归属门店不一致。',level:'中风险',tone:'warning'},{title:'跨区域发货',detail:'近半年出现12笔跨区域收货。',level:'待核实',tone:'info'}],['完成订单归属访谈','核查门店关联关系'],['案件JC2026067','杭州融合门店','异常订单12笔'])]
const configs={clues:{eyebrow:'CLUE INTELLIGENCE CENTER',title:'举报投诉线索研判中心',description:'统一接收举报投诉，分析来源、敏感度、关联对象和办理时限，支持研判分流、转案件及闭环反馈。',action:'登记线索',tabs:['分析总览','待研判队列','全部明细'],search:'搜索线索编号、内容或承办人',metrics:[{label:'本月接收线索',value:'36',note:'实名 14 · 匿名 9 · 投诉 13',delta:'环比 +12.5%',tone:'blue',icon:Document,filter:'本月'},{label:'待研判/待分派',value:'13',note:'其中 3 条即将超时',delta:'需及时处理',tone:'orange',icon:Bell,filter:'待研判'},{label:'重大敏感线索',value:'5',note:'涉及关键岗位 8 人',delta:'2 条待负责人决策',tone:'red',icon:Warning,filter:'高风险'},{label:'有效转案率',value:'31.6%',note:'本年转案件 18 起',delta:'同比 +4.2%',tone:'green',icon:TrendCharts,filter:'已转案'}],trendTitle:'线索接收与办结趋势',trendNote:'新增接收和完成研判数量',seriesA:'新增接收',seriesB:'完成研判',trendA:[42,55,48,72,66,78],trendB:[35,46,52,58,70,68],structureTitle:'线索来源结构',structureNote:'近30天主要来源渠道',donut:'conic-gradient(#3978a8 0 39%,#e6a646 39% 67%,#8a72c4 67% 86%,#4cb9a4 86% 100%)',total:'36',structure:[{label:'线上举报',value:'14',ratio:'38.9%',color:'#3978a8'},{label:'投诉热线',value:'10',ratio:'27.8%',color:'#e6a646'},{label:'内部转办',value:'7',ratio:'19.4%',color:'#8a72c4'},{label:'其他来源',value:'5',ratio:'13.9%',color:'#4cb9a4'}],focusTitle:'优先研判队列',rankingTitle:'承办人员办理负荷',rankingNote:'按在办线索、超时和敏感度综合计算',ranking:[{label:'何静',note:'8条在办 · 2条临期',value:91,result:'高负荷'},{label:'生豪',note:'6条在办 · 1条临期',value:76,result:'偏高'},{label:'嫣嫣',note:'5条在办 · 0条临期',value:64,result:'正常'}],detailAction:'提交研判结论',detailTabs:['研判概览','举报材料','关联对象','办理记录'],assessmentTitle:'线索可信度与敏感度评估',assessmentNote:'结合举报材料、关联数据和历史记录',relationTitle:'线索关联关系',items:clueItems},employees:{eyebrow:'EMPLOYEE RISK INTELLIGENCE',title:'员工风险画像中心',description:'聚合岗位、行为、业务、关联关系、案件和历史处置记录，形成可解释、可追溯的员工风险视图。',action:'创建画像',tabs:['分析总览','重点关注人员','全部明细'],search:'搜索员工、部门、岗位或风险信号',metrics:[{label:'纳入画像员工',value:'2,486',note:'关键岗位 386 人',delta:'覆盖率 96.8%',tone:'blue',icon:User,filter:'全部'},{label:'高风险员工',value:'18',note:'5 人新增高风险信号',delta:'环比 +2 人',tone:'red',icon:Warning,filter:'高风险'},{label:'待复核信号',value:'42',note:'最早等待 4 天',delta:'需及时处置',tone:'orange',icon:Bell,filter:'待复核'},{label:'风险处置完成率',value:'87.3%',note:'本月完成 55 项',delta:'同比 +6.1%',tone:'green',icon:CircleCheck,filter:'已处置'}],trendTitle:'员工风险信号趋势',trendNote:'新增风险信号与完成复核数量',seriesA:'新增信号',seriesB:'完成复核',trendA:[38,52,45,64,72,58],trendB:[30,42,48,55,61,70],structureTitle:'员工风险等级结构',structureNote:'按最新综合评分分级',donut:'conic-gradient(#dc6267 0 12%,#e6a646 12% 39%,#4cb9a4 39% 100%)',total:'386',structure:[{label:'高风险',value:'18',ratio:'4.7%',color:'#dc6267'},{label:'中风险',value:'86',ratio:'22.3%',color:'#e6a646'},{label:'低风险',value:'282',ratio:'73.0%',color:'#4cb9a4'}],focusTitle:'重点关注员工',rankingTitle:'部门风险信号分布',rankingNote:'关键岗位人员中的风险信号密度',ranking:[{label:'采购中心',note:'高风险 6人 · 待复核 11项',value:88,result:'较高'},{label:'渠道运营中心',note:'高风险 5人 · 待复核 9项',value:72,result:'关注'},{label:'财经中心',note:'高风险 3人 · 待复核 7项',value:58,result:'正常'}],detailAction:'发起风险复核',detailTabs:['综合画像','岗位风险','行为风险','风险事件','关联分析'],assessmentTitle:'员工综合风险评估',assessmentNote:'岗位固有风险、行为信号和关联事件综合判断',relationTitle:'员工关联网络',items:employeeItems},partners:{eyebrow:'PARTNER RISK INTELLIGENCE',title:'合作商风险画像中心',description:'整合工商信息、合作履约、交易异常、人员关联、监察案件和处罚整改，持续监测合作风险。',action:'创建画像',tabs:['分析总览','重点风险合作商','全部明细'],search:'搜索合作商名称、类型或风险事件',metrics:[{label:'在册合作商',value:'3,268',note:'供应商 986 · 经销商 2,282',delta:'画像覆盖 92.4%',tone:'blue',icon:Connection,filter:'全部'},{label:'高风险合作商',value:'32',note:'9 家处于限制合作',delta:'本月新增 4 家',tone:'red',icon:Warning,filter:'高风险'},{label:'待整改风险',value:'57',note:'12 项接近整改期限',delta:'逾期 6 项',tone:'orange',icon:Bell,filter:'待整改'},{label:'风险闭环率',value:'84.6%',note:'本年完成整改 148 项',delta:'同比 +5.8%',tone:'green',icon:CircleCheck,filter:'已闭环'}],trendTitle:'合作商风险事件趋势',trendNote:'新增风险事件与完成闭环数量',seriesA:'新增风险',seriesB:'完成闭环',trendA:[44,50,58,72,65,54],trendB:[32,40,46,55,63,70],structureTitle:'合作商风险类型',structureNote:'高、中风险事件主要构成',donut:'conic-gradient(#dc6267 0 28%,#e6a646 28% 58%,#8a72c4 58% 79%,#4cb9a4 79% 100%)',total:'126',structure:[{label:'履约质量',value:'35',ratio:'27.8%',color:'#dc6267'},{label:'交易价格',value:'38',ratio:'30.2%',color:'#e6a646'},{label:'关联关系',value:'26',ratio:'20.6%',color:'#8a72c4'},{label:'资质工商',value:'27',ratio:'21.4%',color:'#4cb9a4'}],focusTitle:'重点风险合作商',rankingTitle:'业务类型风险分布',rankingNote:'按高风险合作商占比和待整改数量',ranking:[{label:'原材料供应商',note:'高风险 14家 · 待整改 21项',value:86,result:'较高'},{label:'成品供应商',note:'高风险 9家 · 待整改 18项',value:72,result:'关注'},{label:'经销商',note:'高风险 9家 · 待整改 18项',value:61,result:'正常'}],detailAction:'重新风险评估',detailTabs:['风险评估','工商与合作','主要人员','股东与受益人','变更记录','关联关系'],assessmentTitle:'合作商五维风险评估',assessmentNote:'基础、财务经营、交易行为、人员关系和供应链综合判断',relationTitle:'合作商穿透关系网络',items:partnerItems}}
const config=computed(()=>configs[props.mode]);const selectedId=computed(()=>String(route.params.id||''));const selected=computed(()=>config.value.items.find(item=>item.id===selectedId.value));const filteredItems=computed(()=>config.value.items.filter(item=>(!keyword.value||`${item.code}${item.name}${item.meta}${item.category}`.includes(keyword.value))&&(risk.value==='全部风险等级'||item.status.includes(risk.value.replace('风险',''))||item.tone===(risk.value==='高风险'?'danger':risk.value==='中风险'?'warning':'success'))))
const accentHex = computed(() => props.mode === 'employees' ? '#735ead' : props.mode === 'partners' ? '#147f76' : '#00586D')
const trendChartOption = computed<EChartsCoreOption>(() => ({
  color: [accentHex.value, '#3AEFD0'],
  tooltip: {
    trigger: 'axis',
    axisPointer: { type: 'shadow' },
    backgroundColor: 'rgba(15, 29, 34, 0.94)',
    borderColor: 'rgba(58, 239, 208, 0.25)',
    textStyle: { color: '#ffffff', fontSize: 12 },
  },
  legend: {
    top: 0,
    right: 0,
    icon: 'roundRect',
    itemWidth: 10,
    itemHeight: 10,
    textStyle: { color: '#53686f', fontSize: 12 },
  },
  grid: { left: 10, right: 12, top: 34, bottom: 8, containLabel: true },
  xAxis: {
    type: 'category',
    data: months,
    axisLine: { lineStyle: { color: '#dce6e4' } },
    axisTick: { show: false },
    axisLabel: { color: '#5b6f75', fontSize: 12 },
  },
  yAxis: {
    type: 'value',
    splitLine: { lineStyle: { color: '#edf3f2', type: 'dashed' } },
    axisLabel: { color: '#7a8e94', fontSize: 12 },
  },
  series: [
    {
      name: config.value.seriesA,
      type: 'bar',
      barMaxWidth: 20,
      barGap: '26%',
      itemStyle: { borderRadius: [6, 6, 2, 2] },
      data: config.value.trendA,
    },
    {
      name: config.value.seriesB,
      type: 'bar',
      barMaxWidth: 20,
      itemStyle: { borderRadius: [6, 6, 2, 2] },
      data: config.value.trendB,
    },
  ],
}))
const structureChartOption = computed<EChartsCoreOption>(() => ({
  tooltip: {
    trigger: 'item',
    backgroundColor: '#0F262E',
    borderColor: 'rgba(58, 239, 208, 0.2)',
    borderWidth: 1,
    padding: [9, 12],
    textStyle: { color: '#FFFFFF', fontSize: 12 },
    formatter: (p: any) =>
      `<div style="display:flex;align-items:center;gap:7px"><i style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${p.color}"></i><strong>${p.name}</strong></div>` +
      `<div style="margin-top:4px;color:rgba(255,255,255,0.85);font-variant-numeric:tabular-nums">数量：<b>${p.value} 项</b> &nbsp;·&nbsp; 占比：<b style="color:#3AEFD0">${p.percent}%</b></div>`,
  },
  series: [
    {
      type: 'pie',
      radius: ['58%', '84%'],
      center: ['50%', '50%'],
      padAngle: config.value.structure.length > 1 ? 3 : 0,
      itemStyle: { borderRadius: 6 },
      emphasis: {
        scale: true,
        scaleSize: 6,
        itemStyle: {
          shadowBlur: 14,
          shadowColor: 'rgba(0, 88, 109, 0.18)',
        },
      },
      label: {
        show: true,
        position: 'center',
        formatter: `{total|${config.value.total}}\n{sub|总量}`,
        rich: {
          total: { fontSize: 22, fontWeight: 700, color: '#0f1d22', lineHeight: 28 },
          sub: { fontSize: 12, color: '#7a8e94', lineHeight: 16 },
        },
      },
      labelLine: { show: false },
      data: config.value.structure.map(item => ({
        name: item.label,
        value: Number(item.value) || 0,
        itemStyle: { color: item.color },
      })),
    },
  ],
}))
function onStructureChartClick(params: any) {
  if (params?.name) applyMetric(String(params.name))
}
const legacyShortcuts=computed(()=>props.mode==='employees'?[{workspace:'monitor-list',label:'员工监控列表',note:'24 人监控 · 6 条待处理告警',icon:Bell}]:[{workspace:'relation-graph',label:'关系图谱',note:'穿透人员、股东与关联企业',icon:Share},{workspace:'person-search',label:'自然人反查',note:'按姓名或手机号反查合作商',icon:Search},{workspace:'watchlist',label:'关注列表',note:'持续监控 46 家合作商',icon:Star},{workspace:'blacklist',label:'黑名单',note:'限制合作 12 家',icon:Warning},{workspace:'assessment',label:'评估执行中心',note:'增量评估与任务记录',icon:DataAnalysis}])
const employeeDimensions=[{label:'岗位风险',items:'管理权限、战略决议、岗位绩效',score:86},{label:'行为风险',items:'长期外派、出差走访、外部对接、合作引入',score:72},{label:'财务风险',items:'资金相关、价格商定',score:81},{label:'操作风险',items:'敏感数据录入、修改、外发及机密数据权限',score:78},{label:'关联风险',items:'合作商管理、客户服务',score:91},{label:'背景风险',items:'员工/客户信息、资产及特殊技能',score:64}]
const employeeRadar=employeeDimensions.map(item=>({label:item.label,score:item.score,note:`主要指标：${item.items}。当前风险值 ${item.score}，${item.score>=75?'建议进入重点复核队列。':item.score>=50?'建议保持持续监测。':'当前处于可控区间。'}`}))
const behaviorTopics=[{label:'差旅风险',note:'超标费用、异常酒店与行程',value:'12项',tone:'orange',icon:Suitcase},{label:'财务风险',note:'大额转账与异常供应商付款',value:'8项',tone:'red',icon:Money},{label:'操作风险',note:'异常登录与关键权限使用',value:'16项',tone:'blue',icon:Lock}]
const partnerAssessments=[{label:'基础信息风险',score:82,factors:2,level:'中风险',tone:'warning'},{label:'财务与经营风险',score:74,factors:3,level:'中风险',tone:'warning'},{label:'交易行为风险',score:58,factors:4,level:'高风险',tone:'danger'},{label:'人员与关系风险',score:46,factors:5,level:'高风险',tone:'danger'},{label:'供应链风险',score:69,factors:2,level:'中风险',tone:'warning'}]
const partnerRadar=[{label:'基础信息',score:42,note:'资质有效性、工商变更和司法信息形成 2 个关注因子。'},{label:'财务经营',score:56,note:'经营稳定性与财务异常形成 3 个中风险因子。'},{label:'交易行为',score:78,note:'价格偏离、订单集中和异常结算形成 4 个高风险因子。'},{label:'人员关系',score:88,note:'主要人员、受益人与内部员工关联形成 5 个高风险因子。'},{label:'供应链',score:64,note:'履约质量、来源合规和供应稳定性形成 2 个关注因子。'}]
const industries=[{label:'家具制造',value:88,count:846},{label:'批发零售',value:71,count:682},{label:'原材料',value:54,count:518},{label:'物流服务',value:32,count:306}]
const special=computed(()=>{const label=workspace.value==='monitor-list'?'员工监控列表':workspace.value==='relation-graph'?'合作商关系图谱':workspace.value==='person-search'?'自然人反查':workspace.value==='watchlist'?'合作商关注列表':workspace.value==='blacklist'?'合作商黑名单':'风险评估执行中心';return{eyebrow:'SUPERVISION WORKSPACE',title:label,description:workspace.value==='monitor-list'?'管理已加入监控的员工、告警状态、监控规则与处置情况。':workspace.value==='assessment'?'执行全量或增量风险评估，查看评估任务、风险因子和历史结果。':'从合作商主档继续穿透人员、关系、关注状态与限制合作信息。',action:workspace.value==='assessment'?'执行增量评估':workspace.value==='person-search'?'新建反查':'导出清单',search:`搜索${label}内容`,metrics:workspace.value==='monitor-list'?[{label:'监控总数',value:'24',note:'较上月新增 3 人'},{label:'待处理告警',value:'6',note:'2 条高风险告警'},{label:'高风险员工',value:'8',note:'占监控人员 33.3%'},{label:'今日新增',value:'2',note:'来自自动规则'}]:[{label:'关注合作商',value:'46',note:'本月新增 5 家'},{label:'黑名单合作商',value:'12',note:'3 家待复核'},{label:'关联自然人',value:'186',note:'命中内部人员 8 人'},{label:'待评估任务',value:'9',note:'2 项执行失败'}]}})
const specialItems=computed(()=>props.mode==='employees'?employeeItems:partnerItems)
watch(()=>props.mode,()=>{view.value='分析总览';detailTab.value=config.value.detailTabs[0];reset()});watch(selectedId,()=>detailTab.value=config.value.detailTabs[0])
function basePath(){return props.mode==='clues'?'/supervision/clues':props.mode==='employees'?'/supervision/employees':'/supervision/partners'}function openDetail(id:string){router.push(`${basePath()}/${id}`)}function back(){router.push(basePath())}function goWorkspace(name:string){router.push(`${basePath()}/${name}`)}function reset(){keyword.value='';period.value='近30天';risk.value='全部风险等级';department.value='全部部门'}function applyMetric(filter:string){if(filter.includes('高风险'))risk.value='高风险';else view.value=config.value.tabs[1];notify(`已按“${filter}”筛选`)}function openRadarDimension(label:string){view.value=config.value.tabs[1];notify(`已进入“${label}”重点对象列表`)}function notify(message:string){toast.value=message;window.clearTimeout(timer);timer=window.setTimeout(()=>toast.value='',2400)}
function mapProfile(row:ProfileItem):Item{return {id:row.id,code:row.code,name:row.name,short:row.short,category:row.category,description:row.description,meta:row.meta,status:row.status,score:row.score,tone:row.tone,facts:row.facts,signals:row.signals.map(item=>({title:item.title,detail:item.detail,level:item.level,tone:item.tone})),actions:row.actions,relations:row.relations.map(item=>String(item.name||item.id||item.type||'')),timeline:row.events.map(item=>({title:String(item.title||'画像操作'),detail:String(item.detail||''),time:String(item.time||''),user:String(item.user||'系统')}))}}
async function loadProfiles(){if(props.mode==='clues')return;try{const response=await intelligenceKnowledgeRepository.profiles(props.mode);const target=props.mode==='employees'?employeeItems:partnerItems;target.splice(0,target.length,...response.data.items.map(mapProfile));notify(`画像聚合契约已连接，数据范围：${response.data.scope==='all'?'全量':'本人'}`)}catch{notify('画像聚合接口暂不可用，当前保留校准样例')}}
async function runReversePerson(){try{const result=await intelligenceKnowledgeRepository.reversePerson(keyword.value);reverseCount.value=result.data.count;notify(`反查完成：发现 ${result.data.count} 个关系节点`)}catch(e:any){notify(e?.response?.data?.message||'自然人反查失败')}}
async function toggleWatch(){if(props.mode!=='partners'||!selected.value)return notify('员工重点关注已加入操作预览');try{await intelligenceKnowledgeRepository.updatePartnerWatch(selected.value.id,{action:'watch'});notify('已加入合作商关注列表；正式迁移前未写入数据库')}catch(e:any){notify(e?.response?.data?.message||'关注操作失败')}}
async function executeProfileAction(){if(props.mode!=='partners'||!selected.value)return notify('员工风险复核预览已创建');try{const result=await intelligenceKnowledgeRepository.evaluatePartner(selected.value.id,'incremental');notify(`评估完成：${result.data.result.score} 分，正式迁移前未写入数据库`)}catch(e:any){notify(e?.response?.data?.message||'合作商评估失败')}}
onMounted(loadProfiles)
</script>

<style scoped>
.supervision-page{--accent:#b96a35;max-width:1760px;margin:0 auto;padding:24px 28px 46px;color:var(--color-text);font-variant-numeric:tabular-nums}.mode-employees{--accent:#735ead}.mode-partners{--accent:#147f76}.page-hero,.detail-head{display:flex;align-items:flex-end;justify-content:space-between;gap:22px;margin-bottom:16px}.page-hero p{margin:0 0 6px;color:var(--linsy-accent-text);font-size:12px;font-weight:700;letter-spacing:.12em}.page-hero h1,.detail-head h1{margin:0;color:var(--linsy-immersive-deep);font-size:28px}.page-hero span,.detail-head p{display:block;max-width:850px;margin:7px 0 0;color:var(--color-text-secondary);font-size:13.5px;line-height:1.65}.page-hero>div:last-child,.detail-head>div:last-child{display:flex;gap:8px}.page-hero button,.detail-head button,.records-panel>header button{height:38px;display:flex;align-items:center;gap:6px;padding:0 14px;border:1px solid var(--color-border);border-radius:10px;background:white;font-size:13px;cursor:pointer}.primary{border-color:var(--accent)!important;color:white!important;background:var(--accent)!important}.view-tabs{display:flex;align-items:center;gap:5px;margin-bottom:12px;padding:5px;border:1px solid var(--color-border);border-radius:12px;background:white}.view-tabs button{padding:8px 14px;border:0;border-radius:8px;color:var(--color-text-secondary);font-size:13px;background:transparent;cursor:pointer}.view-tabs button.active{color:white;background:var(--accent);font-weight:600}.view-tabs span{margin-left:auto;padding-right:10px;color:var(--color-text-tertiary);font-size:12px}.filter-strip{display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin-bottom:14px;padding:12px 14px;border:1px solid var(--color-border);border-radius:14px;background:white}.filter-strip>button{height:36px;padding:0 14px;border:1px solid var(--color-border);border-radius:9px;background:white;font-size:13px;cursor:pointer}.metric-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:14px}.metric-grid button{position:relative;display:flex;align-items:center;gap:12px;padding:16px 18px;border:1px solid rgba(0,88,109,.07);border-radius:14px;text-align:left;background:white;box-shadow:var(--shadow-card);cursor:pointer;transition:transform .16s ease,border-color .16s ease}.metric-grid button:hover{transform:translateY(-1px);border-color:rgba(0,88,109,.2)}.metric-grid span{min-width:0;flex:1}.metric-grid small,.metric-grid strong,.metric-grid em{display:block}.metric-grid small{color:var(--color-text-secondary);font-size:12.5px}.metric-grid strong{margin:4px 0;font-size:24px;color:var(--color-text)}.metric-grid em{color:var(--color-text-tertiary);font-size:12px;font-style:normal}.metric-grid>button>i{width:42px;height:42px;display:grid;place-items:center;border-radius:12px}.metric-grid>button>b{position:absolute;top:12px;right:14px;font-size:12px;font-weight:600}.blue i{color:#3978a8;background:#e6f1f8}.red i,.danger{color:#c95559;background:#ffeaec}.orange i,.warning{color:#bb741f;background:#fff1df}.green i,.success{color:#108b76;background:#e2f8f2}.blue>b{color:#3978a8}.red>b{color:#c95559}.orange>b{color:#bb741f}.green>b{color:#108b76}.panel,.records-panel{min-width:0;padding:18px 20px;border:1px solid rgba(0,88,109,.07);border-radius:16px;background:white;box-shadow:var(--shadow-card)}.analysis-layout{display:grid;grid-template-columns:1.35fr 1fr;gap:14px}.panel-head small{color:var(--linsy-accent-text);font-size:11px;font-weight:700;letter-spacing:.1em}.panel-head h2{margin:3px 0 0;font-size:16px;color:var(--color-text)}.panel-head p{margin:4px 0 0;color:var(--color-text-tertiary);font-size:12.5px}.structure-content{display:grid;grid-template-columns:170px minmax(0,1fr);align-items:center;gap:14px;margin-top:8px}.structure-chart-box{width:100%;min-width:0}.structure-legend-list button{display:grid;grid-template-columns:8px 1fr auto auto;align-items:center;gap:8px;width:100%;padding:8px 4px;border:0;border-bottom:1px solid #edf2f1;text-align:left;background:transparent;cursor:pointer;border-radius:6px}.structure-legend-list button:hover{background:#f5faf9}.structure-legend-list button>i{width:8px;height:8px;border-radius:2px}.structure-legend-list button span{font-size:13px;color:var(--color-text)}.structure-legend-list button strong{font-size:13px;color:var(--color-text)}.structure-legend-list button em{color:var(--color-text-tertiary);font-size:12px;font-style:normal}.focus-list{display:grid;margin-top:10px}.focus-list button{display:grid;grid-template-columns:36px minmax(0,1fr) auto 14px;align-items:center;gap:10px;padding:10px 4px;border:0;border-bottom:1px solid #edf2f1;text-align:left;background:transparent;cursor:pointer}.focus-list button:hover{background:#f7fbfa}.focus-list b{width:34px;height:34px;display:grid;place-items:center;border-radius:9px;font-size:13px}.focus-list span{min-width:0}.focus-list strong,.focus-list small{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.focus-list strong{font-size:13px;color:var(--color-text)}.focus-list small{margin-top:3px;color:var(--color-text-tertiary);font-size:12px}.focus-list em{padding:3px 8px;border-radius:6px;font-size:12px;font-style:normal}.panel-link{width:100%;display:flex;justify-content:center;align-items:center;gap:4px;margin-top:10px;padding:9px;border:0;border-radius:9px;color:var(--linsy-immersive);font-size:13px;font-weight:500;background:#edf7f5;cursor:pointer}.ranking-list{display:grid;gap:14px;margin-top:14px}.ranking-list button{display:grid;grid-template-columns:minmax(130px,1fr) 1.1fr 56px;align-items:center;gap:10px;border:0;text-align:left;background:transparent;cursor:pointer}.ranking-list span strong,.ranking-list span small{display:block}.ranking-list span strong{font-size:13px;color:var(--color-text)}.ranking-list span small{margin-top:3px;color:var(--color-text-tertiary);font-size:12px}.ranking-list>button>i{height:8px;overflow:hidden;border-radius:8px;background:#edf3f2}.ranking-list>button>i em{display:block;height:100%;border-radius:inherit;background:linear-gradient(90deg,var(--accent),#3aefd0)}.ranking-list b{font-size:12px;text-align:right;color:var(--color-text-secondary)}.records-panel>header{display:flex;justify-content:space-between;align-items:center}.records-panel h2{margin:0;font-size:18px}.records-panel header p{margin:4px 0 0;color:var(--color-text-tertiary);font-size:13px}.record-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:12px;margin-top:14px}.record-grid>button{display:grid;grid-template-columns:42px minmax(0,1fr) 14px;align-items:start;gap:12px;padding:15px;border:1px solid var(--color-border);border-radius:12px;text-align:left;background:white;cursor:pointer}.record-grid .score{width:40px;height:40px;display:grid;place-items:center;border-radius:11px;font-weight:700;font-size:14px}.record-grid small{color:var(--color-text-tertiary);font-size:12px}.record-grid strong{display:block;margin:4px 0;font-size:14px;color:var(--color-text)}.record-grid p{margin:0;color:var(--color-text-secondary);font-size:12.5px;line-height:1.55}.record-grid footer{display:flex;justify-content:space-between;align-items:center;margin-top:9px}.record-grid footer span{font-size:12px;color:var(--color-text-tertiary)}.record-grid footer em{padding:3px 8px;border-radius:6px;font-size:12px;font-style:normal}.detail-head{align-items:center}.detail-head>button{height:auto;padding:8px 12px}.detail-head>div:nth-child(2){min-width:0;flex:1}.detail-head>div:nth-child(2)>span{color:var(--linsy-accent-text);font-size:12px;font-weight:600}.identity-strip{display:grid;grid-template-columns:90px repeat(4,1fr) auto;align-items:center;gap:15px;margin-bottom:12px;padding:16px;border:1px solid var(--color-border);border-radius:14px;background:white}.risk-score{width:76px;height:76px;display:grid;place-content:center;border-radius:50%;text-align:center}.risk-score strong,.risk-score span{display:block}.risk-score strong{font-size:24px}.risk-score span{font-size:11px}.identity-strip>div:not(.risk-score) small,.identity-strip>div:not(.risk-score) strong{display:block}.identity-strip>div:not(.risk-score) small{color:var(--color-text-tertiary);font-size:12px}.identity-strip>div:not(.risk-score) strong{margin-top:4px;font-size:14px}.identity-strip>em{padding:5px 10px;border-radius:8px;font-size:12px;font-style:normal}.detail-tabs{display:flex;gap:4px;margin-bottom:12px;padding:5px;border:1px solid var(--color-border);border-radius:11px;background:white}.detail-tabs button{padding:8px 14px;border:0;border-radius:8px;background:transparent;font-size:13px;cursor:pointer}.detail-tabs button.active{color:white;background:var(--accent);font-weight:600}.detail-grid{display:grid;grid-template-columns:1.35fr .8fr;gap:14px}.signal-list{display:grid;margin-top:12px}.signal-list button{display:grid;grid-template-columns:8px 1fr auto;align-items:center;gap:10px;padding:11px 4px;border:0;border-bottom:1px solid #edf2f1;text-align:left;background:transparent}.signal-list button>i{width:8px;height:8px;border-radius:50%}.signal-list strong,.signal-list small{display:block}.signal-list strong{font-size:13px}.signal-list small{margin-top:3px;color:var(--color-text-tertiary);font-size:12px}.signal-list em{padding:3px 8px;border-radius:6px;font-size:12px;font-style:normal}.action-card>div{display:grid;gap:8px;margin-top:12px}.action-card>div button{display:flex;align-items:center;gap:7px;padding:10px;border:0;border-radius:9px;text-align:left;font-size:13px;background:#f4f8f7}.action-card footer{display:flex;justify-content:flex-end;margin-top:12px}.action-card footer button{padding:8px 14px;border-radius:9px;font-size:13px}.relation-card{min-height:275px}.relation-map{position:relative;height:205px;margin-top:10px}.relation-map span{position:absolute;padding:8px 12px;border:1px solid var(--color-border);border-radius:9px;font-size:12px;background:white}.relation-map .center{top:82px;left:42%;border-color:var(--accent);color:white;background:var(--accent)}.relation-map .n1{top:10px;left:8%}.relation-map .n2{top:18px;right:8%}.relation-map .n3{bottom:10px;left:10%}.relation-map .n4{right:8%;bottom:18px}.timeline{display:grid;margin-top:13px}.timeline article{display:flex;gap:10px;padding-bottom:13px}.timeline article>i{width:8px;height:8px;flex:0 0 8px;margin-top:5px;border-radius:50%;background:var(--accent)}.timeline strong{font-size:13px}.timeline p{margin:3px 0;color:var(--color-text-secondary);font-size:12.5px}.timeline small{color:var(--color-text-tertiary);font-size:12px}.subpage-grid{display:grid;gap:10px;margin-top:14px}.subpage-grid article{display:grid;grid-template-columns:36px 1fr auto auto;align-items:center;gap:10px;padding:13px;border:1px solid var(--color-border);border-radius:10px}.subpage-grid article>span{font-size:17px;color:var(--accent);font-weight:700}.subpage-grid strong{font-size:13.5px}.subpage-grid p{margin:4px 0;color:var(--color-text-secondary);font-size:12.5px}.subpage-grid small{font-size:12px;color:var(--color-text-tertiary)}.subpage-grid em{padding:3px 8px;border-radius:6px;font-size:12px;font-style:normal}.subpage-grid button{border:0;color:var(--linsy-immersive);font-size:13px;background:transparent;cursor:pointer}.toast{position:fixed;right:28px;bottom:28px;z-index:400;display:flex;align-items:center;gap:7px;padding:12px 16px;border-radius:11px;color:white;font-size:13px;background:var(--linsy-immersive-deep);box-shadow:var(--shadow-float)}
.graph-toolbar{display:flex;align-items:center;gap:10px;margin:12px 0 8px}.graph-toolbar input{flex:1;height:36px;padding:0 10px;border:1px solid var(--color-border);border-radius:8px}.graph-toolbar button{height:36px;padding:0 12px;border:0;border-radius:8px;color:white;background:var(--linsy-immersive);cursor:pointer}.graph-toolbar em{font-size:11px;font-style:normal;color:#789094}.graph-toolbar em.up{color:#16826e}.graph-toolbar em.down{color:#cf5b59}.graph-empty{min-height:220px;display:grid;place-content:center;gap:6px;text-align:center;color:#91a2a4;border:1px dashed var(--color-border);border-radius:12px;background:#f7faf9}.graph-empty strong{color:#536f75}.graph-chart{height:420px;width:100%}.legacy-shortcuts{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin-bottom:14px}.legacy-shortcuts>button{display:grid;grid-template-columns:38px 1fr 14px;align-items:center;gap:10px;padding:12px;border:1px solid var(--color-border);border-radius:12px;text-align:left;background:white;cursor:pointer}.mode-employees .legacy-shortcuts{grid-template-columns:minmax(260px,360px)}.legacy-shortcuts>button>span{width:38px;height:38px;display:grid;place-items:center;border-radius:10px;color:var(--accent);background:#eef6f4}.legacy-shortcuts strong,.legacy-shortcuts small{display:block}.legacy-shortcuts strong{font-size:13px;color:var(--color-text)}.legacy-shortcuts small{margin-top:3px;color:var(--color-text-tertiary);font-size:12px}.domain-analysis-grid{display:grid;grid-template-columns:1.35fr .8fr;gap:14px;margin-top:14px}.dimension-bars,.assessment-list,.partner-score-detail{display:grid;gap:11px;margin-top:15px}.dimension-bars button,.assessment-list button,.partner-score-detail button{display:grid;grid-template-columns:minmax(185px,1.4fr) 1fr 44px auto;align-items:center;gap:10px;border:0;text-align:left;background:transparent}.dimension-bars span strong,.dimension-bars span small,.assessment-list span strong,.assessment-list span small,.partner-score-detail span strong,.partner-score-detail span small{display:block}.dimension-bars span strong,.assessment-list span strong,.partner-score-detail span strong{font-size:13px}.dimension-bars span small,.assessment-list span small,.partner-score-detail span small{margin-top:3px;color:var(--color-text-tertiary);font-size:12px}.dimension-bars>button>i,.assessment-list>button>i,.partner-score-detail>button>i{height:8px;overflow:hidden;border-radius:8px;background:#edf3f2}.dimension-bars>button>i em,.assessment-list>button>i em,.partner-score-detail>button>i em{display:block;height:100%;border-radius:inherit;background:linear-gradient(90deg,var(--accent),#3aefd0)}.dimension-bars>button>b,.assessment-list>button>b,.partner-score-detail>button>b{font-size:13px}.assessment-list>button>em{padding:3px 7px;border-radius:6px;font-size:12px;font-style:normal}.behavior-panel>div{display:grid;gap:9px;margin-top:14px}.behavior-panel>div>button{display:grid;grid-template-columns:36px 1fr auto;align-items:center;gap:10px;padding:11px;border:1px solid var(--color-border);border-radius:10px;text-align:left;background:#fbfdfc}.behavior-panel>div>button>span{width:36px;height:36px;display:grid;place-items:center;border-radius:9px}.behavior-panel strong,.behavior-panel small{display:block}.behavior-panel strong{font-size:13px}.behavior-panel small{margin-top:3px;color:var(--color-text-tertiary);font-size:12px}.behavior-panel b{font-size:13px}.status-summary{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:14px 0}.status-summary span{padding:12px;border-radius:10px;text-align:center;background:#f3f7f6}.status-summary strong,.status-summary small{display:block}.status-summary strong{font-size:18px}.status-summary small{margin-top:3px;color:var(--color-text-tertiary);font-size:12px}.industry-list{display:grid;gap:10px}.industry-list button{display:grid;grid-template-columns:82px 1fr 38px;align-items:center;gap:8px;border:0;text-align:left;background:transparent}.industry-list span,.industry-list b{font-size:12.5px}.industry-list i{height:7px;overflow:hidden;border-radius:6px;background:#edf3f2}.industry-list i em{display:block;height:100%;border-radius:inherit;background:linear-gradient(90deg,var(--accent),#3aefd0)}.legacy-detail-wide{grid-column:1/-1}.employee-risk-sections{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:14px}.employee-risk-sections section{padding:13px;border:1px solid var(--color-border);border-radius:11px;background:#fbfdfc}.employee-risk-sections span,.employee-risk-sections strong,.employee-risk-sections small{display:block}.employee-risk-sections span{color:var(--accent);font-size:12px;font-weight:600}.employee-risk-sections strong{margin:5px 0;font-size:13.5px}.employee-risk-sections small{color:var(--color-text-tertiary);font-size:12px;line-height:1.5}.risk-factor-box{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-top:14px}.risk-factor-box span{padding:12px;border:1px solid #f2d7d4;border-radius:10px;background:#fff8f7}.risk-factor-box b,.risk-factor-box small{display:block}.risk-factor-box b{font-size:13px;color:#b85c57}.risk-factor-box small{margin-top:5px;color:var(--color-text-secondary);font-size:12px;line-height:1.5}.special-head{display:grid;grid-template-columns:auto 1fr auto;align-items:center;gap:16px;margin-bottom:14px}.special-head>button{height:38px;padding:0 12px;border:1px solid var(--color-border);border-radius:9px;background:white;font-size:13px}.special-head p{margin:0;color:var(--linsy-accent-text);font-size:12px;font-weight:700;letter-spacing:.1em}.special-head h1{margin:3px 0;font-size:26px}.special-head span{color:var(--color-text-secondary);font-size:13px}.special-metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:14px}.special-metrics article{padding:16px;border:1px solid var(--color-border);border-radius:12px;background:white;box-shadow:var(--shadow-card)}.special-metrics small,.special-metrics strong,.special-metrics em{display:block}.special-metrics small{color:var(--color-text-secondary);font-size:12.5px}.special-metrics strong{margin:5px 0;font-size:24px}.special-metrics em{color:var(--color-text-tertiary);font-size:12px;font-style:normal}.special-list>header{display:flex;justify-content:space-between;margin-bottom:12px}.special-list>header label,.person-search>label{display:flex;align-items:center;gap:7px;min-width:320px;padding:0 10px;border:1px solid var(--color-border);border-radius:9px}.special-list input,.person-search input{flex:1;border:0;outline:0}.special-list>header>button{padding:7px 12px;border:1px solid var(--color-border);border-radius:9px;background:white;font-size:13px}.special-list>div{display:grid;gap:8px}.special-list>div>button{display:grid;grid-template-columns:38px 1fr auto 14px;align-items:center;gap:10px;padding:12px;border:1px solid var(--color-border);border-radius:10px;text-align:left;background:#fbfdfc}.special-list>div>button>b{width:36px;height:36px;display:grid;place-items:center;border-radius:9px}.special-list strong,.special-list small,.special-list em{display:block}.special-list strong{margin:3px 0;font-size:13.5px}.special-list small,.special-list em{color:var(--color-text-tertiary);font-size:12px;font-style:normal}.special-list>div>button>i{padding:4px 8px;border-radius:6px;font-size:12px;font-style:normal}.graph-workspace{min-height:520px}.large-relation{position:relative;height:420px;margin-top:20px;background:radial-gradient(circle at center,rgba(58,239,208,.12),transparent 55%)}.large-relation span{position:absolute;min-width:136px;padding:12px;border:1px solid var(--color-border);border-radius:11px;text-align:center;font-size:12px;background:white;box-shadow:var(--shadow-card)}.large-relation b{display:block;margin-top:4px;font-size:13px}.large-relation .core{top:165px;left:calc(50% - 75px);min-width:150px;border-color:var(--accent);color:white;font-size:14px;font-weight:600;background:var(--accent)}.large-relation .g1{top:25px;left:15%}.large-relation .g2{top:25px;right:15%}.large-relation .g3{top:170px;left:5%}.large-relation .g4{top:170px;right:5%}.large-relation .g5{bottom:25px;left:18%}.large-relation .g6{right:18%;bottom:25px}.person-search>label{height:46px;margin:24px 0}.person-search>label button{height:34px;padding:0 14px;border:0;border-radius:8px;color:white;background:var(--accent)}.person-result{display:grid;grid-template-columns:44px 1fr auto;align-items:center;gap:10px;padding:14px;border:1px solid var(--color-border);border-radius:11px}.person-result .avatar{width:42px;height:42px;display:grid;place-items:center;border-radius:12px;color:white;font-size:15px;font-weight:600;background:var(--accent)}.person-result strong,.person-result small{display:block}.person-result strong{font-size:14px}.person-result small{margin-top:4px;color:var(--color-text-tertiary);font-size:12.5px}.person-result button{border:0;color:var(--linsy-immersive);font-size:13px;background:transparent}
@media(max-width:1100px){.metric-grid{grid-template-columns:repeat(2,1fr)}.analysis-layout,.detail-grid,.domain-analysis-grid{grid-template-columns:1fr}.legacy-shortcuts{grid-template-columns:repeat(3,1fr)}.filter-strip{grid-template-columns:1fr 1fr}.filter-strip label{grid-column:1/-1}.identity-strip{grid-template-columns:80px repeat(2,1fr)}.employee-risk-sections{grid-template-columns:repeat(2,1fr)}}
@media(max-width:720px){.supervision-page{padding:20px 15px 34px}.page-hero,.detail-head{align-items:flex-start;flex-direction:column}.page-hero>div:last-child,.detail-head>div:last-child{width:100%}.page-hero button,.detail-head>div:last-child button{flex:1;justify-content:center}.view-tabs{overflow:auto}.view-tabs span{display:none}.filter-strip,.metric-grid,.record-grid,.legacy-shortcuts,.special-metrics{grid-template-columns:1fr}.filter-strip label{grid-column:auto}.structure-content{grid-template-columns:1fr;justify-items:center}.structure-content>div:last-child{width:100%}.identity-strip{grid-template-columns:70px 1fr}.identity-strip>em{grid-column:1/-1}.detail-tabs{overflow:auto}.detail-tabs button{white-space:nowrap}.subpage-grid article{grid-template-columns:30px 1fr}.subpage-grid article>em,.subpage-grid article>button{display:none}.employee-risk-sections,.risk-factor-box{grid-template-columns:1fr}.special-head{grid-template-columns:1fr}.large-relation{height:auto;display:grid;gap:8px}.large-relation span{position:static}.person-search>label{min-width:0}.assessment-list button,.dimension-bars button{grid-template-columns:1fr 1fr 35px}.assessment-list button>em{display:none}}
</style>
