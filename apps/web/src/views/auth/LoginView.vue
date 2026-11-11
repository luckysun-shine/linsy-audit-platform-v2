<template>
  <main class="login-shell">
    <section class="brand-panel">
      <span class="brand-mark">L</span><p class="eyebrow">LINSHI INTELLIGENT AUDIT</p>
      <h1>林氏智鉴<br>审监平台</h1>
      <p class="intro">让审计、监察、风险与数字化协同，在同一个可信工作台闭环。</p>
      <div v-for="(item,index) in features" :key="item" class="feature"><b>0{{ index+1 }}</b><span>{{ item }}</span></div>
    </section>
    <section class="form-panel">
      <form @submit.prevent="submit">
        <small>WELCOME BACK</small><h2>登录审监平台</h2><p>使用管理员分配的平台账号登录</p>
        <label>账号<input v-model.trim="username" autocomplete="username" placeholder="请输入账号"></label>
        <label>密码<input v-model="password" type="password" autocomplete="current-password" placeholder="请输入密码"></label>
        <button :disabled="loading">{{ loading ? '正在验证…' : '安全登录' }}</button>
        <p class="tip">如账号锁定或忘记密码，请联系平台管理员。</p>
      </form>
    </section>
  </main>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { authStore } from '@/stores/auth'

const features=['统一身份与分级权限','全过程留痕与数据范围控制','元气绿 × 沉浸蓝视觉体系']
const route=useRoute(), router=useRouter(), username=ref(''), password=ref(''), loading=ref(false)
async function submit(){
  if(!username.value || !password.value){ ElMessage.warning('请输入账号和密码'); return }
  loading.value=true
  try{ await authStore.login(username.value,password.value); await router.replace(String(route.query.redirect||'/')) }
  finally{ loading.value=false }
}
</script>

<style scoped>
.login-shell{min-height:100vh;display:grid;grid-template-columns:minmax(420px,46%) 1fr;background:#f4f8f7;color:#063f4d}.brand-panel{padding:8vh 9vw;color:white;background:radial-gradient(circle at 85% 15%,rgba(58,239,208,.35),transparent 28%),linear-gradient(145deg,#003f51,#00586d 60%,#007d83)}.brand-mark{width:58px;height:58px;display:grid;place-items:center;border:2px solid #3aefd0;border-radius:17px;color:#3aefd0;font-size:31px;font-weight:900}.eyebrow{margin-top:48px;color:#3aefd0;font-size:12px;letter-spacing:.2em}.brand-panel h1{margin:18px 0;font-size:54px;line-height:1.15}.intro{max-width:480px;color:#cbe3e5;line-height:1.8}.feature{display:flex;gap:18px;margin-top:34px;align-items:center;color:#e4f5f4}.feature b{color:#3aefd0;font-size:12px}.form-panel{display:grid;place-items:center;padding:40px}.form-panel form{width:min(420px,100%);padding:48px;box-sizing:border-box;border-radius:24px;background:white;box-shadow:0 24px 70px rgba(0,70,80,.1)}form>small{color:#00a991;letter-spacing:.14em}h2{margin:12px 0 8px;font-size:32px}form>p{color:#789094}label{display:block;margin-top:25px;font-weight:700}input{width:100%;box-sizing:border-box;margin-top:8px;padding:14px;border:1px solid #d7e4e2;border-radius:10px;font-size:15px;outline:none}input:focus{border-color:#00a991;box-shadow:0 0 0 3px rgba(58,239,208,.18)}button{width:100%;margin-top:30px;padding:14px;border:0;border-radius:10px;color:white;font-size:16px;font-weight:700;background:#00586d}button:not(:disabled):hover{background:#00758a}.tip{text-align:center;font-size:12px}@media(max-width:820px){.login-shell{grid-template-columns:1fr}.brand-panel{display:none}.form-panel{padding:20px}.form-panel form{padding:32px}}
</style>
