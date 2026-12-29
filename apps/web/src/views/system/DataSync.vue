<template>
  <section class="ui-page sync-page ui-stack">
    <header class="page-hero">
      <div>
        <p>DATA SYNC</p>
        <h1>数据同步</h1>
        <span>从生产 Oracle 抽取指定表到本地 MySQL，再按流水线调用存储过程。轨迹底表可在本页上传维护。平台只读取 Oracle，不回写源库。</span>
      </div>
    </header>
    <nav class="sync-tabs" aria-label="数据同步">
      <button v-for="item in tabs" :key="item.key" type="button" :class="{ active: tab === item.key }" :aria-current="tab === item.key ? 'page' : undefined" @click="open(item.key)">{{ item.label }}</button>
    </nav>
    <SyncOverview v-if="tab === 'home'" @open="open" @open-run="openRun" />
    <SyncConnections v-else-if="tab === 'connections'" />
    <SyncPrograms v-else-if="tab === 'programs'" :create="create" @ran="openRun" @open="open" />
    <SyncPipelines v-else-if="tab === 'pipelines'" :create="create" @ran="openRun" @open="open" />
    <SyncRuns v-else-if="tab === 'runs'" :run-id="runId" @open-run="openRun" />
    <PartnerAlignQuality v-else-if="tab === 'partner-align'" />
    <SyncPresenceStaging v-else-if="tab === 'presence-staging'" />
    <SyncSettings v-else />
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import SyncOverview from './sync/SyncOverview.vue'
import SyncConnections from './sync/SyncConnections.vue'
import SyncPrograms from './sync/SyncPrograms.vue'
import SyncPipelines from './sync/SyncPipelines.vue'
import SyncRuns from './sync/SyncRuns.vue'
import SyncSettings from './sync/SyncSettings.vue'
import PartnerAlignQuality from './sync/PartnerAlignQuality.vue'
import SyncPresenceStaging from './sync/SyncPresenceStaging.vue'

const tabs = [
  { key: 'home', label: '工作台' },
  { key: 'connections', label: '连接' },
  { key: 'programs', label: '抽取程序' },
  { key: 'pipelines', label: '流水线' },
  { key: 'runs', label: '运行记录' },
  { key: 'partner-align', label: '合作商三库对齐' },
  { key: 'presence-staging', label: '轨迹底表' },
  { key: 'settings', label: '运行限制' },
]

const route = useRoute()
const router = useRouter()
const create = ref(false)
const tab = computed(() => {
  const value = String(route.query.tab || 'home')
  return tabs.some(item => item.key === value) ? value : 'home'
})
const runId = computed(() => Number(route.query.run || 0))

function open(next: string, withCreate = false) {
  create.value = withCreate
  router.replace({ query: { tab: next } })
}

function openRun(id: number) {
  create.value = false
  router.replace({ query: id ? { tab: 'runs', run: String(id) } : { tab: 'runs' } })
}
</script>

<style src="./sync/sync.css"></style>
