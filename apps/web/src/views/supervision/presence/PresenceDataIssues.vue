<template>
  <section class="ui-page ui-stack presence-page">
    <header class="page-hero">
      <div>
        <p class="ui-eyebrow">DATA ISSUES</p>
        <h1>轨迹数据问题</h1>
        <span>主数据与归因问题单独列出，不混进轨迹台账。</span>
      </div>
      <button type="button" @click="router.push('/supervision/presence')">返回员工轨迹</button>
    </header>
    <section class="presence-notice" :class="{ 'is-down': Boolean(error) }">
      <span>数据管理员</span>
      <p>{{ error || `当前 ${items.length} 条问题记录` }}</p>
    </section>
    <section class="ui-card">
      <div class="presence-table-wrap issues-table-wrap">
        <table class="presence-table issues-table">
          <thead><tr><th>问题编号</th><th>类型</th><th>对象</th><th>工号</th><th>日期</th><th>状态</th><th>发现时间</th></tr></thead>
          <tbody>
            <tr v-for="item in items" :key="String(item.issue_id)">
              <td>{{ item.issue_id }}</td>
              <td>{{ item.issue_type }}</td>
              <td>{{ item.object_key }}</td>
              <td>{{ item.employee_no || '—' }}</td>
              <td>{{ item.biz_date || '—' }}</td>
              <td>{{ item.issue_status }}</td>
              <td>{{ item.opened_at }}</td>
            </tr>
            <tr v-if="!items.length"><td colspan="7" class="ui-empty">当前没有数据问题记录。</td></tr>
          </tbody>
        </table>
      </div>
    </section>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { presenceApi, type PresenceDataIssue } from '@/api/presence'
import '../employee/employee.css'

const router = useRouter()
const items = ref<PresenceDataIssue[]>([])
const error = ref('')

onMounted(async () => {
  try {
    const res = await presenceApi.dataIssues()
    items.value = res.data.items || []
  } catch (err) {
    error.value = err instanceof Error ? err.message : '数据问题读取失败'
  }
})
</script>
