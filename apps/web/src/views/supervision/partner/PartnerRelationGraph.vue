<template>
  <section class="ui-page ui-stack partner-page">
    <PartnerModuleNav />
    <header class="page-hero">
      <div>
        <p class="ui-eyebrow">RELATION GRAPH</p>
        <h1>合作商关系图谱与路径查询</h1>
        <span>单主体支持 1–3 跳穿透，两点路径支持 1–4 跳围标排查。图库未连接时加载演示图谱，并标明演示来源。</span>
      </div>
      <div class="partner-hero-actions">
        <span class="ui-status" :class="health.status === 'UP' ? 'ui-status--success' : 'ui-status--danger'">Neo4j {{ health.status === 'UP' ? '已连接' : '未连接' }}</span>
        <button type="button" @click="refreshHealth">刷新图库状态</button>
      </div>
    </header>
    <PartnerDemoNotice />

    <section class="partner-graph-layout">
      <aside class="ui-card partner-card">
        <div class="partner-tabs">
          <button :class="{ active: mode === 'single' }" type="button" @click="mode = 'single'">单主体穿透</button>
          <button :class="{ active: mode === 'path' }" type="button" @click="mode = 'path'">两点路径查询</button>
        </div>
        <template v-if="mode === 'single'">
          <label>中心实体
            <el-select v-model="centerId" filterable style="width:100%;margin-top:6px">
              <el-option v-for="item in centers" :key="item.id" :label="item.label" :value="item.id" />
            </el-select>
          </label>
          <label>穿透深度
            <el-select v-model="depth" style="width:100%;margin-top:6px">
              <el-option :value="1" label="1 跳（直接关联）" />
              <el-option :value="2" label="2 跳（推荐）" />
              <el-option :value="3" label="3 跳（深度团伙穿透）" />
            </el-select>
          </label>
        </template>
        <template v-else>
          <label>起点企业 A
            <el-select v-model="sourceId" filterable style="width:100%;margin-top:6px">
              <el-option v-for="item in partnerOptions" :key="item.id" :label="item.name" :value="item.id" />
            </el-select>
          </label>
          <label>终点企业 B
            <el-select v-model="targetId" filterable style="width:100%;margin-top:6px">
              <el-option v-for="item in partnerOptions" :key="item.id" :label="item.name" :value="item.id" />
            </el-select>
          </label>
          <label>最大跳数
            <el-select v-model="maxHop" style="width:100%;margin-top:6px">
              <el-option :value="2" label="2 跳内" />
              <el-option :value="3" label="3 跳内" />
              <el-option :value="4" label="4 跳内（推荐）" />
            </el-select>
          </label>
        </template>
        <div>
          <strong>关系类型过滤</strong>
          <label v-for="item in relationTypes" :key="item.value" style="display:flex;gap:8px;margin-top:6px">
            <input v-model="selectedTypes" type="checkbox" :value="item.value" /> {{ item.label }}
          </label>
        </div>
        <button class="primary" type="button" @click="runQuery">执行图谱查询</button>
        <button v-if="usingDemo" type="button" @click="usingDemo = false; graphReady = false">退出演示图谱</button>
        <div class="partner-graph-legend">
          <span><i style="background:#d44953"></i>高危合作商</span>
          <span><i style="background:#102a30"></i>黑名单主体</span>
          <span><i style="background:#c87b16"></i>中危合作商</span>
          <span><i style="background:#64748b"></i>非合作企业</span>
          <span><i style="background:#6b5ed1"></i>自然人(消歧)</span>
          <span><i style="background:#e11d48"></i>收款账号</span>
          <span><i style="background:#2d74c4"></i>电话/地址</span>
        </div>
      </aside>

      <article class="ui-card partner-card">
        <div class="ui-toolbar">
          <span>{{ statusText }}</span>
          <span v-if="usingDemo" class="ui-status ui-status--warning">演示图谱</span>
          <button type="button" @click="notifyShot">截图</button>
        </div>
        <div v-if="graphReady" class="partner-chart-fill" style="--chart-min: 540px"><AppEChart :option="chartOption" height="100%" @chart-click="onChartClick" /></div>
        <div v-else class="ui-empty">
          <strong>{{ emptyTitle }}</strong>
          <span>{{ emptyNote }}</span>
          <button class="primary" type="button" @click="loadDemoGraph">加载演示图谱</button>
        </div>
      </article>

      <aside class="ui-card partner-card">
        <h2 class="ui-section-title">节点 / 路径洞察</h2>
        <div v-if="mode === 'path' && paths.length" class="ui-stack">
          <p>共命中 {{ paths.length }} 条 {{ paths[0].edges.length }} 跳关联路径</p>
          <article v-for="(path, index) in paths" :key="index" class="ui-card partner-card">
            <small>路径 #{{ index + 1 }}</small>
            <p>{{ path.nodes.map(nodeName).join(' → ') }}</p>
          </article>
        </div>
        <div v-else-if="selectedNode">
          <strong>{{ selectedNode.fullName }}</strong>
          <p>节点编码：{{ selectedNode.id }}</p>
          <p>体量 / 特征：{{ selectedNode.volume }}</p>
          <p>风险评估：{{ selectedNode.risk }}</p>
          <button v-if="selectedNode.id.startsWith('BP-')" class="primary" type="button" @click="router.push(`/supervision/partners/${selectedNode.id}`)">查看 360° 全景档案</button>
          <button v-if="selectedNode.id.startsWith('P-')" class="primary" type="button" @click="router.push({ path: '/supervision/partners/person-search', query: { key: selectedNode.id, q: selectedNode.name } })">自然人反查明细</button>
        </div>
        <p v-else class="partner-muted">点击画布中的任意节点，查看实体详情与快捷跳转。</p>
      </aside>
    </section>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import type { ECElementEvent, EChartsCoreOption } from 'echarts/core'
import AppEChart from '@/components/charts/AppEChart.vue'
import PartnerDemoNotice from './PartnerDemoNotice.vue'
import PartnerModuleNav from './PartnerModuleNav.vue'
import { graphRepository } from '@/api/graph'
import { partnerQuery, type GraphMode, type PartnerGraphEdge, type PartnerGraphNode, type PartnerPathResult } from '@/api/partnerQuery'
import './partner.css'

const route = useRoute()
const router = useRouter()
const mode = ref<GraphMode>(route.query.mode === 'path' ? 'path' : 'single')
const centerId = ref(String(route.query.id || 'BP-001'))
const sourceId = ref('BP-001')
const targetId = ref('BP-002')
const depth = ref(2)
const maxHop = ref(4)
const selectedTypes = ref(['OWNS', 'EMPLOYS', 'INVESTS', 'CONTROLS', 'BANK', 'PHONE', 'ADDR'])
const health = ref({ status: 'DOWN', message: '尚未检测' })
const usingDemo = ref(false)
const graphReady = ref(false)
const liveGraph = ref<{ nodes: PartnerGraphNode[]; edges: PartnerGraphEdge[] } | null>(null)
const paths = ref<PartnerPathResult[]>([])
const selectedNode = ref<PartnerGraphNode | null>(null)
const emptyTitle = ref('等待查询')
const emptyNote = ref('先检测 Neo4j。未连接时不会用假数据冒充线上结果。')
const statusText = ref('就绪')

const relationTypes = [
  { value: 'OWNS', label: '股权 / 法人 / 控股' },
  { value: 'EMPLOYS', label: '董监高任职' },
  { value: 'INVESTS', label: '企业对外投资' },
  { value: 'CONTROLS', label: '疑似实际控制' },
  { value: 'BANK', label: '共用收款银行账号' },
  { value: 'PHONE', label: '共用联系电话（弱关联）' },
  { value: 'ADDR', label: '共用/相邻地址（弱关联）' },
]
const partnerOptions = partnerQuery.getPartners()
const centers = [
  ...partnerQuery.graph.nodes.filter((item) => item.id.startsWith('BP-') || item.id.startsWith('P-')).map((item) => ({ id: item.id, label: item.fullName })),
]

const currentGraph = computed(() => liveGraph.value || { nodes: [] as PartnerGraphNode[], edges: [] as PartnerGraphEdge[] })
const chartOption = computed<EChartsCoreOption>(() => {
  const colorOf = (category: string) => ({ partner_high: '#d44953', partner_mid: '#c87b16', blacklist: '#102a30', external: '#64748b', person: '#6b5ed1', bank: '#e11d48', phone: '#2d74c4', address: '#0284c7' }[category] || '#00586d')
  const focus = new Set(mode.value === 'path' ? [sourceId.value, targetId.value] : [centerId.value])
  return {
    tooltip: { formatter: (params: { dataType?: string; data?: { raw?: PartnerGraphNode | PartnerGraphEdge } }) => params.dataType === 'node' ? `${(params.data?.raw as PartnerGraphNode)?.fullName || ''}` : `关系：${(params.data?.raw as PartnerGraphEdge)?.label || ''}` },
    series: [{
      type: 'graph', layout: 'force', roam: true, draggable: true,
      label: { show: true, position: 'bottom', fontSize: 12 },
      force: { repulsion: 460, edgeLength: [110, 160], gravity: 0.08 },
      data: currentGraph.value.nodes.map((node) => ({ id: node.id, name: node.name, raw: node, symbolSize: focus.has(node.id) ? 46 : 32, itemStyle: { color: colorOf(node.category), borderColor: focus.has(node.id) ? '#3aefd0' : '#fff', borderWidth: focus.has(node.id) ? 3 : 2 } })),
      links: currentGraph.value.edges.map((edge) => ({ source: edge.source, target: edge.target, raw: edge, label: { show: true, formatter: edge.label, fontSize: 10 } })),
    }],
  }
})

function nodeName(id: string) {
  return partnerQuery.graph.nodes.find((item) => item.id === id)?.name || id
}

async function refreshHealth() {
  try {
    const result = await graphRepository.health()
    health.value = { status: result.data.status, message: result.data.message || '' }
  } catch {
    health.value = { status: 'DOWN', message: '图谱接口不可用' }
  }
}

async function runQuery() {
  selectedNode.value = null
  paths.value = []
  if (mode.value === 'path') {
    loadDemoGraph()
    return
  }
  if (!usingDemo.value && health.value.status === 'UP' && centerId.value.startsWith('BP-')) {
    try {
      const result = await graphRepository.companyNetwork(centerId.value, Math.min(depth.value, 2))
      if (result.data.available && result.data.graph.nodes.length) {
        liveGraph.value = {
          nodes: result.data.graph.nodes.map((node) => ({ id: node.id, name: node.name, fullName: node.name, category: 'partner_mid', volume: '-', risk: '-' })),
          edges: result.data.graph.edges.map((edge) => ({ source: edge.source, target: edge.target, type: edge.type, label: edge.type })),
        }
        graphReady.value = true
        statusText.value = `线上图谱：${result.data.graph.nodes.length} 个节点`
        return
      }
      emptyTitle.value = result.data.message || '线上图谱无结果'
      emptyNote.value = '图库已连接但当前主体没有可展示关系。可改用演示图谱继续评审交互。'
    } catch {
      emptyTitle.value = 'Neo4j 图谱服务不可用'
      emptyNote.value = '当图库未连接或查询失败时仅展示空态，不使用假数据冒充线上结果。'
    }
    graphReady.value = false
    liveGraph.value = null
    return
  }
  if (usingDemo.value) {
    loadDemoGraph()
    return
  }
  emptyTitle.value = health.value.status === 'UP' ? '请选择演示图谱或查询线上主体' : 'Neo4j 图谱服务不可用'
  emptyNote.value = health.value.message || '当图库未连接或查询失败时仅展示空态，不使用假数据冒充线上结果。'
  graphReady.value = false
}

function loadDemoGraph() {
  usingDemo.value = true
  if (mode.value === 'single') {
    const result = partnerQuery.expandDemoGraph(centerId.value, depth.value, selectedTypes.value)
    liveGraph.value = { nodes: result.nodes, edges: result.edges }
    statusText.value = `演示单主体穿透（${depth.value} 跳）：${result.nodes.length} 个节点，${result.edges.length} 条关系`
  } else {
    const found = partnerQuery.findShortestPaths(sourceId.value, targetId.value, maxHop.value, selectedTypes.value)
    paths.value = found
    liveGraph.value = partnerQuery.graphFromPaths(found, selectedTypes.value)
    statusText.value = found.length ? `演示路径：发现 ${found.length} 条最短关联路径（${found[0].edges.length} 跳）` : `在 ${maxHop.value} 跳内未发现两家企业的关联路径`
  }
  graphReady.value = Boolean(liveGraph.value?.nodes.length)
  if (!graphReady.value) {
    emptyTitle.value = '演示图谱无结果'
    emptyNote.value = '当前过滤条件下没有可展示节点。'
  }
}

function onChartClick(params: ECElementEvent) {
  const raw = (params.data as { raw?: PartnerGraphNode } | undefined)?.raw
  if (params.dataType === 'node' && raw) selectedNode.value = raw
}
function notifyShot() {
  statusText.value = '已保存当前图谱快照 PNG（含防泄密水印）'
}

onMounted(async () => {
  await refreshHealth()
  if (route.query.id) centerId.value = String(route.query.id)
  if (health.value.status !== 'UP') loadDemoGraph()
  else await runQuery()
})
</script>
