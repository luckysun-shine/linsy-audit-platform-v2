<template>
  <section class="ui-page ui-stack partner-page">
    <div v-if="!partner" class="ui-empty ui-card">未找到该合作商档案。<button type="button" @click="router.push('/supervision/partners')">返回查询库</button></div>
    <template v-else>
      <PartnerModuleNav />
      <div class="ui-toolbar">
        <button type="button" @click="router.push('/supervision/partners?tab=directory')">← 返回合作商库</button>
        <span class="partner-muted">爬虫快照：{{ partner.crawlTime }} · 规则重算：{{ partnerQuery.summary.ruleLastRun }}</span>
      </div>
      <PartnerDemoNotice />

      <article class="ui-card partner-hero-card">
        <div class="partner-identity">
          <b class="partner-score partner-score-hero" :class="riskTone(partner.riskLevel)">{{ partner.riskScore }}<small>风险评分</small></b>
          <div>
            <div class="partner-chip-row">
              <h1>{{ partner.name }}</h1>
              <span class="ui-status" :class="`ui-status--${riskTone(partner.riskLevel)}`">{{ partner.riskLevel }}</span>
              <span class="ui-status" :class="partner.icStatus.includes('吊销') ? 'ui-status--danger' : 'ui-status--success'">{{ partner.icStatus }}</span>
              <span class="ui-status ui-status--info">{{ partner.coopStatus }}</span>
              <button v-if="partner.clusterName" type="button" @click="router.push(`/supervision/partners/clusters?id=${partner.clusterId}`)">{{ partner.clusterName }}</button>
              <span v-if="partner.listTags.includes('关注列表')" class="ui-status ui-status--warning">关注中</span>
              <span v-if="partner.listTags.includes('黑名单')" class="ui-status ui-status--danger">黑名单</span>
              <span v-if="partner.listTags.includes('白名单')" class="ui-status ui-status--success">豁免白名单</span>
            </div>
            <p class="partner-muted">信用代码 {{ partner.creditCode }} · {{ partner.id }} · {{ partner.department }} · {{ partner.category }} · 准入 {{ partner.onboardDate }} · 成立 {{ partner.established }}</p>
          </div>
        </div>
        <div class="partner-hero-actions">
          <button type="button" @click="toggle('关注列表')">{{ partner.listTags.includes('关注列表') ? '取消关注' : '加入关注' }}</button>
          <button class="danger" type="button" @click="toggle('黑名单')">{{ partner.listTags.includes('黑名单') ? '移出黑名单' : '申请拉黑' }}</button>
          <button type="button" @click="toggle('白名单')">{{ partner.listTags.includes('白名单') ? '移出白名单' : '加入白名单' }}</button>
          <button type="button" @click="router.push(`/supervision/partners/relation-graph?id=${partner.id}`)">全屏图谱</button>
          <button class="primary" type="button" @click="notify('已触发该合作商单家规则重算预览，演示数据未落库')">重新评估</button>
        </div>
      </article>

      <nav class="partner-tabs partner-portrait-nav">
        <button v-for="item in sections" :key="item.id" :class="{ active: activeSection === item.id }" type="button" @click="jump(item.id)">{{ item.label }}</button>
      </nav>

      <section id="sec-overview" class="ui-stack">
        <article class="ui-card partner-card">
          <p class="ui-eyebrow">PORTRAIT SUMMARY</p>
          <h2 class="ui-section-title">画像结论</h2>
          <p>{{ summaryText }}</p>
        </article>
        <div class="partner-dim-grid">
          <article v-for="item in verdicts" :key="item.key" class="ui-card partner-card partner-dim-card">
            <div class="ui-toolbar"><span class="partner-muted">{{ item.key }}</span><strong :class="`tone-${item.tone}`">{{ item.status }}</strong></div>
            <div class="partner-bar"><i :style="{ width: `${Math.max(8, item.score)}%`, background: item.tone === 'high' ? '#d44953' : item.tone === 'mid' ? '#c87b16' : '#0f8a74' }"></i></div>
            <small v-for="fact in item.facts" :key="fact" class="partner-muted">{{ fact }}</small>
          </article>
        </div>
        <div class="partner-stat-grid">
          <article class="ui-card partner-card partner-stat-card"><small class="partner-muted">近12月体量</small><strong>{{ formatWan(partner.volume12m) }}</strong><div class="partner-muted">累计 {{ formatWan(partner.volumeTotal) }}</div></article>
          <article class="ui-card partner-card partner-stat-card"><small class="partner-muted">法定代表人</small><a href="#" @click.prevent="openPerson(partner.legalPerson, partner.personKey)"><strong>{{ partner.legalPerson }}</strong></a><div class="partner-muted">反查名下企业 →</div></article>
          <article class="ui-card partner-card partner-stat-card">
            <div class="ui-toolbar"><small class="partner-muted">联系电话</small><button type="button" @click="showPhone = !showPhone">{{ showPhone ? '隐藏' : '显示' }}</button></div>
            <strong>{{ showPhone ? partner.phoneFull : partner.phoneMasked }}</strong>
            <div class="partner-muted">对接人 {{ partner.contact }}</div>
          </article>
          <article class="ui-card partner-card partner-stat-card">
            <div class="ui-toolbar"><small class="partner-muted">收款账号</small><button type="button" @click="showBank = !showBank">{{ showBank ? '隐藏' : '显示' }}</button></div>
            <strong>{{ showBank ? partner.bankAccountFull : partner.bankAccountMasked }}</strong>
            <div class="partner-muted">{{ partner.bankName }}</div>
          </article>
          <article class="ui-card partner-card partner-stat-card"><small class="partner-muted">命中规则</small><strong>{{ partner.hitRules.length }}</strong><div class="partner-muted">{{ partner.hitRules.join(' / ') || '无' }}</div></article>
          <article class="ui-card partner-card partner-stat-card"><small class="partner-muted">关联合伙商</small><strong>{{ relatedPartners.length }}</strong><div class="partner-muted">{{ partner.clusterName || '未归属高置信团伙' }}</div></article>
        </div>
      </section>

      <section id="sec-risk" class="partner-risk-grid">
        <article class="ui-card partner-card">
          <h2 class="ui-section-title">五维风险雷达</h2>
          <p class="partner-muted">关联、实力、变更、体量、资质，对比同类合作商基线</p>
          <div class="partner-chart-fill" style="--chart-min: 280px"><AppEChart :option="radarOption" height="100%" /></div>
        </article>
        <article class="ui-card partner-card">
          <div class="ui-toolbar">
            <div>
              <h2 class="ui-section-title">风险证据与建议核查</h2>
              <p class="partner-muted">先看证据，再按建议清单核验</p>
            </div>
            <button type="button" @click="router.push(`/supervision/partners/relation-graph?id=${partner.id}`)">查看关系图谱 →</button>
          </div>
          <div v-if="!partner.evidence.length" class="ui-empty">当前未命中异常监测规则</div>
          <article v-for="item in partner.evidence" :key="item.rule" class="partner-evidence" :class="{ 'is-high': item.level === '高' }">
            <div class="partner-chip-row"><span class="partner-tag">{{ item.rule }}</span><strong>{{ item.title }}</strong><span class="ui-status" :class="`ui-status--${riskTone(item.level)}`">{{ item.level }}</span></div>
            <p>{{ item.detail }}</p>
          </article>
          <div class="partner-muted" style="margin-top:12px;font-weight:650;color:var(--color-text)">建议核查清单</div>
          <ol class="partner-check-list"><li v-for="item in checks" :key="item">{{ item }}</li></ol>
        </article>
      </section>

      <section id="sec-entity" class="partner-split">
        <article class="ui-card partner-card">
          <h2 class="ui-section-title">工商主体信息</h2>
          <div class="partner-stat-grid" style="grid-template-columns:1fr 1fr">
            <div><small class="partner-muted">成立日期</small><div>{{ partner.established }}</div></div>
            <div><small class="partner-muted">注册 / 实缴资本</small><div>{{ partner.regCapital.replace('人民币','') }} / {{ partner.paidCapital.replace('人民币','') }}</div></div>
            <div><small class="partner-muted">参保人数</small><div>{{ partner.insuredCount }} 人</div></div>
            <div><small class="partner-muted">合作邮箱</small><div>{{ partner.email }}</div></div>
          </div>
          <p>注册地址：{{ partner.address }}</p>
          <p class="partner-muted">登记经营范围</p>
          <p>{{ partner.businessScope }}</p>
          <p class="partner-muted">实际合作品类</p>
          <div class="partner-chip-row">
            <span v-for="item in partner.actualCategories" :key="item" class="ui-status" :class="partner.scopeMismatch.includes(item) ? 'ui-status--danger' : 'ui-status--success'">{{ partner.scopeMismatch.includes(item) ? `超范围嫌疑 · ${item}` : item }}</span>
          </div>
        </article>
        <article class="ui-card partner-card">
          <h2 class="ui-section-title">股东结构</h2>
          <table class="partner-table">
            <thead><tr><th>股东</th><th>类型</th><th>持股</th><th>认缴</th></tr></thead>
            <tbody>
              <tr v-for="item in partner.shareholders" :key="item.name">
                <td><a v-if="item.personKey" href="#" @click.prevent="openPerson(item.name, item.personKey)">{{ item.name }}</a><span v-else>{{ item.name }}</span></td>
                <td>{{ item.type }}</td><td>{{ item.ratio }}</td><td>{{ item.amount }}</td>
              </tr>
            </tbody>
          </table>
          <h2 class="ui-section-title" style="margin-top:16px">关键人员</h2>
          <button v-for="item in partner.keyPersons" :key="item.personKey" class="ui-card partner-shortcut" type="button" style="width:100%;margin-top:8px" @click="openPerson(item.name, item.personKey)">
            <i>{{ item.name.slice(0,1) }}</i>
            <span><strong>{{ item.name }} {{ item.personKey }}</strong><small>{{ item.role }}</small></span>
            <b>反查 →</b>
          </button>
        </article>
      </section>

      <section id="sec-biz" class="ui-card partner-card">
        <div class="ui-toolbar">
          <div>
            <h2 class="ui-section-title">业务与合作体量</h2>
            <p class="partner-muted">累计 {{ formatWan(partner.volumeTotal) }} · 近12月 {{ partner.orderCount12m }} 笔 · 品类占比 {{ partner.categoryShare }} · {{ volumeTrend.label }}</p>
          </div>
          <button v-if="cluster" type="button" @click="router.push(`/supervision/partners/clusters?id=${cluster.id}`)">团伙「{{ cluster.name }}」合并体量 {{ formatWan(cluster.combinedVolumeWan) }}</button>
        </div>
        <AppEChart :option="volumeOption" height="280px" />
      </section>

      <section id="sec-rel" class="partner-rel-grid">
        <article class="ui-card partner-card">
          <div class="ui-toolbar">
            <div>
              <h2 class="ui-section-title">局部关联网络（2 跳）</h2>
              <p class="partner-muted">当前可见 {{ neighborhood.nodes.length }} 个节点 / {{ neighborhood.edges.length }} 条关系</p>
            </div>
            <button type="button" @click="router.push(`/supervision/partners/relation-graph?id=${partner.id}`)">全屏穿透 →</button>
          </div>
          <div v-if="neighborhood.nodes.length" class="partner-chart-fill" style="--chart-min: 340px"><AppEChart :option="miniGraphOption" height="100%" /></div>
          <div v-else class="ui-empty">示例图谱中暂无该主体的多跳关系</div>
        </article>
        <article class="ui-card partner-card">
          <h2 class="ui-section-title">关联合伙商</h2>
          <button v-for="item in relatedPartners" :key="item.id" class="partner-related" type="button" @click="router.push(`/supervision/partners/${item.id}`)">
            <span>
              <span class="partner-related-main"><b class="partner-score" :class="riskTone(item.riskLevel)">{{ item.riskScore }}</b><strong>{{ item.name }}</strong></span>
              <small>{{ item.department }} · {{ item.icStatus }}{{ item.clusterName ? ` · ${item.clusterName}` : '' }}</small>
            </span>
            <em><strong>{{ formatWan(item.volume12m) }}</strong><b class="partner-link">查看画像 →</b></em>
          </button>
          <div v-if="!relatedPartners.length" class="ui-empty">暂无直接关联合伙商</div>
          <div v-if="cluster" class="ui-card partner-card" style="margin-top:12px;background:var(--color-purple-soft)">
            <strong>{{ cluster.name }}</strong>
            <p>{{ cluster.suspicion }}</p>
            <div class="partner-chip-row"><span v-for="link in cluster.keyLinks" :key="link" class="partner-tag">{{ link }}</span></div>
          </div>
        </article>
      </section>

      <section id="sec-dyn" class="partner-split">
        <article class="ui-card partner-card">
          <h2 class="ui-section-title">工商变更时间轴</h2>
          <p class="partner-muted">敏感节点会单独标注</p>
          <div v-if="partner.changes.length" class="partner-timeline">
            <div v-for="item in partner.changes" :key="item.date + item.item" :class="{ 'is-sensitive': item.sensitive }">
              <div class="partner-chip-row"><span class="partner-muted">{{ item.date }}</span><strong>{{ item.item }}</strong><span v-if="item.sensitive" class="ui-status ui-status--danger">敏感</span></div>
              <p><span class="before">{{ item.before }}</span> → {{ item.after }}</p>
              <p v-if="item.note" class="note">{{ item.note }}</p>
            </div>
          </div>
          <div v-else class="ui-empty">近 2 年无关键工商变更</div>
        </article>
        <article class="ui-card partner-card">
          <h2 class="ui-section-title">查询与操作记录</h2>
          <article v-for="item in partner.logs" :key="item.time + item.action" class="ui-card partner-card" style="margin-top:8px">
            <div class="ui-toolbar"><strong>{{ item.action }}</strong><span class="partner-muted">{{ item.time }}</span></div>
            <p>{{ item.detail }}</p>
            <small class="partner-muted">{{ item.user }}</small>
          </article>
          <div v-if="!partner.logs.length" class="ui-empty">暂无查询或操作记录</div>
        </article>
      </section>
    </template>
    <div v-if="toast" class="partner-notice">{{ toast }}</div>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import type { EChartsCoreOption } from 'echarts/core'
import AppEChart from '@/components/charts/AppEChart.vue'
import PartnerDemoNotice from './PartnerDemoNotice.vue'
import PartnerModuleNav from './PartnerModuleNav.vue'
import { formatWan, partnerQuery, riskTone, type ListTag, type PartnerRecord } from '@/api/partnerQuery'
import './partner.css'

const route = useRoute()
const router = useRouter()
const tick = ref(0)
const showPhone = ref(false)
const showBank = ref(false)
const activeSection = ref('sec-overview')
const toast = ref('')
let timer: number | undefined
const sections = [
  { id: 'sec-overview', label: '画像总览' },
  { id: 'sec-risk', label: '风险画像' },
  { id: 'sec-entity', label: '主体与人员' },
  { id: 'sec-biz', label: '业务体量' },
  { id: 'sec-rel', label: '关联网络' },
  { id: 'sec-dyn', label: '动态记录' },
]
const radarLabels = ['关联风险', '实力匹配', '变更异常', '体量异动', '资质状态']

const partner = computed(() => {
  tick.value
  return partnerQuery.getPartner(String(route.params.id || ''))
})
const cluster = computed(() => partner.value?.clusterId ? partnerQuery.getCluster(partner.value.clusterId) : null)
const neighborhood = computed(() => partner.value ? partnerQuery.neighborhood(partner.value.id, 2) : { nodes: [], edges: [], focusIds: [] })
const relatedPartners = computed(() => neighborhood.value.nodes
  .filter((node) => node.id !== partner.value?.id && node.id.startsWith('BP-'))
  .map((node) => partnerQuery.getPartner(node.id))
  .filter((item): item is PartnerRecord => Boolean(item)))

const REVIEW_TODAY = new Date('2026-12-21')
function yearsSince(dateStr: string) {
  return Math.max(0, (REVIEW_TODAY.getTime() - new Date(dateStr).getTime()) / (365.25 * 24 * 3600 * 1000))
}
function fmtYears(value: number) { return value < 1 ? `${Math.round(value * 12)} 个月` : `${value.toFixed(1)} 年` }
function parseWan(text: string) { const match = String(text || '').match(/[\d.]+/); return match ? Number(match[0]) : 0 }

const volumeTrend = computed(() => {
  const monthly = partner.value?.monthlyVolume || []
  if (monthly.length < 6) return { label: '数据不足' }
  const recent = monthly.slice(-3).reduce((sum, item) => sum + item, 0)
  const prev = monthly.slice(-6, -3).reduce((sum, item) => sum + item, 0)
  const delta = prev ? ((recent - prev) / prev) * 100 : 0
  if (delta >= 40) return { label: `近3月较上期上升 ${delta.toFixed(0)}%` }
  if (delta <= -40) return { label: `近3月较上期下降 ${Math.abs(delta).toFixed(0)}%` }
  return { label: `近3月波动 ${delta >= 0 ? '+' : ''}${delta.toFixed(0)}%` }
})

const verdicts = computed(() => {
  const item = partner.value
  if (!item) return []
  const paid = parseWan(item.paidCapital)
  const strengthGap = (paid < 10 || item.insuredCount <= 1) && item.volume12m >= 100
  const sensitiveChanges = item.changes.filter((change) => change.sensitive).length
  return [
    { key: '主体资质', score: item.radar[4], status: item.icStatus.includes('吊销') ? '异常' : item.insuredCount <= 1 ? '关注' : '正常', tone: item.icStatus.includes('吊销') ? 'high' : item.insuredCount <= 1 ? 'mid' : 'low', facts: [`工商状态 ${item.icStatus}`, `成立 ${fmtYears(yearsSince(item.established))}`, `实缴 ${item.paidCapital.replace('人民币','')} / 参保 ${item.insuredCount} 人`] },
    { key: '合作体量', score: Math.min(100, Math.round(item.volume12m / 30)), status: item.volume12m >= 500 ? '高体量' : item.volume12m >= 150 ? '中体量' : item.volume12m > 0 ? '低体量' : '已停采', tone: item.volume12m >= 500 && item.riskScore >= 80 ? 'high' : item.volume12m >= 500 ? 'mid' : 'low', facts: [`近12月 ${formatWan(item.volume12m)}`, `${item.orderCount12m} 笔订单`, `品类占比 ${item.categoryShare}`] },
    { key: '实力匹配', score: item.radar[1], status: strengthGap ? '倒挂' : '匹配', tone: strengthGap ? 'high' : 'low', facts: [`注册资本 ${item.regCapital.replace('人民币','')}`, `实缴 ${item.paidCapital.replace('人民币','')}`, strengthGap ? '实力与承接体量明显不匹配' : '未见明显实力倒挂'] },
    { key: '人员结构', score: Math.min(100, item.shareholders.length * 20 + item.keyPersons.length * 10), status: item.shareholders.length <= 1 ? '高度集中' : '结构清晰', tone: item.shareholders.length <= 1 ? 'mid' : 'low', facts: [`法人 ${item.legalPerson}`, `${item.shareholders.length} 名股东`, `${item.keyPersons.length} 名关键人员`] },
    { key: '关联网络', score: item.radar[0], status: item.clusterName || (relatedPartners.value.length ? `${relatedPartners.value.length} 家关联` : '暂无强关联'), tone: item.clusterName || relatedPartners.value.length >= 2 ? 'high' : relatedPartners.value.length ? 'mid' : 'low', facts: [item.clusterName ? `所属 ${item.clusterName}` : '未归属高置信团伙', `直接/间接关联合伙商 ${relatedPartners.value.length} 家`, `命中关联规则 ${item.hitRules.filter((rule) => ['R02','R03','R06','R10'].includes(rule)).length} 条`] },
    { key: '变更与动态', score: item.radar[2], status: sensitiveChanges ? '敏感变更' : item.changes.length >= 3 ? '变更偏多' : item.changes.length ? '有变更' : '稳定', tone: sensitiveChanges ? 'high' : item.changes.length >= 3 ? 'mid' : 'low', facts: [`近期待核变更 ${item.changes.length} 次`, `敏感节点 ${sensitiveChanges} 次`, volumeTrend.value.label] },
  ]
})

const summaryText = computed(() => {
  const item = partner.value
  if (!item) return ''
  const paid = parseWan(item.paidCapital)
  const strengthGap = (paid < 10 || item.insuredCount <= 1) && item.volume12m >= 100
  const bits = [
    `${item.short}成立 ${fmtYears(yearsSince(item.established))}，${item.onboardDate} 准入，合作约 ${fmtYears(yearsSince(item.onboardDate))}，当前状态「${item.coopStatus}」。`,
    `近 12 月合作 ${formatWan(item.volume12m)}（${item.orderCount12m} 笔），占「${item.category}」品类 ${item.categoryShare}。`,
    strengthGap ? `实缴 ${item.paidCapital.replace('人民币','')}、参保 ${item.insuredCount} 人，与承接体量存在倒挂。` : `实缴 ${item.paidCapital.replace('人民币','')}、参保 ${item.insuredCount} 人，实力与体量基本匹配。`,
    item.clusterName ? `归属「${item.clusterName}」，关联合伙商 ${relatedPartners.value.length} 家。` : relatedPartners.value.length ? `图谱识别到 ${relatedPartners.value.length} 家关联合伙商。` : '当前未识别到高置信关联团伙。',
    item.hitRules.length ? `命中 ${item.hitRules.join(' / ')}，风险评分 ${item.riskScore}（${item.riskLevel}）。` : `当前未命中异常规则，风险评分 ${item.riskScore}（${item.riskLevel}）。`,
  ]
  return bits.join('')
})

const checks = computed(() => {
  if (!partner.value?.evidence.length) return ['核对合作状态、收款账户与工商主体是否一致', '抽查近 12 个月合同与付款回单', '确认经营范围与实际合作品类匹配']
  return partner.value.evidence.map((item) => `核验「${item.title}」：${item.detail}`)
})

const radarOption = computed<EChartsCoreOption>(() => ({
  legend: { bottom: 0 },
  radar: { radius: '62%', center: ['50%', '46%'], indicator: radarLabels.map((name) => ({ name, max: 100 })) },
  series: [{ type: 'radar', data: [
    { value: partner.value?.radar || [], name: partner.value?.short || '当前合作商', itemStyle: { color: '#d44953' }, areaStyle: { color: 'rgba(212,73,83,0.18)' } },
    { value: [28, 34, 30, 38, 20], name: '同类基线', itemStyle: { color: '#00586d' }, lineStyle: { type: 'dashed' }, areaStyle: { color: 'rgba(0,88,109,0.06)' } },
  ] }],
}))
const volumeOption = computed<EChartsCoreOption>(() => ({
  tooltip: { trigger: 'axis' },
  xAxis: { type: 'category', data: ['1月','2月','3月','4月','5月','6月','7月','8月','9月','10月','11月','12月'] },
  yAxis: { type: 'value', name: '万元' },
  series: [{ type: 'bar', data: partner.value?.monthlyVolume || [], itemStyle: { color: '#00586d' } }],
}))
const miniGraphOption = computed<EChartsCoreOption>(() => graphOption(neighborhood.value.nodes, neighborhood.value.edges, partner.value ? [partner.value.id] : []))

function graphOption(nodes: typeof neighborhood.value.nodes, edges: typeof neighborhood.value.edges, focusIds: string[]): EChartsCoreOption {
  const colorOf = (category: string) => ({ partner_high: '#d44953', partner_mid: '#c87b16', blacklist: '#102a30', external: '#64748b', person: '#6b5ed1', bank: '#e11d48', phone: '#2d74c4', address: '#0284c7' }[category] || '#00586d')
  return {
    series: [{
      type: 'graph', layout: 'circular', roam: true, draggable: true,
      circular: { rotateLabel: false },
      label: { show: true, position: 'bottom', fontSize: 12 },
      edgeSymbol: ['none', 'arrow'],
      edgeSymbolSize: [0, 7],
      lineStyle: { curveness: 0.18 },
      data: nodes.map((node) => ({ id: node.id, name: node.name, symbolSize: focusIds.includes(node.id) ? 42 : 28, itemStyle: { color: colorOf(node.category), borderColor: '#fff', borderWidth: 2 } })),
      links: edges.map((edge) => ({
        source: edge.source, target: edge.target,
        label: { show: true, formatter: edge.label, fontSize: 10 },
        lineStyle: { color: edge.type === 'BANK' ? '#d44953' : edge.type === 'PHONE' || edge.type === 'ADDR' ? '#92a7ad' : '#00586d', width: edge.type === 'BANK' ? 2.5 : 1.5, type: edge.type === 'PHONE' || edge.type === 'ADDR' ? 'dashed' : 'solid' },
      })),
    }],
  }
}

function notify(message: string) {
  toast.value = message
  window.clearTimeout(timer)
  timer = window.setTimeout(() => { toast.value = '' }, 2400)
}
function toggle(tag: ListTag) {
  if (!partner.value) return
  partnerQuery.toggleTag(partner.value.id, tag)
  tick.value += 1
  notify(`已更新「${tag}」演示状态，未写入数据库`)
}
function openPerson(name: string, key: string) {
  router.push({ path: '/supervision/partners/person-search', query: { q: name, key } })
}
function jump(id: string) {
  activeSection.value = id
  document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}
watch(() => route.params.id, () => { showPhone.value = false; showBank.value = false })
</script>
