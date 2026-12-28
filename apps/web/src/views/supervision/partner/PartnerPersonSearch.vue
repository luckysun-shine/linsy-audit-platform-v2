<template>
  <section class="ui-page ui-stack partner-page">
    <PartnerModuleNav />
    <header class="page-hero">
      <div>
        <p class="ui-eyebrow">PERSON REVERSE SEARCH</p>
        <h1>自然人关联反查（含同名消歧）</h1>
        <span>输入姓名或手机号，按人物唯一 ID 与地域/行业/特征消歧，严禁仅凭姓名相同错误合并为同一人。</span>
      </div>
    </header>
    <PartnerDemoNotice />
    <section class="ui-card partner-card">
      <div class="partner-filter-bar">
        <el-input v-model="keyword" clearable placeholder="输入自然人姓名（如：张伟、周明远、吴晓梅）或手机号尾号..." style="flex:1;min-width:260px" @keyup.enter="runSearch(true)" />
        <button class="primary" type="button" @click="runSearch(true)">开始反查</button>
      </div>
      <div class="partner-chip-row">
        <span class="partner-muted">快捷演示：</span>
        <button type="button" @click="quick('张伟')">张伟（3位同名已消歧）</button>
        <button type="button" @click="quick('周明远')">周明远（3家合作商·1250万）</button>
        <button type="button" @click="quick('吴晓梅')">吴晓梅（涉黑名单）</button>
        <button type="button" @click="quick('')">查看全部样本</button>
      </div>
    </section>
    <section class="partner-person-layout">
      <article class="ui-card partner-card">
        <div class="ui-toolbar"><h2 class="ui-section-title">消歧后候选自然人</h2><span>{{ results.length }} 位</span></div>
        <div v-if="keyword.trim() === '张伟'" class="partner-notice">共检索到 3 位同名「张伟」，系统已依据人物唯一 ID 与地域/手机号消歧，未做错误合并。</div>
        <button v-for="item in results" :key="item.personKey" class="partner-person-card" type="button" :class="{ 'is-on': item.personKey === selectedKey }" @click="selectedKey = item.personKey">
          <div class="ui-toolbar">
            <span style="display:flex;gap:10px;align-items:center">
              <b class="partner-avatar">{{ item.name.slice(0, 1) }}</b>
              <span><strong>{{ item.name }}</strong> <span class="partner-muted">{{ item.personKey }}</span><div class="partner-muted">{{ item.phoneMasked }}</div></span>
            </span>
            <span class="ui-status" :class="`ui-status--${riskTone(item.riskLevel)}`">{{ item.riskLevel }}</span>
          </div>
          <p>{{ item.disambigHint }}</p>
          <p>合作商 {{ item.partnerCount }} 家 · 外部 {{ item.externalCount }} 家 · 合计 {{ formatWan(item.totalVolumeWan) }}</p>
        </button>
        <div v-if="!results.length" class="ui-empty">未匹配到自然人</div>
      </article>
      <article class="ui-card partner-card">
        <div v-if="!selected" class="ui-empty">请在左侧选择一位候选自然人查看其任职、持股及合计合作体量</div>
        <template v-else>
          <div class="ui-toolbar">
            <div>
              <h2>{{ selected.name }} <span class="partner-tag">{{ selected.personKey }}</span></h2>
              <p class="partner-muted">{{ selected.disambigHint }} · 手机：{{ selected.phoneMasked }}</p>
            </div>
            <button class="primary" type="button" @click="router.push(`/supervision/partners/relation-graph?id=${selected.personKey}`)">查看以TA为中心的关系网</button>
          </div>
          <div class="partner-stat-grid" style="grid-template-columns:repeat(3,1fr)">
            <article class="ui-card partner-card"><small class="partner-muted">关联在合作商</small><strong style="color:var(--linsy-immersive)">{{ selected.partnerCount }} 家</strong></article>
            <article class="ui-card partner-card"><small class="partner-muted">关联非合作企业</small><strong>{{ selected.externalCount }} 家</strong></article>
            <article class="ui-card partner-card" style="background:#fff8f8;border-color:#f5c8cc"><small style="color:var(--color-danger)">名下合计近12月体量</small><strong style="color:var(--color-danger)">{{ formatWan(selected.totalVolumeWan) }}</strong></article>
          </div>
          <h3>名下任职与持股企业明细</h3>
          <table class="partner-table">
            <thead><tr><th>企业名称</th><th>属性</th><th>职务 / 持股比例</th><th>归口部门</th><th>近12月体量</th><th>工商状态</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="item in selected.relations" :key="item.companyId">
                <td>{{ item.companyName }}</td>
                <td>{{ item.isPartner ? '合作商' : '外部企业' }}</td>
                <td>{{ item.role }}</td>
                <td>{{ item.dept }}</td>
                <td>{{ item.isPartner ? formatWan(item.volumeWan) : '-' }}</td>
                <td>{{ item.status }}</td>
                <td><button v-if="item.isPartner" type="button" @click="router.push(`/supervision/partners/${item.companyId}`)">档案</button><span v-else class="partner-muted">仅工商库</span></td>
              </tr>
            </tbody>
          </table>
        </template>
      </article>
    </section>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import PartnerDemoNotice from './PartnerDemoNotice.vue'
import PartnerModuleNav from './PartnerModuleNav.vue'
import { formatWan, partnerQuery, riskTone } from '@/api/partnerQuery'
import './partner.css'

const route = useRoute()
const router = useRouter()
const keyword = ref(String(route.query.q || ''))
const selectedKey = ref(String(route.query.key || 'P-2001'))
const results = ref(partnerQuery.searchPersons(keyword.value))
const selected = computed(() => results.value.find((item) => item.personKey === selectedKey.value) || partnerQuery.getPerson(selectedKey.value))

function runSearch(selectFirst = false) {
  results.value = partnerQuery.searchPersons(keyword.value)
  if (selectFirst && results.value.length) selectedKey.value = results.value[0].personKey
  if (results.value.length && !results.value.some((item) => item.personKey === selectedKey.value)) selectedKey.value = results.value[0].personKey
}
function quick(value: string) {
  keyword.value = value
  runSearch(true)
}
onMounted(() => runSearch())
</script>
