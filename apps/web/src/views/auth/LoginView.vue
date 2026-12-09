<template>
  <main class="login-shell">
    <section class="brand-panel">
      <div class="brand-panel-inner">
        <div class="brand-lockup">
          <div class="brand-logo">
            <img src="/brand/linsy-insight-mark-clean.png" alt="林氏智鉴" />
          </div>
          <div>
            <strong>林氏智鉴</strong>
            <span>LINSY INSIGHT · V2</span>
          </div>
        </div>

        <div class="brand-hero">
          <p class="eyebrow">ENTERPRISE AUDIT &amp; SUPERVISION WORKBENCH</p>
          <h1>专业审监协同与<br />风险治理工作台</h1>
          <p class="intro">
            贯通审计项目、监察案件、线索研判、风险画像与数据监测，让风险发现、整改闭环与责任追溯在同一可信平台高效运转。
          </p>
        </div>

        <ul class="feature-list">
          <li v-for="(item, index) in features" :key="item.title">
            <b>0{{ index + 1 }}</b>
            <div>
              <strong>{{ item.title }}</strong>
              <span>{{ item.desc }}</span>
            </div>
          </li>
        </ul>

        <footer class="brand-footer">
          <span>林氏家居 · 审计监察部数字化平台</span>
          <span>数据分级授权 · 全程留痕</span>
        </footer>
      </div>
    </section>

    <section class="form-panel">
      <div class="form-card">
        <div class="mobile-brand">
          <img src="/brand/linsy-insight-mark-clean.png" alt="林氏智鉴" />
          <div>
            <strong>林氏智鉴 · 审监平台</strong>
            <small>LINSY INSIGHT</small>
          </div>
        </div>

        <header class="form-head">
          <span class="ui-eyebrow">WELCOME BACK</span>
          <h2>登录审监平台</h2>
          <p>请使用管理员分配的平台账号与密码登录</p>
        </header>

        <div v-if="errorMsg" class="error-banner" role="alert">
          <el-icon :size="16"><WarningFilled /></el-icon>
          <span>{{ errorMsg }}</span>
        </div>

        <form novalidate @submit.prevent="submit">
          <div class="field-group">
            <label for="login-username">账号</label>
            <div class="input-shell" :class="{ invalid: touched && !username }">
              <el-icon class="field-icon" :size="16"><User /></el-icon>
              <input
                id="login-username"
                v-model.trim="username"
                type="text"
                autocomplete="username"
                placeholder="请输入登录账号"
                @input="errorMsg = ''"
              />
            </div>
          </div>

          <div class="field-group">
            <label for="login-password">密码</label>
            <div class="input-shell" :class="{ invalid: touched && !password }">
              <el-icon class="field-icon" :size="16"><Lock /></el-icon>
              <input
                id="login-password"
                v-model="password"
                :type="showPassword ? 'text' : 'password'"
                autocomplete="current-password"
                placeholder="请输入登录密码"
                @input="errorMsg = ''"
              />
              <button
                type="button"
                class="toggle-pwd"
                :aria-label="showPassword ? '隐藏密码' : '显示密码'"
                @click="showPassword = !showPassword"
              >
                <el-icon :size="16"><component :is="showPassword ? Hide : View" /></el-icon>
              </button>
            </div>
          </div>

          <div class="form-options">
            <label class="remember-check">
              <input v-model="rememberUsername" type="checkbox" />
              <span>记住账号</span>
            </label>
            <span class="help-hint">忘记密码请联系平台管理员</span>
          </div>

          <button type="submit" class="submit-btn" :disabled="loading">
            <el-icon v-if="loading" class="is-loading"><Loading /></el-icon>
            <span>{{ loading ? '正在验证身份…' : '安全登录' }}</span>
          </button>
        </form>

        <p class="security-tip">
          <el-icon :size="14"><Lock /></el-icon>
          <span>登录会话受加密保护，所有业务访问与操作均写入审计日志</span>
        </p>
      </div>
    </section>
  </main>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Hide, Loading, Lock, User, View, WarningFilled } from '@element-plus/icons-vue'
import { authStore } from '@/stores/auth'

const REMEMBERED_USER_KEY = 'linsy.login.username'

const features = [
  { title: '统一身份与数据范围控制', desc: '按角色与组织边界严格隔离数据权限，最小授权可见' },
  { title: '审监业务在线闭环协同', desc: '覆盖项目立项、问题整改、线索研判、案件档案与画像监测' },
  { title: '全过程操作留痕可追溯', desc: '关键状态流转、规则变更与附件版本自动归档审计轨迹' },
]

const route = useRoute()
const router = useRouter()
const username = ref('')
const password = ref('')
const showPassword = ref(false)
const rememberUsername = ref(true)
const loading = ref(false)
const touched = ref(false)
const errorMsg = ref('')

onMounted(() => {
  try {
    const saved = localStorage.getItem(REMEMBERED_USER_KEY)
    if (saved) username.value = saved
  } catch { /* ignore */ }
})

async function submit() {
  touched.value = true
  errorMsg.value = ''

  if (!username.value) {
    errorMsg.value = '请输入登录账号'
    return
  }
  if (!password.value) {
    errorMsg.value = '请输入登录密码'
    return
  }

  loading.value = true
  try {
    await authStore.login(username.value, password.value)
    try {
      if (rememberUsername.value) localStorage.setItem(REMEMBERED_USER_KEY, username.value)
      else localStorage.removeItem(REMEMBERED_USER_KEY)
    } catch { /* ignore */ }
    await router.replace(String(route.query.redirect || '/'))
  } catch (err: any) {
    errorMsg.value = err?.message || '账号或密码不正确，请核对后重试'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-shell {
  min-height: 100vh;
  display: grid;
  grid-template-columns: minmax(440px, 47%) 1fr;
  background: var(--color-bg);
  color: var(--color-text);
}

/* ── Left Brand Showcase Panel ── */
.brand-panel {
  position: relative;
  overflow: hidden;
  display: flex;
  color: white;
  background:
    radial-gradient(circle at 86% 12%, rgba(58, 239, 208, 0.22), transparent 36%),
    radial-gradient(circle at 12% 92%, rgba(20, 184, 159, 0.16), transparent 38%),
    linear-gradient(150deg, #00313d 0%, #004e61 52%, #006675 100%);
}

.brand-panel::before {
  content: '';
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgba(255, 255, 255, 0.04) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255, 255, 255, 0.04) 1px, transparent 1px);
  background-size: 44px 44px;
  mask-image: linear-gradient(180deg, rgba(0, 0, 0, 0.65), transparent 88%);
  pointer-events: none;
}

.brand-panel-inner {
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: 560px;
  margin: 0 auto;
  padding: clamp(36px, 6vh, 64px) clamp(32px, 5vw, 60px);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 32px;
}

.brand-lockup {
  display: flex;
  align-items: center;
  gap: 14px;
}

.brand-logo {
  width: 52px;
  height: 52px;
  display: grid;
  place-items: center;
  border: 1px solid rgba(255, 255, 255, 0.72);
  border-radius: 14px;
  background: linear-gradient(145deg, #ffffff 0%, #eef7f8 100%);
  box-shadow: 0 12px 28px rgba(0, 20, 28, 0.28), 0 0 0 1px rgba(58, 239, 208, 0.22);
}

.brand-logo img {
  width: 38px;
  height: 38px;
  display: block;
  object-fit: contain;
}

.brand-lockup strong {
  display: block;
  font-size: 20px;
  font-weight: var(--weight-bold);
  letter-spacing: 0.08em;
}

.brand-lockup span {
  display: block;
  margin-top: 2px;
  color: rgba(203, 233, 234, 0.78);
  font-size: 11px;
  letter-spacing: 0.16em;
}

.eyebrow {
  margin: 0;
  color: var(--linsy-vitality);
  font-size: 11px;
  font-weight: var(--weight-bold);
  letter-spacing: 0.16em;
}

.brand-hero h1 {
  margin: 14px 0 16px;
  font-size: clamp(30px, 3vw, 42px);
  font-weight: var(--weight-bold);
  line-height: 1.2;
  letter-spacing: -0.02em;
}

.intro {
  margin: 0;
  color: rgba(226, 243, 243, 0.84);
  font-size: 14px;
  line-height: 1.75;
}

.feature-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 12px;
}

.feature-list li {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  padding: 14px 16px;
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.06);
  backdrop-filter: blur(8px);
}

.feature-list b {
  flex-shrink: 0;
  margin-top: 2px;
  color: var(--linsy-vitality);
  font-family: var(--font-mono);
  font-size: 12px;
}

.feature-list strong {
  display: block;
  font-size: 14px;
  font-weight: var(--weight-semibold);
}

.feature-list span {
  display: block;
  margin-top: 3px;
  color: rgba(214, 236, 237, 0.76);
  font-size: 12px;
  line-height: 1.55;
}

.brand-footer {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  padding-top: 16px;
  border-top: 1px solid rgba(255, 255, 255, 0.12);
  color: rgba(203, 233, 234, 0.65);
  font-size: 12px;
}

/* ── Right Login Card Panel ── */
.form-panel {
  display: grid;
  place-items: center;
  padding: 32px 24px;
}

.form-card {
  width: min(430px, 100%);
  padding: 40px 38px 32px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-xl);
  background: var(--color-surface);
  box-shadow: var(--shadow-card);
}

.mobile-brand {
  display: none;
  align-items: center;
  gap: 10px;
  margin-bottom: 24px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--color-border);
}

.mobile-brand img {
  width: 34px;
  height: 34px;
}

.mobile-brand strong {
  display: block;
  color: var(--linsy-immersive-deep);
  font-size: 15px;
}

.mobile-brand small {
  color: var(--color-text-tertiary);
  font-size: 11px;
  letter-spacing: 0.12em;
}

.form-head .ui-eyebrow {
  display: inline-block;
  color: var(--linsy-accent-text);
  font-size: 11px;
  font-weight: var(--weight-semibold);
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

.form-head h2 {
  margin: 8px 0 6px;
  color: var(--color-text);
  font-size: 26px;
  font-weight: var(--weight-bold);
  letter-spacing: -0.02em;
}

.form-head p {
  margin: 0;
  color: var(--color-text-secondary);
  font-size: 13px;
}

.error-banner {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 18px;
  padding: 10px 12px;
  border: 1px solid rgba(212, 73, 83, 0.25);
  border-radius: var(--radius-sm);
  color: var(--color-danger);
  font-size: 13px;
  background: var(--color-danger-soft);
}

form {
  margin-top: 24px;
}

.field-group + .field-group {
  margin-top: 18px;
}

.field-group label {
  display: block;
  margin-bottom: 7px;
  color: var(--color-text);
  font-size: 13px;
  font-weight: var(--weight-semibold);
}

.input-shell {
  height: 44px;
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 0 12px;
  border: 1px solid var(--color-border);
  border-radius: 10px;
  background: var(--color-surface-soft);
  transition: border-color var(--motion-fast), background-color var(--motion-fast), box-shadow var(--motion-fast);
}

.input-shell:hover {
  border-color: var(--color-border-strong);
}

.input-shell:focus-within {
  border-color: var(--linsy-immersive);
  background: var(--color-surface);
  box-shadow: 0 0 0 3px rgba(0, 88, 109, 0.1);
}

.input-shell.invalid {
  border-color: var(--color-danger);
  background: #fff9f9;
}

.field-icon {
  color: var(--color-text-tertiary);
  flex-shrink: 0;
}

.input-shell input {
  flex: 1;
  min-width: 0;
  height: 100%;
  border: 0;
  outline: 0;
  color: var(--color-text);
  font-size: 14px;
  background: transparent;
}

.input-shell input::placeholder {
  color: #93a7ad;
}

.toggle-pwd {
  width: 30px;
  height: 30px;
  display: grid;
  place-items: center;
  border: 0;
  border-radius: 6px;
  color: var(--color-text-tertiary);
  background: transparent;
  cursor: pointer;
}

.toggle-pwd:hover {
  color: var(--linsy-immersive);
  background: var(--color-surface-muted);
}

.form-options {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 14px;
  font-size: 12px;
}

.remember-check {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--color-text-secondary);
  cursor: pointer;
}

.remember-check input {
  width: 15px;
  height: 15px;
  accent-color: var(--linsy-immersive);
  cursor: pointer;
}

.help-hint {
  color: var(--color-text-tertiary);
}

.submit-btn {
  width: 100%;
  height: 44px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  margin-top: 22px;
  border: 0;
  border-radius: 10px;
  color: white;
  font-size: 15px;
  font-weight: var(--weight-semibold);
  background: var(--linsy-immersive);
  box-shadow: 0 6px 16px rgba(0, 88, 109, 0.2);
  cursor: pointer;
  transition: background-color var(--motion-fast), box-shadow var(--motion-fast), transform var(--motion-fast);
}

.submit-btn:hover:not(:disabled) {
  background: var(--linsy-immersive-hover);
  box-shadow: 0 8px 20px rgba(0, 88, 109, 0.26);
}

.submit-btn:active:not(:disabled) {
  transform: scale(0.99);
}

.submit-btn:disabled {
  opacity: 0.65;
  cursor: not-allowed;
}

.security-tip {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  margin: 22px 0 0;
  padding-top: 16px;
  border-top: 1px solid var(--color-border);
  color: var(--color-text-tertiary);
  font-size: 12px;
}

@media (max-width: 920px) {
  .login-shell {
    grid-template-columns: 1fr;
  }

  .brand-panel {
    display: none;
  }

  .mobile-brand {
    display: flex;
  }

  .form-panel {
    padding: 20px 16px;
  }

  .form-card {
    padding: 28px 22px 24px;
  }
}
</style>
