<template>
  <div class="ui-stack">
    <p v-if="error" class="sync-result">{{ error }}</p>
    <section class="sync-metrics">
      <button class="ui-card sync-metric" type="button" @click="$emit('open', 'connections')">
        <small>Oracle 凭证</small><strong>{{ data?.oracle?.status || '未配置' }}</strong>
        <span class="sync-note">{{ data?.oracle?.expire_at ? `失效 ${data.oracle.expire_at.slice(5, 16).replace('T', ' ')}` : '先登记 JumpServer 下发的账号' }}</span>
      </button>
      <button class="ui-card sync-metric" type="button" @click="$emit('open', 'pipelines')">
        <small>下一次定时</small><strong>{{ data?.upcoming?.next_run || '—' }}</strong>
        <span class="sync-note">{{ data?.upcoming?.name || '还没有启用的调度' }}</span>
      </button>
      <button class="ui-card sync-metric" type="button" @click="$emit('open', 'runs')">
        <small>今日失败</small><strong>{{ data?.failed_today ?? '—' }}</strong>
        <span class="sync-note">失败只记在运行记录里</span>
      </button>
      <button class="ui-card sync-metric" type="button" @click="$emit('open', 'connections')">
        <small>本地 MySQL</small><strong>{{ data?.mysql?.status || '未配置' }}</strong>
        <span class="sync-note">{{ data?.mysql?.host || '抽取结果和存储过程都走这条连接' }}</span>
      </button>
    </section>
    <section class="sync-layout">
      <article class="ui-card sync-card">
        <header class="sync-head"><h2>最近运行</h2><button class="sync-btn" type="button" @click="$emit('open', 'runs')">全部记录</button></header>
        <table v-if="data?.recent_runs.length" class="sync-table">
          <thead><tr><th>时间</th><th>名称</th><th>触发</th><th>状态</th><th>停在</th></tr></thead>
          <tbody>
            <tr v-for="item in data.recent_runs" :key="item.id" @click="$emit('openRun', item.id)">
              <td>{{ (item.started_at || item.created_at || '').slice(5, 16) }}</td>
              <td>{{ item.name_snapshot }}</td>
              <td>{{ item.trigger_mode }}</td>
              <td><span class="ui-status" :class="syncStatusTone(item.status)">{{ item.status }}</span></td>
              <td>{{ item.failed_step }}</td>
            </tr>
          </tbody>
        </table>
        <p v-else class="sync-empty ui-muted">还没有运行。先保存抽取程序，再放进流水线。</p>
      </article>
      <article class="ui-card sync-card">
        <header class="sync-head"><h2>已启用流水线</h2><button class="sync-btn primary" type="button" @click="$emit('open', 'pipelines')">去编排</button></header>
        <button v-for="item in data?.enabled_pipelines || []" :key="item.id" class="step-row" type="button" @click="$emit('open', 'pipelines')">
          <span><strong>{{ item.name }}</strong><small class="sync-note">{{ item.schedule_label }} · 下次 {{ item.next_run }}</small></span>
        </button>
        <p v-if="!data?.enabled_pipelines.length" class="sync-empty ui-muted">还没有会自动执行的流水线。当前有 {{ data?.program_count || 0 }} 个抽取程序、{{ data?.pipeline_count || 0 }} 条流水线。</p>
      </article>
    </section>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { syncApi, syncStatusTone, type SyncOverview } from '@/api/sync'

defineEmits<{ open: [tab: string]; openRun: [id: number] }>()
const data = ref<SyncOverview | null>(null)
const error = ref('')

onMounted(async () => {
  try { data.value = await syncApi.overview() }
  catch (err) { error.value = err instanceof Error ? err.message : '工作台暂时无法加载' }
})
</script>
