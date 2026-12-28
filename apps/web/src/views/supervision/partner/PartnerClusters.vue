<template>
  <section class="ui-page ui-stack partner-page">
    <PartnerModuleNav />
    <header class="page-hero">
      <div>
        <p class="ui-eyebrow">RELATED CLUSTERS</p>
        <h1>关联团伙聚类（XX 系）</h1>
        <span>自动将存在强关联或多重弱关联的合作商聚类，汇总「系」级合并合作体量，防范马甲拆单与围标陪标。</span>
      </div>
      <button type="button" @click="notify('已重新运行离线团伙聚类预览，演示数据未落库')">重算团伙</button>
    </header>
    <PartnerDemoNotice />
    <section class="partner-stat-grid" style="grid-template-columns:repeat(3,1fr)">
      <article class="ui-card partner-card"><small>识别团伙总数 / 高风险</small><strong>{{ summary.totalClusters }} / {{ summary.highRiskClusters }} 个高危</strong></article>
      <article class="ui-card partner-card"><small>高危团伙合并体量（近12月）</small><strong>{{ formatWan(highRiskVolume) }}</strong></article>
      <article class="ui-card partner-card"><small>已自动降噪过滤</small><strong>120 家企业免误聚</strong></article>
    </section>
    <section class="partner-cluster-grid">
      <button v-for="item in clusters" :key="item.id" class="ui-card partner-card" type="button" style="text-align:left" @click="openCluster(item.id)">
        <div class="ui-toolbar">
          <div>
            <div class="partner-chip-row"><h2>{{ item.name }}</h2><span class="ui-status" :class="`ui-status--${riskTone(item.riskLevel)}`">{{ item.riskLevel }}</span><span class="partner-tag">{{ item.id }}</span></div>
            <p class="partner-muted">核心关联人：{{ item.corePerson }} · 涉及部门：{{ item.departments.join(' / ') }}</p>
          </div>
          <div style="text-align:right"><small class="partner-muted">合并近12月体量</small><strong style="display:block;color:var(--color-danger);font-size:20px">{{ formatWan(item.combinedVolumeWan) }}</strong></div>
        </div>
        <p>{{ item.suspicion }}</p>
        <div class="partner-chip-row"><span v-for="link in item.keyLinks" :key="link" class="partner-tag">{{ link }}</span></div>
        <div class="ui-toolbar" style="margin-top:12px;padding-top:12px;border-top:1px solid var(--color-border)">
          <span class="partner-muted">成员数：{{ item.memberCount }} 家 · 品类：{{ item.categories.join('、') }}</span>
          <span>查看成员与拓扑 →</span>
        </div>
      </button>
    </section>
    <el-drawer v-model="drawerOpen" size="520px">
      <template #header>
        <div v-if="active">
          <strong>{{ active.name }}</strong>
          <p class="partner-muted">合并体量 {{ formatWan(active.combinedVolumeWan) }} · {{ active.memberCount }} 家成员</p>
        </div>
      </template>
      <div v-if="active" class="ui-stack">
        <article class="ui-card partner-card"><strong>团伙研判摘要</strong><p>{{ active.suspicion }}</p></article>
        <div class="partner-chip-row"><span v-for="link in active.keyLinks" :key="link" class="ui-status ui-status--info">{{ link }}</span></div>
        <article v-for="item in members" :key="item.id" class="ui-card partner-card">
          <div class="ui-toolbar">
            <div><b class="partner-score" :class="riskTone(item.riskLevel)">{{ item.riskScore }}</b> <a href="#" @click.prevent="router.push(`/supervision/partners/${item.id}`)">{{ item.name }}</a></div>
            <strong>{{ formatWan(item.volume12m) }}</strong>
          </div>
          <p class="partner-muted">{{ item.department }} · {{ item.category }} · 法人:{{ item.legalPerson }} · {{ item.icStatus }}</p>
        </article>
        <button class="primary" type="button" @click="router.push(`/supervision/partners/relation-graph?id=${members[0]?.id || 'BP-001'}`)">在关系图谱中查看拓扑</button>
        <button type="button" @click="router.push('/system/partner-risk')">如确认系园区共享地址误聚，请到规则页添加去噪白名单</button>
      </div>
    </el-drawer>
    <div v-if="toast" class="partner-notice">{{ toast }}</div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import PartnerDemoNotice from './PartnerDemoNotice.vue'
import PartnerModuleNav from './PartnerModuleNav.vue'
import { formatWan, partnerQuery, riskTone, type PartnerRecord } from '@/api/partnerQuery'
import './partner.css'

const route = useRoute()
const router = useRouter()
const summary = partnerQuery.summary
const clusters = [...partnerQuery.clusters].sort((a, b) => b.combinedVolumeWan - a.combinedVolumeWan)
const highRiskVolume = clusters.filter((item) => item.riskLevel === '高风险').reduce((sum, item) => sum + item.combinedVolumeWan, 0)
const drawerOpen = ref(false)
const activeId = ref('')
const toast = ref('')
let timer: number | undefined
const active = computed(() => partnerQuery.getCluster(activeId.value))
const members = computed(() => (active.value?.members || []).map((id) => partnerQuery.getPartner(id)).filter((item): item is PartnerRecord => Boolean(item)))

function openCluster(id: string) {
  activeId.value = id
  drawerOpen.value = true
}
function notify(message: string) {
  toast.value = message
  window.clearTimeout(timer)
  timer = window.setTimeout(() => { toast.value = '' }, 2400)
}
onMounted(() => {
  if (route.query.id) openCluster(String(route.query.id))
})
</script>
