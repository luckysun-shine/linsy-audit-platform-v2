<template>
  <main class="status-page">
    <p>无权访问</p>
    <h1>当前账号不能打开这个页面</h1>
    <span>如需查看「{{ fromLabel }}」，请联系系统管理员开通对应权限后再试。</span>
    <div>
      <button type="button" class="primary" @click="goHome">返回可访问页面</button>
    </div>
  </main>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { authStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const fromLabel = computed(() => String(route.query.from || '目标页面'))
function goHome() {
  if (authStore.can('management:dashboard:read')) router.push('/')
  else if (authStore.can('audit:workspace:read')) router.push('/audit/projects')
  else if (authStore.can('supervision:workspace:read')) router.push('/inspection/cases')
  else router.push('/login')
}
</script>

<style scoped>
.status-page{max-width:720px;margin:80px auto;padding:36px;border:1px solid var(--color-border);border-radius:18px;background:white;box-shadow:var(--shadow-card)}
.status-page p{margin:0 0 8px;color:var(--linsy-vitality-strong);font-size:12px;font-weight:800;letter-spacing:.14em}
.status-page h1{margin:0;color:var(--linsy-immersive-deep);font-size:28px}
.status-page span{display:block;margin-top:10px;color:var(--color-text-secondary);line-height:1.7}
.status-page div{display:flex;gap:10px;margin-top:22px}
.status-page button{height:40px;padding:0 16px;border:1px solid var(--color-border);border-radius:10px;background:white;cursor:pointer}
.status-page .primary{border-color:var(--linsy-immersive);color:white;background:var(--linsy-immersive)}
</style>
