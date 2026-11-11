<template>
  <div class="platform-shell">
    <aside class="sidebar" :class="{ 'is-open': mobileOpen }">
      <div class="brand">
        <div class="brand-mark" aria-hidden="true"><img src="/brand/linsy-insight-mark-clean.png" alt="" /></div>
        <div class="brand-copy"><strong>林氏智鉴</strong><small>LINSY INSIGHT</small></div>
      </div>

      <div class="profile">
        <div class="avatar">{{ currentName.slice(0,1) }}</div>
        <div class="profile-copy"><span>下午好</span><strong>{{ currentName }}</strong><small>{{ currentProfile }}</small></div>
      </div>

      <nav class="nav" aria-label="平台主导航">
        <section v-for="group in menuGroups" :key="group.label" class="nav-group">
          <button class="nav-caption" type="button" :aria-expanded="openGroups.has(group.label)" @click="toggleGroup(group.label)">
            <span>{{ group.label }}</span><small>{{ group.role }}</small><el-icon><ArrowDown /></el-icon>
          </button>
          <div v-show="openGroups.has(group.label)" class="nav-children">
            <button v-for="item in group.items" :key="item.label" class="nav-item" :class="{ active: isMenuActive(item) }" type="button" @click="selectMenu(item)">
              <el-icon :size="17"><component :is="item.icon" /></el-icon><span>{{ item.label }}</span><i v-if="item.badge" class="nav-badge">{{ item.badge }}</i>
            </button>
          </div>
        </section>
      </nav>

      <div class="sidebar-footer">
        <button type="button"><el-icon><QuestionFilled /></el-icon><span>帮助与反馈</span></button>
        <button type="button" @click="signOut"><el-icon><SwitchButton /></el-icon><span>退出登录</span></button>
      </div>
    </aside>

    <button v-if="mobileOpen" class="backdrop" aria-label="关闭菜单" @click="mobileOpen = false"></button>

    <div class="workspace">
      <header class="topbar">
        <button class="mobile-menu" type="button" aria-label="打开菜单" @click="mobileOpen = true">
          <el-icon :size="22"><Menu /></el-icon>
        </button>
        <div class="breadcrumb"><span>审监平台</span><b>/</b><strong>{{ String(route.meta.module || '工作台') }}</strong><template v-if="route.meta.title !== route.meta.module"><b>/</b><em>{{ String(route.meta.title || '') }}</em></template></div>
        <label class="global-search">
          <el-icon><Search /></el-icon>
          <input v-model="search" type="search" placeholder="搜索项目、案件、人员或合作商" />
          <kbd>⌘ K</kbd>
        </label>
        <div class="top-actions">
          <button type="button" aria-label="待办" title="待办事项"><el-icon><Bell /></el-icon><i class="action-dot"></i></button>
          <button type="button" aria-label="消息" title="消息中心"><el-icon><ChatDotRound /></el-icon><span class="action-badge">6</span></button>
          <button type="button" aria-label="设置" title="系统设置"><el-icon><Setting /></el-icon></button>
        </div>
      </header>

      <main class="page"><router-view /></main>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, type Component } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ArrowDown, Bell, ChatDotRound, Collection, DataAnalysis, Document, Files, Grid,
  Menu, Operation, QuestionFilled, Search, Setting, SwitchButton,
  Tools, TrendCharts, User, Warning
} from '@element-plus/icons-vue'
import { authStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const search = ref('')
const mobileOpen = ref(false)

interface MenuItem {
  label: string
  icon: Component
  active?: boolean
  badge?: string
  path?: string
  permission?: string
}

interface MenuGroup {
  label: string
  role: string
  items: MenuItem[]
}

const allMenuGroups: MenuGroup[] = [
  { label: '管理驾驶舱', role: '管理者', items: [
    { label: '管理看板', icon: DataAnalysis, path: '/' }, { label: '部门管理台账', icon: Files, path: '/management/department-ledger' },
    { label: '咨询类工作台账', icon: ChatDotRound, path: '/management/consultation-ledger' }, { label: '部门周报概览分析', icon: Document, path: '/management/weekly-overview' },
    { label: '月度计划', icon: Grid, path: '/management/monthly-plan' }
  ]},
  { label: '模型列表', role: '管理者 / 管理员', items: [
    { label: '项目台账', icon: TrendCharts, path: '/models/projects' }, { label: '数据需求台账', icon: Document, path: '/models/data-requirements' }
  ]},
  { label: '审计业务台账', role: '审计人员', items: [
    { label: '审计项目列表', icon: Document, path: '/audit/projects' }, { label: '审计问题列表', icon: Warning, path: '/audit/issues' },
    { label: '审计整改台账', icon: Operation, path: '/audit/rectifications' }, { label: '审计挽损台账', icon: TrendCharts, path: '/audit/recoveries' },
    { label: '审计管理看板', icon: DataAnalysis, path: '/audit/dashboard' }
  ]},
  { label: '监察案件台账', role: '监察人员', items: [
    { label: '监察案件台账', icon: Warning, path: '/inspection/cases' }, { label: '监察管理看板', icon: DataAnalysis, path: '/inspection/dashboard' },
    { label: '走访记录', icon: Files, path: '/inspection/visits' }
  ]},
  { label: '风险管理', role: '全员', items: [
    { label: '风险分类配置', icon: Operation, path: '/risk/categories' }, { label: '风险覆盖率', icon: DataAnalysis, path: '/risk/coverage' }
  ]},
  { label: '监察管理', role: '监察人员', items: [
    { label: '举报投诉线索库', icon: Warning, path: '/supervision/clues' }, { label: '员工画像', icon: User, path: '/supervision/employees' },
    { label: '合作商画像', icon: Collection, path: '/supervision/partners' }
  ]},
  { label: '知识库管理', role: '全员维护', items: [
    { label: '制度库', icon: Collection, path: '/knowledge/policies' }, { label: '业务标准库', icon: Document, path: '/knowledge/business-standards' },
    { label: '工作模板库', icon: Files, path: '/knowledge/work-templates' }, { label: '岗位风险标准库', icon: Warning, path: '/knowledge/position-risks' },
    { label: '岗位技能库', icon: Grid, path: '/knowledge/position-skills' }
  ]},
  { label: '审监工具', role: '全员', items: [
    { label: '审监报表', icon: DataAnalysis, path: '/reports' },
    { label: '审监工具', icon: Tools, path: '/tools' }
  ]},
  { label: '系统管理', role: '管理员', items: [
    { label: '用户管理', icon: User, path: '/system/users', permission: 'system:user:read' }, { label: '岗位风险评估配置', icon: Warning, path: '/system/position-risk', permission: 'system:config:read' },
    { label: '合作商风险评估配置', icon: Collection, path: '/system/partner-risk', permission: 'system:config:read' }, { label: '员工风险评估配置', icon: Operation, path: '/system/employee-risk', permission: 'system:config:read' },
    { label: '系统参数管理', icon: Setting, path: '/system/parameters', permission: 'system:config:read' },
    { label: '上线准备中心', icon: Setting, path: '/system/release-readiness', permission: 'release:read' }
  ]}
]

const previewMode=import.meta.env.VITE_AUTH_ENABLED!=='true'
const menuGroups=computed(()=>allMenuGroups.map(group=>({...group,items:group.items.filter(item=>previewMode||authStore.can(item.permission))})).filter(group=>group.items.length))
const currentName=computed(()=>authStore.state.user?.name||'原型体验用户')
const currentProfile=computed(()=>authStore.state.user?`${authStore.state.user.departmentId||'未设置部门'} · ${authStore.state.user.roles.map(role=>role.name).join(' / ')||'未分配角色'}`:'界面预览模式')
const openGroups = ref(new Set(allMenuGroups.map(group => group.label)))

function isMenuActive(item: MenuItem) {
  return item.path === '/' ? route.path === '/' : Boolean(item.path && route.path.startsWith(item.path))
}
function selectMenu(item: MenuItem) {
  if (item.path) router.push(item.path)
  else window.dispatchEvent(new CustomEvent('v2-placeholder', { detail: item.label }))
  mobileOpen.value = false
}
function toggleGroup(label: string) { const copy = new Set(openGroups.value); copy.has(label) ? copy.delete(label) : copy.add(label); openGroups.value = copy }
async function signOut(){if(previewMode)return;await authStore.logout();await router.replace('/login')}
</script>

<style scoped>
.platform-shell { display: grid; grid-template-columns: var(--sidebar-width) minmax(0, 1fr); min-height: 100vh; }
.sidebar { position: fixed; inset: 0 auto 0 0; z-index: 30; width: var(--sidebar-width); display: flex; flex-direction: column; padding: 20px 14px 14px; background: rgba(255,255,255,.93); border-right: 1px solid rgba(0,88,109,.08); backdrop-filter: blur(18px); }
.brand { display: flex; align-items: center; gap: 11px; padding: 1px 8px 17px; }
.brand-mark { width: 46px; height: 46px; display: grid; flex: 0 0 46px; place-items: center; overflow: hidden; border: 1px solid rgba(0,88,109,.14); border-radius: 14px; background: linear-gradient(145deg,#ffffff 8%,#eafff9 100%); box-shadow: 0 8px 20px rgba(0,88,109,.12), inset 0 0 0 1px rgba(255,255,255,.9); }
.brand-mark img { width: 38px; height: 38px; display: block; object-fit: contain; filter: drop-shadow(0 2px 3px rgba(0,88,109,.14)); }
.brand-copy { min-width: 0; }
.brand strong { display: block; color: var(--linsy-immersive-deep); font-size: 19px; letter-spacing: .08em; white-space: nowrap; }
.brand small { display: block; margin-top: 2px; color: var(--color-text-tertiary); font-size:11px; letter-spacing: .16em; white-space: nowrap; }
.profile { display: flex; gap: 11px; margin: 0 4px 12px; padding: 12px; border-radius: var(--radius-md); background: linear-gradient(135deg, var(--linsy-immersive-soft), var(--linsy-vitality-soft)); }
.avatar { display: grid; flex: 0 0 40px; height: 40px; place-items: center; border-radius: 14px; color: white; font-weight: 700; background: var(--linsy-immersive); }
.profile-copy { min-width: 0; }
.profile-copy span, .profile-copy small { display: block; color: var(--color-text-secondary); font-size:12px; }
.profile-copy strong { display: block; margin: 2px 0; overflow: hidden; font-size: 13px; text-overflow: ellipsis; white-space: nowrap; }
.nav { flex: 1; overflow-y: auto; scrollbar-width: none; }
.nav-group + .nav-group { margin-top: 6px; }.nav-caption { width: 100%; display: flex; align-items: center; gap: 7px; margin: 0; padding: 9px 10px 6px; border: 0; color: var(--color-text-tertiary); font-size: 11px; font-weight: 800; letter-spacing: .04em; text-align: left; background: transparent; cursor: pointer; }.nav-caption span { flex: 1; }.nav-caption small { font-size:11px; font-weight: 500; letter-spacing: 0; opacity: .76; }.nav-caption .el-icon { transition: transform var(--motion); }.nav-caption[aria-expanded="false"] .el-icon { transform: rotate(-90deg); }
.nav-item { position: relative; width: 100%; display: flex; align-items: center; gap: 10px; min-height: 40px; margin: 2px 0; padding: 0 11px; border: 0; border-radius: 11px; color: var(--color-text-secondary); font-size: 13px; background: transparent; cursor: pointer; transition: var(--motion); }
.nav-item:hover { color: var(--linsy-immersive); background: var(--color-surface-soft); transform: translateX(2px); }
.nav-item.active { color: var(--linsy-immersive-deep); font-weight: 700; background: linear-gradient(90deg, rgba(58,239,208,.23), rgba(58,239,208,.07)); }
.nav-item.active::before { content: ''; position: absolute; left: 0; width: 3px; height: 20px; border-radius: 3px; background: var(--linsy-vitality-strong); }
.nav-badge { margin-left: auto; padding: 2px 6px; border-radius: 10px; color: white; font-size:12px; font-style: normal; background: var(--color-danger); }
.sidebar-footer { padding-top: 12px; border-top: 1px solid var(--color-border); }
.sidebar-footer button { width: 100%; display: flex; align-items: center; gap: 11px; padding: 9px 12px; border: 0; color: var(--color-text-secondary); background: transparent; cursor: pointer; }
.workspace { grid-column: 2; min-width: 0; }
.topbar { position: sticky; top: 0; z-index: 20; height: 72px; display: flex; align-items: center; gap: 24px; padding: 0 30px; background: rgba(242,246,245,.82); border-bottom: 1px solid rgba(0,88,109,.06); backdrop-filter: blur(16px); }
.breadcrumb { display: flex; align-items: center; gap: 9px; white-space: nowrap; font-size: 13px; }
.breadcrumb span, .breadcrumb b { color: var(--color-text-tertiary); font-weight: 400; }
.breadcrumb em { color: var(--color-text-secondary); font-size: 12px; font-style: normal; }
.global-search { width: min(440px, 38vw); display: flex; align-items: center; gap: 9px; margin-left: auto; padding: 0 12px; height: 40px; border: 1px solid transparent; border-radius: 13px; color: var(--color-text-tertiary); background: rgba(255,255,255,.9); transition: var(--motion); }
.global-search:focus-within { border-color: var(--linsy-vitality-strong); box-shadow: 0 0 0 3px rgba(58,239,208,.14); }
.global-search input { flex: 1; min-width: 0; border: 0; outline: 0; color: var(--color-text); background: transparent; }
.global-search kbd { padding: 3px 6px; border: 1px solid var(--color-border); border-radius: 6px; color: var(--color-text-tertiary); font-size:12px; background: var(--color-surface-soft); }
.top-actions { display: flex; gap: 8px; }
.top-actions button, .mobile-menu { position: relative; width: 38px; height: 38px; display: grid; place-items: center; border: 1px solid var(--color-border); border-radius: 12px; color: var(--linsy-immersive); background: white; cursor: pointer; transition: var(--motion); }
.top-actions button:hover { border-color: rgba(0,88,109,.25); color: var(--linsy-immersive-deep); background: var(--linsy-vitality-soft); transform: translateY(-1px); box-shadow: 0 7px 16px rgba(0,88,109,.09); }
.top-actions button>.el-icon { position: static; width: 18px; height: 18px; color: currentColor; font-size: 18px; background: transparent; }
.top-actions .action-dot { position: absolute; top: 7px; right: 8px; width: 7px; height: 7px; box-sizing: border-box; border: 2px solid white; border-radius: 50%; background: var(--color-danger); }
.top-actions .action-badge { position: absolute; top: -5px; right: -5px; min-width: 18px; padding: 2px 4px; box-sizing: border-box; border: 2px solid var(--color-bg); border-radius: 10px; color: white; font-size:11px; line-height: 14px; text-align: center; background: var(--color-purple); }
.mobile-menu { display: none; }
.page { min-height: calc(100vh - 72px); }
.backdrop { display: none; }
.profile-copy span, .profile-copy small { font-size: 12px; }.profile-copy strong { font-size: 15px; }.nav-caption { font-size: 11px; }.nav-item { min-height: 46px; font-size: 14px; }.sidebar-footer button { font-size: 14px; }.breadcrumb { font-size: 14px; }.breadcrumb em { font-size: 13px; }.global-search input { font-size: 14px; }
@media (max-width: 1120px) {
  .platform-shell { grid-template-columns: 1fr; }
  .workspace { grid-column: 1; }
  .sidebar { transform: translateX(-105%); box-shadow: var(--shadow-float); transition: transform var(--motion); }
  .sidebar.is-open { transform: translateX(0); }
  .mobile-menu { display: grid; }
  .backdrop { position: fixed; inset: 0; z-index: 25; display: block; border: 0; background: rgba(0,34,42,.28); backdrop-filter: blur(2px); }
}
@media (max-width: 720px) {
  .topbar { height: 64px; gap: 10px; padding: 0 16px; }
  .breadcrumb { display: none; }
  .global-search { width: auto; flex: 1; margin-left: 0; }
  .global-search kbd, .top-actions button:first-child, .top-actions button:last-child { display: none; }
  .page { min-height: calc(100vh - 64px); }
}
</style>
