<template>
  <section class="ui-page ui-stack partner-page">
    <PartnerModuleNav />
    <header class="page-hero">
      <div>
        <p class="ui-eyebrow">PARTNER LISTS</p>
        <h1>合作商名单管理</h1>
        <span>统一管理关注列表（灰名单）、黑名单（禁入与风险传导）及规则豁免白名单；档案页操作会同步到本页演示状态。</span>
      </div>
    </header>
    <PartnerDemoNotice />
    <div class="partner-tabs">
      <button v-for="item in tabs" :key="item.key" :class="{ active: current === item.key }" type="button" @click="switchTab(item.key)">{{ item.label }} {{ countOf(item.key) }}</button>
    </div>
    <section class="ui-card">
      <div class="partner-table-wrap">
      <table class="partner-table">
        <thead><tr><th>评分</th><th>合作商名称</th><th>归口部门 / 品类</th><th>近12月体量</th><th>工商状态</th><th>名单说明</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-if="!rows.length"><td colspan="7" class="ui-empty">当前「{{ current }}」暂无合作商，可在任意合作商 360° 档案页一键添加</td></tr>
          <tr v-for="item in rows" :key="item.id" class="is-clickable" @click="router.push(`/supervision/partners/${item.id}`)">
            <td><b class="partner-score" :class="riskTone(item.riskLevel)">{{ item.riskScore }}</b></td>
            <td><a href="#" @click.prevent.stop="router.push(`/supervision/partners/${item.id}`)">{{ item.name }}</a><div class="partner-muted">{{ item.creditCode }}</div></td>
            <td>{{ item.department }}<div class="partner-muted">{{ item.category }}</div></td>
            <td>{{ formatWan(item.volume12m) }}</td>
            <td>{{ item.icStatus }}</td>
            <td>{{ activeTab.desc }}</td>
            <td>
              <div class="partner-row-actions">
                <button type="button" @click.stop="router.push(`/supervision/partners/${item.id}`)">档案</button>
                <button class="danger" type="button" @click.stop="remove(item.id)">移出</button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
      </div>
    </section>
    <div v-if="toast" class="partner-notice">{{ toast }}</div>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import PartnerDemoNotice from './PartnerDemoNotice.vue'
import PartnerModuleNav from './PartnerModuleNav.vue'
import { formatWan, partnerQuery, riskTone, type ListTag } from '@/api/partnerQuery'
import './partner.css'

const props = defineProps<{ tab?: ListTag }>()
const route = useRoute()
const router = useRouter()
const tick = ref(0)
const toast = ref('')
let timer: number | undefined
const tabs: Array<{ key: ListTag; label: string; desc: string; path: string }> = [
  { key: '关注列表', label: '关注列表（灰名单）', desc: '重点跟踪工商变更与体量波动', path: '/supervision/partners/watchlist' },
  { key: '黑名单', label: '黑名单（禁入）', desc: '永久/期限禁入，自动向 1-2 跳关联企业传导 R03 预警', path: '/supervision/partners/blacklist' },
  { key: '白名单', label: '规则豁免白名单', desc: '大型央国企/上市公司/已知集团子公司，豁免常规预警', path: '/supervision/partners/whitelist' },
]
const current = computed<ListTag>(() => props.tab || (route.path.endsWith('blacklist') ? '黑名单' : route.path.endsWith('whitelist') ? '白名单' : '关注列表'))
const activeTab = computed(() => tabs.find((item) => item.key === current.value) || tabs[0])
const rows = computed(() => {
  tick.value
  return partnerQuery.listPartners({ listTag: current.value, sort: 'score_desc' })
})

function countOf(tag: ListTag) {
  tick.value
  return partnerQuery.listPartners({ listTag: tag }).length
}
function switchTab(tag: ListTag) {
  const target = tabs.find((item) => item.key === tag)
  if (target) router.push(target.path)
}
function remove(id: string) {
  partnerQuery.removeTag(id, current.value)
  tick.value += 1
  toast.value = `已移出${current.value}（演示状态）`
  window.clearTimeout(timer)
  timer = window.setTimeout(() => { toast.value = '' }, 2400)
}
watch(() => route.path, () => { tick.value += 1 })
</script>
