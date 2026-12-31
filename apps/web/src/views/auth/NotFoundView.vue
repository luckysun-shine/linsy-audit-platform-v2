<template>
  <main class="status-page">
    <p>页面不存在</p>
    <h1>没有找到这个地址</h1>
    <span>请检查链接是否正确，或返回工作台继续办理。</span>
    <div>
      <button type="button" class="primary" @click="goHome">返回工作台</button>
      <button type="button" @click="router.back()">返回上一页</button>
    </div>
  </main>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
import { authStore } from '@/stores/auth'

const router = useRouter()
function goHome() {
  router.push(authStore.can('management:dashboard:read') ? '/' : '/audit/projects')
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
