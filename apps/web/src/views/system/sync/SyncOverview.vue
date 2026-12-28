<template>
  <div class="ui-stack">
    <div v-if="error" class="sync-alert is-danger">
      <span>{{ error }}</span><button class="sync-link" type="button" @click="load">重试</button>
    </div>
    <section class="sync-metrics">
      <button class="ui-card ui-card--interactive sync-metric" type="button" @click="$emit('open', 'connections')">
        <small>Oracle 凭证</small>
        <strong :class="toneClass(data?.oracle?.status)">{{ data ? data.oracle?.status || '未配置' : '—' }}</strong>
        <span class="sync-note">{{ data?.oracle?.expire_at ? `失效时间 ${syncTime(data.oracle.expire_at)}` : '先登记 JumpServer 下发的账号' }}</span>
      </button>
      <button class="ui-card ui-card--interactive sync-metric" type="button" @click="$emit('open', 'connections')">
        <small>本地 MySQL</small>
        <strong :class="toneClass(data?.mysql?.status)">{{ data ? data.mysql?.status || '未配置' : '—' }}</strong>
        <span class="sync-note">{{ data?.mysql?.host ? `${data.mysql.host}:${data.mysql.port}` : '抽取结果和存储过程都走这条连接' }}</span>
      </button>
      <button class="ui-card ui-card--interactive sync-metric" type="button" @click="$emit('open', 'pipelines')">
        <small>下一次定时</small>
        <strong>{{ data?.upcoming?.next_run || '—' }}</strong>
        <span class="sync-note">{{ data?.upcoming?.name || '还没有启用的调度' }}</span>
      </button>
      <button class="ui-card ui-card--interactive sync-metric" type="button" @click="$emit('open', 'runs')">
        <small>今日失败</small>
        <strong :class="{ 'is-danger': data?.failed_today }">{{ data?.failed_today ?? '—' }}</strong>
        <span class="sync-note">查看运行记录定位原因</span>
      </button>
    </section>

    <section v-if="data" class="ui-card sync-card sync-guide">
      <button v-for="(item, index) in guide" :key="item.title" type="button" class="guide-item" :class="{ done: item.done }" @click="$emit('open', item.tab, item.create)">
        <b class="sync-seq">{{ item.done ? '✓' : index + 1 }}</b>
        <span class="sync-name"><strong>{{ item.title }}</strong><small class="sync-note">{{ item.note }}</small></span>
        <em>{{ item.action }}</em>
      </button>
    </section>

    <section class="sync-layout">
      <article class="ui-card sync-card">
        <header class="sync-head">
          <h2>最近运行</h2>
          <div class="sync-actions">
            <button class="sync-btn" type="button" :disabled="loading" @click="load">刷新</button>
            <button class="sync-btn" type="button" @click="$emit('open', 'runs')">全部记录</button>
          </div>
        </header>
        <div v-if="data?.recent_runs.length" class="sync-table-wrap">
          <table class="sync-table">
            <thead><tr><th>时间</th><th>名称</th><th>触发</th><th>耗时</th><th>状态</th><th>停在</th></tr></thead>
            <tbody>
              <tr v-for="item in data.recent_runs" :key="item.id" class="is-clickable" tabindex="0" @click="$emit('openRun', item.id)" @keydown.enter="$emit('openRun', item.id)">
                <td>{{ syncTime(item.started_at || item.created_at) }}</td>
                <td><strong>{{ item.name_snapshot }}</strong></td>
                <td>{{ item.trigger_mode }}</td>
                <td>{{ item.duration || '—' }}</td>
                <td><span class="ui-status" :class="syncStatusTone(item.status)">{{ item.status }}</span></td>
                <td>{{ item.failed_step }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-else class="sync-empty">{{ loading ? '正在加载…' : '还没有运行。先保存抽取程序，再放进流水线。' }}</p>
      </article>
      <article class="ui-card sync-card">
        <header class="sync-head"><h2>已启用调度</h2><button class="sync-btn" type="button" @click="$emit('open', 'pipelines')">管理流水线</button></header>
        <div class="sync-list">
          <button v-for="item in data?.enabled_pipelines || []" :key="item.id" class="sync-list-item" type="button" @click="$emit('open', 'pipelines')">
            <span class="sync-name"><strong>{{ item.name }}</strong><small class="sync-note">{{ item.schedule_label }}</small></span>
            <span class="sync-note">下次 {{ item.next_run }}</span>
          </button>
        </div>
        <p v-if="!data?.enabled_pipelines.length" class="sync-empty">还没有会自动执行的流水线。</p>
      </article>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { syncApi, syncError, syncStatusTone, syncTime, type SyncOverview } from '@/api/sync'

defineEmits<{ open: [tab: string, create?: boolean]; openRun: [id: number] }>()
const data = ref<SyncOverview | null>(null)
const error = ref('')
const loading = ref(false)

const toneClass = (status?: string) => {
  const tone = syncStatusTone(status)
  if (tone === 'ui-status--success') return 'is-success'
  if (tone === 'ui-status--warning') return 'is-warn'
  if (tone === 'ui-status--danger') return 'is-danger'
  return ''
}

const guide = computed(() => {
  const value = data.value
  if (!value) return []
  const connected = Boolean(value.oracle && value.oracle.status !== '已过期' && value.mysql)
  return [
    { title: '配置连接', note: connected ? 'Oracle 与 MySQL 已配置' : '登记 Oracle 凭证和 MySQL 连接', done: connected, tab: 'connections', action: connected ? '查看' : '去配置' },
    { title: '抽取程序', note: `已有 ${value.program_count} 个`, done: value.program_count > 0, tab: 'programs', create: true, action: '新建' },
    { title: '流水线', note: `已有 ${value.pipeline_count} 条`, done: value.pipeline_count > 0, tab: 'pipelines', create: true, action: '新建' },
  ]
})

async function load() {
  loading.value = true
  error.value = ''
  try { data.value = await syncApi.overview() }
  catch (err) { error.value = syncError(err, '工作台暂时无法加载') }
  finally { loading.value = false }
}

onMounted(load)
</script>
