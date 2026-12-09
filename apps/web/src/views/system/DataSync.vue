<template>
  <section class="ui-page sync-page ui-stack">
    <header class="page-hero">
      <div>
        <p>DATA SYNC</p>
        <h1>数据同步</h1>
        <span>从生产 Oracle 抽取指定表到本地 MySQL，再按流水线调用存储过程。平台只读取 Oracle，不回写源库。</span>
      </div>
    </header>
    <nav class="sync-tabs" aria-label="数据同步">
      <button v-for="item in tabs" :key="item.key" type="button" :class="{ active: tab === item.key }" @click="open(item.key)">{{ item.label }}</button>
    </nav>
    <SyncOverview v-if="tab === 'home'" @open="open" @open-run="openRun" />
    <SyncConnections v-else-if="tab === 'connections'" />
    <SyncPrograms v-else-if="tab === 'programs'" @ran="openRun" />
    <SyncPipelines v-else-if="tab === 'pipelines'" @ran="openRun" />
    <SyncRuns v-else-if="tab === 'runs'" :run-id="runId" @open-run="openRun" />
    <SyncSettings v-else />
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import SyncOverview from './sync/SyncOverview.vue'
import SyncConnections from './sync/SyncConnections.vue'
import SyncPrograms from './sync/SyncPrograms.vue'
import SyncPipelines from './sync/SyncPipelines.vue'
import SyncRuns from './sync/SyncRuns.vue'
import SyncSettings from './sync/SyncSettings.vue'

const tabs = [
  { key: 'home', label: '工作台' },
  { key: 'connections', label: '连接' },
  { key: 'programs', label: '抽取程序' },
  { key: 'pipelines', label: '流水线' },
  { key: 'runs', label: '运行记录' },
  { key: 'settings', label: '运行限制' },
]
const route = useRoute()
const router = useRouter()
const tab = computed(() => String(route.query.tab || 'home'))
const runId = computed(() => Number(route.query.run || 0))

function open(next: string) {
  router.replace({ query: { tab: next } })
}
function openRun(id: number) {
  router.replace({ query: { tab: 'runs', run: String(id) } })
}
</script>

<style src="./sync/sync.css"></style>
