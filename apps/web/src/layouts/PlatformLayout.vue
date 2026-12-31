<template>
  <div class="platform-shell" :class="{ 'sidebar-collapsed': railMode }" :style="shellStyle">
    <aside class="sidebar" :class="{ 'is-open': mobileOpen, 'is-collapsed': railMode }">
      <!-- Brand Header: aligned strictly to 60px topbar height -->
      <div class="sidebar-header">
        <button type="button" class="brand" @click="go('/')">
          <span class="brand-mark" aria-hidden="true">
            <img src="/brand/linsy-insight-mark-clean.png" alt="林氏智鉴" />
          </span>
          <span v-if="!railMode" class="brand-copy">
            <strong>林氏智鉴</strong>
            <small>审监平台 V2</small>
          </span>
        </button>

        <button
          v-if="!railMode"
          type="button"
          class="header-collapse desktop-only"
          aria-label="收起侧边栏"
          title="收起侧边栏"
          @click="toggleSidebar"
        >
          <el-icon :size="16"><Fold /></el-icon>
        </button>
      </div>

      <!-- Expanded Navigation: Clean Module Groups + Tree Connector Guide -->
      <nav v-if="!railMode" class="nav" aria-label="平台主导航">
        <div class="nav-list">
          <section
            v-for="group in menuGroups"
            :key="group.label"
            class="nav-group"
            :class="{ 'is-open': openGroups.has(group.label), 'has-active': isGroupActive(group) }"
          >
            <button
              class="group-trigger"
              type="button"
              :aria-expanded="openGroups.has(group.label)"
              @click="toggleGroup(group.label)"
            >
              <span class="group-icon">
                <el-icon :size="16"><component :is="group.icon" /></el-icon>
              </span>
              <span class="group-label">{{ group.label }}</span>
              <span v-if="isGroupActive(group) && !openGroups.has(group.label)" class="group-dot" aria-hidden="true"></span>
              <el-icon class="group-arrow" :size="12"><ArrowDown /></el-icon>
            </button>

            <div class="group-body">
              <div class="group-children">
                <button
                  v-for="item in group.items"
                  :key="item.path || item.label"
                  class="nav-item"
                  :class="{ active: isMenuActive(item) }"
                  type="button"
                  @click="selectMenu(item)"
                >
                  <span class="nav-indicator" aria-hidden="true"></span>
                  <span class="nav-label">{{ item.label }}</span>
                  <i v-if="item.badge" class="nav-badge">{{ item.badge }}</i>
                </button>
              </div>
            </div>
          </section>
        </div>
      </nav>

      <!-- Collapsed Rail Navigation: 1 Icon per Module + Floating Submenu Popover -->
      <nav v-else class="rail-nav" aria-label="平台精简导航">
        <el-popover
          v-for="group in menuGroups"
          :key="group.label"
          placement="right-start"
          trigger="hover"
          :width="216"
          :offset="14"
          :show-after="80"
          :hide-after="120"
          popper-class="rail-submenu-popover"
        >
          <template #reference>
            <button
              type="button"
              class="rail-group-btn"
              :class="{ active: isGroupActive(group) }"
              :aria-label="group.label"
              @click="go(group.items[0]?.path || '/')"
            >
              <el-icon :size="19"><component :is="group.icon" /></el-icon>
              <span v-if="isGroupActive(group)" class="rail-active-bar" aria-hidden="true"></span>
            </button>
          </template>

          <div class="rail-popover-content">
            <div class="rail-popover-title">
              <el-icon :size="14"><component :is="group.icon" /></el-icon>
              <span>{{ group.label }}</span>
            </div>
            <div class="rail-popover-list">
              <button
                v-for="item in group.items"
                :key="item.path || item.label"
                type="button"
                class="rail-popover-item"
                :class="{ active: isMenuActive(item) }"
                @click="selectMenu(item)"
              >
                <span>{{ item.label }}</span>
                <el-icon v-if="isMenuActive(item)" :size="13"><ArrowRight /></el-icon>
              </button>
            </div>
          </div>
        </el-popover>
      </nav>

      <!-- Compact Utility Footer -->
      <div class="sidebar-footer" :class="{ 'is-rail': railMode }">
        <template v-if="!railMode">
          <div class="footer-tools">
            <button
              type="button"
              class="footer-tool-btn"
              :title="allGroupsExpanded ? '收起非当前分组' : '展开全部导航分组'"
              @click="toggleAllGroups"
            >
              <el-icon :size="15"><component :is="allGroupsExpanded ? FolderRemove : FolderOpened" /></el-icon>
              <span>{{ allGroupsExpanded ? '收起分组' : '展开全部' }}</span>
            </button>
            <button type="button" class="footer-tool-btn" title="帮助与快捷键" @click="openHelp">
              <el-icon :size="15"><QuestionFilled /></el-icon>
              <span>帮助</span>
            </button>
            <button type="button" class="footer-tool-btn danger" title="退出登录" @click="signOut">
              <el-icon :size="15"><SwitchButton /></el-icon>
              <span>退出</span>
            </button>
          </div>
        </template>
        <template v-else>
          <el-tooltip content="展开侧边栏" placement="right" :show-after="120">
            <button type="button" class="rail-util-btn" aria-label="展开侧边栏" @click="toggleSidebar">
              <el-icon :size="17"><Expand /></el-icon>
            </button>
          </el-tooltip>
          <el-tooltip content="帮助与快捷键" placement="right" :show-after="120">
            <button type="button" class="rail-util-btn" aria-label="帮助与快捷键" @click="openHelp">
              <el-icon :size="17"><QuestionFilled /></el-icon>
            </button>
          </el-tooltip>
          <el-tooltip content="退出登录" placement="right" :show-after="120">
            <button type="button" class="rail-util-btn danger" aria-label="退出登录" @click="signOut">
              <el-icon :size="17"><SwitchButton /></el-icon>
            </button>
          </el-tooltip>
        </template>
      </div>
    </aside>

    <button v-if="mobileOpen" class="backdrop" aria-label="关闭菜单" @click="mobileOpen = false"></button>

    <div class="workspace">
      <header class="topbar">
        <div class="topbar-left">
          <button
            v-if="railMode"
            class="sidebar-toggle"
            type="button"
            aria-label="展开导航"
            title="展开导航"
            @click="toggleSidebar"
          >
            <el-icon :size="18"><Expand /></el-icon>
          </button>
          <button class="mobile-menu" type="button" aria-label="打开菜单" @click="mobileOpen = true">
            <el-icon :size="20"><Menu /></el-icon>
          </button>

          <!-- Multi-level Clickable Breadcrumb -->
          <nav class="breadcrumb" aria-label="当前位置">
            <template v-for="(crumb, index) in breadcrumbs" :key="`${crumb.label}-${index}`">
              <el-icon v-if="index > 0" class="crumb-sep" :size="12"><ArrowRight /></el-icon>
              <button
                v-if="crumb.path && index < breadcrumbs.length - 1"
                type="button"
                class="crumb-link"
                :class="{ 'is-home': index === 0 }"
                :title="`前往 ${crumb.label}`"
                @click="go(crumb.path)"
              >
                <el-icon v-if="index === 0" :size="14"><HomeFilled /></el-icon>
                <span>{{ crumb.label }}</span>
              </button>
              <strong v-else class="crumb-current">{{ crumb.label }}</strong>
            </template>
          </nav>
        </div>

        <button
          type="button"
          class="global-search"
          aria-label="打开全局快速搜索"
          @click="commandOpen = true"
        >
          <el-icon :size="15"><Search /></el-icon>
          <span class="search-placeholder">搜索页面、台账、工具或快捷操作…</span>
          <kbd>{{ shortcutLabel }}</kbd>
        </button>

        <div ref="actionsRef" class="top-actions-wrap">
          <div class="top-actions">
            <button
              type="button"
              class="icon-action"
              aria-label="快捷待办"
              title="快捷待办入口"
              :aria-expanded="panel === 'todo'"
              @click="togglePanel('todo')"
            >
              <el-icon :size="17"><Bell /></el-icon>
              <i v-if="todoUnread > 0" class="badge-dot">{{ todoUnread > 99 ? '99+' : todoUnread }}</i>
            </button>
            <button
              type="button"
              class="icon-action"
              aria-label="消息通知"
              title="消息中心"
              :aria-expanded="panel === 'message'"
              @click="togglePanel('message')"
            >
              <el-icon :size="17"><ChatDotRound /></el-icon>
              <i v-if="messageUnread > 0" class="badge-dot">{{ messageUnread > 99 ? '99+' : messageUnread }}</i>
            </button>
            <button
              type="button"
              class="user-chip"
              :aria-expanded="panel === 'settings'"
              @click="togglePanel('settings')"
            >
              <span class="user-avatar">{{ currentName.slice(0, 1) }}</span>
              <span class="user-meta">
                <strong>{{ currentName }}</strong>
                <small>{{ currentProfile }}</small>
              </span>
              <el-icon class="user-caret" :size="12"><ArrowDown /></el-icon>
            </button>
          </div>

          <Transition name="popover-fade">
            <div v-if="panel" class="top-panel" role="dialog" :aria-label="panelTitle">
              <header>
                <strong>{{ panelTitle }}</strong>
                <button type="button" aria-label="关闭" @click="panel = ''"><el-icon><Close /></el-icon></button>
              </header>

              <div v-if="panel === 'todo'" class="panel-body">
                <div class="panel-toolbar">
                  <span>{{ todoItems.length }} 条待办</span>
                  <button v-if="todoUnread" type="button" @click="markPanelRead(todoItems)">全部已读</button>
                </div>
                <p v-if="inboxError" class="panel-empty-hint">{{ inboxError }} <button type="button" @click="loadInbox">重试</button></p>
                <div v-else-if="todoItems.length" class="inbox-list">
                  <button
                    v-for="item in todoItems"
                    :key="item.key"
                    type="button"
                    :class="{ unread: !item.read }"
                    @click="openInboxItem(item)"
                  >
                    <strong>{{ item.title }}</strong>
                    <small>{{ item.detail }}</small>
                  </button>
                </div>
                <p v-else class="panel-empty-hint">暂无需要处理的待办，可通过下方快捷入口进入高频工作台：</p>
                <div class="panel-links">
                  <button v-for="item in quickLinks" :key="item.path" type="button" @click="go(item.path)">
                    <span>{{ item.label }}</span>
                    <el-icon :size="14"><ArrowRight /></el-icon>
                  </button>
                </div>
              </div>

              <div v-else-if="panel === 'message'" class="panel-body">
                <div class="panel-toolbar">
                  <span>{{ messageItems.length }} 条消息</span>
                  <button v-if="messageUnread" type="button" @click="markPanelRead(messageItems)">全部已读</button>
                </div>
                <p v-if="inboxError" class="panel-empty-hint">{{ inboxError }} <button type="button" @click="loadInbox">重试</button></p>
                <div v-else-if="messageItems.length" class="inbox-list">
                  <button
                    v-for="item in messageItems"
                    :key="`msg-${item.key}`"
                    type="button"
                    :class="{ unread: !item.read }"
                    @click="openInboxItem(item)"
                  >
                    <strong>{{ item.title }}</strong>
                    <small>{{ item.detail }}</small>
                  </button>
                </div>
                <p v-else class="panel-empty-hint">当前没有周报风险或模型运行提醒。</p>
                <div class="panel-links">
                  <button type="button" @click="openCommandFromPanel">
                    <span>打开全局检索（{{ shortcutLabel }}）</span>
                    <el-icon :size="14"><ArrowRight /></el-icon>
                  </button>
                </div>
              </div>

              <div v-else class="panel-body">
                <div class="account-summary">
                  <span class="account-avatar">{{ currentName.slice(0, 1) }}</span>
                  <div class="account-info">
                    <span class="account-greeting">{{ greeting }}</span>
                    <strong>{{ currentName }}</strong>
                    <small>{{ currentProfile }}</small>
                  </div>
                </div>
                <div class="panel-links">
                  <button v-if="authStore.can('system:user:read')" type="button" @click="go('/system/users')">
                    <span>用户与权限管理</span>
                    <el-icon :size="14"><ArrowRight /></el-icon>
                  </button>
                  <button v-if="authStore.can('system:config:read')" type="button" @click="go('/system/parameters')">
                    <span>系统参数配置</span>
                    <el-icon :size="14"><ArrowRight /></el-icon>
                  </button>
                  <button type="button" @click="openHelp">
                    <span>帮助与快捷键说明</span>
                    <el-icon :size="14"><ArrowRight /></el-icon>
                  </button>
                  <button type="button" class="danger-link" @click="signOut">
                    <span>退出当前账号</span>
                    <el-icon :size="14"><SwitchButton /></el-icon>
                  </button>
                </div>
              </div>
            </div>
          </Transition>
        </div>
      </header>

      <main class="page">
        <router-view v-slot="{ Component }">
          <Transition name="page-fade" mode="out-in">
            <component :is="Component" />
          </Transition>
        </router-view>
      </main>
    </div>

    <CommandPalette
      :open="commandOpen"
      :items="paletteItems"
      :recent-visits="recentVisits"
      @close="commandOpen = false"
      @navigate="go"
      @clear-recent="clearRecentVisits"
    />

    <Teleport to="body">
      <Transition name="popover-fade">
        <div v-if="helpOpen" class="help-layer" @click.self="helpOpen = false">
          <section class="help-card" role="dialog" aria-modal="true" aria-label="帮助与快捷键">
            <header>
              <div>
                <span class="ui-eyebrow">WORKSPACE GUIDE</span>
                <strong>帮助与快捷键</strong>
              </div>
              <button type="button" aria-label="关闭" @click="helpOpen = false"><el-icon><Close /></el-icon></button>
            </header>
            <div class="help-body">
              <div class="shortcut-grid">
                <div><span>打开全局快速检索与命令面板</span><kbd>{{ shortcutLabel }}</kbd></div>
                <div><span>关闭弹窗、抽屉或下拉面板</span><kbd>ESC</kbd></div>
                <div><span>命令面板内上下切换与打开</span><span><kbd>↑</kbd><kbd>↓</kbd><kbd>↵</kbd></span></div>
              </div>
              <div class="help-notes">
                <p>使用管理员分配的平台账号登录；如忘记密码或账号被锁定，请联系平台管理员重置。</p>
                <p>监察案件正式审批在 OA 中完成，本平台集中展示已同步/导入的案件档案，并在线办理审计业务、线索研判、走访记录及部门台账。</p>
              </div>
            </div>
            <footer>
              <button type="button" class="help-primary" @click="helpOpen = false">我知道了</button>
            </footer>
          </section>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch, type Component } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ArrowDown, ArrowRight, Bell, Briefcase, ChatDotRound, Close, Collection, Connection, Cpu, DataAnalysis, Document,
  DocumentChecked, Expand, Files, Fold, FolderOpened, FolderRemove, Grid, HomeFilled, Menu, Odometer, Operation,
  QuestionFilled, Reading, Search, Setting, SwitchButton, Tools, TrendCharts, User, Warning, Guide
} from '@element-plus/icons-vue'
import CommandPalette, { type PaletteItem, type RecentVisit } from '@/components/common/CommandPalette.vue'
import { inboxRepository, type InboxItem } from '@/api/inbox'
import { authStore } from '@/stores/auth'

const SIDEBAR_STORAGE_KEY = 'linsy.sidebar.collapsed'
const GROUPS_STORAGE_KEY = 'linsy.sidebar.openGroups.v3'
const RECENT_STORAGE_KEY = 'linsy.recent.visits.v1'
const SIDEBAR_EXPANDED = '244px'
const SIDEBAR_COLLAPSED = '68px'

const route = useRoute()
const router = useRouter()
const mobileOpen = ref(false)
const sidebarCollapsed = ref(false)
const isCompactViewport = ref(false)
const isRailViewport = ref(false)
const narrowCollapsed = ref(true)
const commandOpen = ref(false)
const panel = ref<'' | 'todo' | 'message' | 'settings'>('')
const inboxItems = ref<InboxItem[]>([])
const inboxError = ref('')
const TODO_CATEGORIES = new Set(['clue', 'rectification', 'plan'])
const todoItems = computed(() => inboxItems.value.filter(item => TODO_CATEGORIES.has(item.category)))
const messageItems = computed(() => inboxItems.value.filter(item => !TODO_CATEGORIES.has(item.category)))
const todoUnread = computed(() => todoItems.value.filter(item => !item.read).length)
const messageUnread = computed(() => messageItems.value.filter(item => !item.read).length)
async function loadInbox() {
  inboxError.value = ''
  try {
    const response = await inboxRepository.list()
    inboxItems.value = response.data.items || []
  } catch {
    inboxItems.value = []
    inboxError.value = '待办和消息暂时无法加载。'
  }
}
async function openInboxItem(item: InboxItem) {
  try {
    if (!item.read) await inboxRepository.markRead(item.key)
  } catch { /* ignore */ }
  item.read = true
  panel.value = ''
  go(item.path)
}
async function markPanelRead(items: InboxItem[]) {
  for (const item of items.filter(row => !row.read)) {
    try { await inboxRepository.markRead(item.key) } catch { /* ignore */ }
    item.read = true
  }
}
const helpOpen = ref(false)
const actionsRef = ref<HTMLElement | null>(null)
const recentVisits = ref<RecentVisit[]>([])

const isMac = typeof navigator !== 'undefined' && /Mac|iPhone|iPad/i.test(navigator.platform || navigator.userAgent)
const shortcutLabel = isMac ? '⌘ K' : 'Ctrl K'

const railMode = computed(() => {
  if (isCompactViewport.value) return false
  if (isRailViewport.value) return narrowCollapsed.value
  return sidebarCollapsed.value
})
const shellStyle = computed(() => ({
  '--sidebar-width': railMode.value ? SIDEBAR_COLLAPSED : SIDEBAR_EXPANDED,
}))

interface MenuItem {
  label: string
  icon: Component
  badge?: string
  path?: string
  permission?: string
  adminOnly?: boolean
  keywords?: string
}

interface MenuGroup {
  label: string
  role: string
  icon: Component
  items: MenuItem[]
}

interface BreadcrumbItem {
  label: string
  path?: string
}

const allMenuGroups: MenuGroup[] = [
  {
    label: '管理驾驶舱', role: '管理者', icon: Odometer, items: [
      { label: '管理看板', icon: DataAnalysis, path: '/', permission: 'management:dashboard:read', keywords: 'cockpit dashboard 首页 总览' },
      { label: '部门管理台账', icon: Files, path: '/management/department-ledger', permission: 'management:ledger:read', keywords: '矩阵 年度目标 指标' },
      { label: '咨询类工作台账', icon: ChatDotRound, path: '/management/consultation-ledger', permission: 'management:consultation:read', keywords: '咨询 登记' },
      { label: '部门周报概览分析', icon: Document, path: '/management/weekly-overview', permission: 'management:weekly:read', keywords: '周报 邮件 AI 分析' },
      { label: '月度计划', icon: Grid, path: '/management/monthly-plan', permission: 'management:plan:read', keywords: '重点工作 计划 排期' },
    ],
  },
  {
    label: '模型与数据', role: '管理者 / 管理员', icon: Cpu, items: [
      { label: '项目台账', icon: TrendCharts, path: '/models/projects', permission: 'models:project:read', keywords: '模型 SQL 运行' },
      { label: '数据需求台账', icon: Document, path: '/models/data-requirements', permission: 'models:requirement:read', keywords: '取数 需求 交付' },
    ],
  },
  {
    label: '审计业务台账', role: '审计人员', icon: DocumentChecked, items: [
      { label: '审计项目列表', icon: Document, path: '/audit/projects', permission: 'audit:workspace:read', keywords: 'audit 立项 底稿' },
      { label: '审计问题列表', icon: Warning, path: '/audit/issues', permission: 'audit:workspace:read', keywords: '问题 定性 风险' },
      { label: '审计整改台账', icon: Operation, path: '/audit/rectifications', permission: 'audit:workspace:read', keywords: '整改 逾期 闭环' },
      { label: '审计挽损台账', icon: TrendCharts, path: '/audit/recoveries', permission: 'audit:workspace:read', keywords: '挽损 降本 金额' },
      { label: '审计管理看板', icon: DataAnalysis, path: '/audit/dashboard', permission: 'audit:workspace:read', keywords: '审计 看板 统计' },
    ],
  },
  {
    label: '监察业务', role: '监察人员', icon: Briefcase, items: [
      { label: '监察案件台账', icon: Warning, path: '/inspection/cases', permission: 'supervision:workspace:read', keywords: '案件 OA 档案 处罚' },
      { label: '监察管理看板', icon: DataAnalysis, path: '/inspection/dashboard', permission: 'supervision:workspace:read', keywords: '监察 看板' },
      { label: '走访记录', icon: Files, path: '/inspection/visits', permission: 'supervision:workspace:read', keywords: '走访 外出 门店' },
      { label: '举报投诉线索库', icon: Warning, path: '/supervision/clues', permission: 'supervision:workspace:read', keywords: '举报 投诉 线索 研判' },
      { label: '员工画像', icon: User, path: '/supervision/employees', permission: 'supervision:profile:read', keywords: '员工 风险 行为 雷达 画像' },
      { label: '员工轨迹', icon: Guide, path: '/supervision/presence', permission: 'supervision:profile:read', keywords: '轨迹 人日 在园 差旅 标注 台账' },
      { label: '合作商画像', icon: Collection, path: '/supervision/partners', permission: 'supervision:profile:read', keywords: '供应商 经销商 图谱 黑名单 查询库 团伙 反查' },
    ],
  },
  {
    label: '风险管理', role: '全员', icon: Warning, items: [
      { label: '风险类型库', icon: Operation, path: '/risk/categories', permission: 'risk:governance:read', keywords: '风险 分类 目录' },
      { label: '风险覆盖率', icon: DataAnalysis, path: '/risk/coverage', permission: 'risk:governance:read', keywords: '案例 覆盖 看板' },
    ],
  },
  {
    label: '知识库管理', role: '全员维护', icon: Reading, items: [
      { label: '制度库', icon: Collection, path: '/knowledge/policies', permission: 'knowledge:document:read', keywords: '制度 政策 文档 企标 制度编码 原文 PDF' },
      { label: '业务标准库', icon: Document, path: '/knowledge/business-standards', permission: 'knowledge:document:read', keywords: '业务 规范 标准' },
      { label: '工作模板库', icon: Files, path: '/knowledge/work-templates', permission: 'knowledge:document:read', keywords: '模板 报告' },
      { label: '岗位风险标准库', icon: Warning, path: '/knowledge/position-risks', permission: 'knowledge:document:read', keywords: '岗位 风险 标准' },
      { label: '岗位技能库', icon: Grid, path: '/knowledge/position-skills', permission: 'knowledge:document:read', keywords: '技能 申请 需求 岗位 明鉴' },
    ],
  },
  {
    label: '审监报表', role: '全员', icon: DataAnalysis, items: [
      { label: '审监报表', icon: DataAnalysis, path: '/reports', permission: 'reports:catalog:read', keywords: '报表 导出 订阅' },
    ],
  },
  {
    label: '审监工具', role: '全员', icon: Tools, items: [
      { label: '审监工具', icon: Tools, path: '/tools', permission: 'tools:catalog:read', keywords: 'IP PS 发票 竞品 Excel' },
    ],
  },
  {
    label: '系统管理', role: '管理员', icon: Setting, items: [
      { label: '用户管理', icon: User, path: '/system/users', permission: 'system:user:read', keywords: '账号 角色 权限 日志' },
      { label: '岗位风险评估配置', icon: Warning, path: '/system/position-risk', permission: 'system:position-risk:read', keywords: '岗位 风险 配置' },
      { label: '合作商风险评估配置', icon: Collection, path: '/system/partner-risk', permission: 'system:config:read', keywords: '合作商 评估 配置' },
      { label: '员工风险评估配置', icon: Operation, path: '/system/employee-risk', permission: 'system:config:read', keywords: '员工 评估 配置' },
      { label: '系统参数管理', icon: Setting, path: '/system/parameters', permission: 'system:config:read', keywords: '参数 设置' },
      { label: '上线准备中心', icon: Setting, path: '/system/release-readiness', permission: 'release:read', keywords: '上线 检查 演练' },
      { label: '数据同步', icon: Connection, path: '/system/data-sync', adminOnly: true, keywords: 'Oracle MySQL ETL 流水线 轨迹底表 开门 设备 车场' },
    ],
  },
]

const authRequired = import.meta.env.VITE_AUTH_ENABLED !== 'false'

const menuGroups = computed(() =>
  allMenuGroups
    .map(group => ({
      ...group,
      items: group.items.filter(item =>
        !authRequired || (item.adminOnly ? authStore.isPlatformAdmin() : authStore.can(item.permission))
      ),
    }))
    .filter(group => group.items.length > 0)
)

const currentName = computed(() => authStore.state.user?.name || '未登录')
const currentProfile = computed(() => {
  const user = authStore.state.user
  if (!user) return '请先登录'
  return user.roles.map(role => role.name).join(' / ') || user.username
})
const greeting = computed(() => {
  const hour = new Date().getHours()
  if (hour < 12) return '上午好'
  if (hour < 18) return '下午好'
  return '晚上好'
})

const panelTitle = computed(() =>
  panel.value === 'todo' ? '待办与快捷入口' : panel.value === 'message' ? '消息通知' : '账号与设置'
)

const quickLinks = computed(() =>
  [
    { label: '审计整改台账', path: '/audit/rectifications', permission: 'audit:workspace:read' },
    { label: '举报投诉线索库', path: '/supervision/clues', permission: 'supervision:workspace:read' },
    { label: '监察案件档案', path: '/inspection/cases', permission: 'supervision:workspace:read' },
    { label: '月度重点计划', path: '/management/monthly-plan' },
  ].filter(item => !item.permission || !authRequired || authStore.can(item.permission))
)

// Explicit parent mapping for nested & detail routes so every ancestor breadcrumb is clickable
const MODULE_HOME_OVERRIDES: Record<string, string> = {
  '审监工具': '/tools',
  '审监报表': '/reports',
  '管理驾驶舱': '/',
}

const breadcrumbs = computed<BreadcrumbItem[]>(() => {
  const path = route.path
  const moduleName = String(route.meta.module || '工作台')
  const titleName = String(route.meta.title || '')

  const list: BreadcrumbItem[] = [{ label: '审监平台', path: '/' }]

  if (path === '/') {
    list.push({ label: titleName || '管理看板' })
    return list
  }

  const matchedGroup = menuGroups.value.find(group => group.label === moduleName)
  const modulePath = MODULE_HOME_OVERRIDES[moduleName] || matchedGroup?.items[0]?.path || '/'

  // Module level crumb
  if (moduleName && moduleName !== titleName) {
    list.push({ label: moduleName, path: modulePath })
  } else if (moduleName) {
    list.push({ label: moduleName, path: modulePath })
    return list
  }

  // Intermediate parent page for nested/detail workspaces
  if (path.startsWith('/supervision/clues/') && path !== '/supervision/clues') {
    list.push({ label: '举报投诉线索库', path: '/supervision/clues' })
  } else if (path.startsWith('/supervision/employees/') && path !== '/supervision/employees') {
    list.push({ label: '员工画像', path: '/supervision/employees' })
  } else if (path.startsWith('/supervision/presence/') && path !== '/supervision/presence') {
    list.push({ label: '员工轨迹', path: '/supervision/presence' })
  } else if (path.startsWith('/supervision/partners/') && path !== '/supervision/partners') {
    list.push({ label: '合作商画像', path: '/supervision/partners' })
  } else if (path.startsWith('/reports/') && path !== '/reports') {
    // Module already points to /reports as '审监报表', avoid duplicate
  }

  // Current leaf page
  if (titleName && titleName !== list[list.length - 1]?.label) {
    list.push({ label: titleName })
  }

  return list
})

const openGroups = ref<Set<string>>(new Set())

const allGroupsExpanded = computed(() =>
  menuGroups.value.length > 0 && menuGroups.value.every(group => openGroups.value.has(group.label))
)

const paletteItems = computed<PaletteItem[]>(() => {
  const routeItems: PaletteItem[] = menuGroups.value.flatMap(group =>
    group.items
      .filter(item => Boolean(item.path))
      .map(item => ({
        id: item.path!,
        title: item.label,
        subtitle: `${group.label} · ${group.role}`,
        group: group.label,
        path: item.path!,
        icon: item.icon,
        keywords: item.keywords,
        kind: 'route' as const,
      }))
  )

  const actions: PaletteItem[] = [
    {
      id: 'toggle-sidebar',
      title: railMode.value ? '展开左侧导航栏' : '收起左侧导航栏',
      subtitle: '调整工作区可用视图宽度',
      group: '快捷命令',
      icon: railMode.value ? Expand : Fold,
      keywords: 'sidebar collapse expand 侧边栏 导航',
      tag: '视图',
      kind: 'action',
      action: toggleSidebar,
    },
    {
      id: 'open-help',
      title: '查看帮助与键盘快捷键',
      subtitle: '了解审监平台操作说明与快捷方式',
      group: '快捷命令',
      icon: QuestionFilled,
      keywords: 'help shortcut 帮助 快捷键',
      tag: '帮助',
      kind: 'action',
      action: openHelp,
    },
  ]

  return [...routeItems, ...actions]
})

function isMenuActive(item: MenuItem) {
  return item.path === '/' ? route.path === '/' : Boolean(item.path && route.path.startsWith(item.path))
}

function isGroupActive(group: MenuGroup) {
  return group.items.some(item => isMenuActive(item))
}

function findActiveGroupLabel(): string | undefined {
  return menuGroups.value.find(group => isGroupActive(group))?.label
}

function readSidebarPreference() {
  try { return localStorage.getItem(SIDEBAR_STORAGE_KEY) === '1' } catch { return false }
}

function writeSidebarPreference(value: boolean) {
  try { localStorage.setItem(SIDEBAR_STORAGE_KEY, value ? '1' : '0') } catch { /* ignore */ }
}

function readOpenGroups(): Set<string> | null {
  try {
    const raw = localStorage.getItem(GROUPS_STORAGE_KEY)
    if (!raw) return null
    const parsed = JSON.parse(raw)
    if (Array.isArray(parsed)) return new Set(parsed.filter((v): v is string => typeof v === 'string'))
  } catch { /* ignore */ }
  return null
}

function writeOpenGroups(groups: Set<string>) {
  try { localStorage.setItem(GROUPS_STORAGE_KEY, JSON.stringify([...groups])) } catch { /* ignore */ }
}

function readRecentVisits(): RecentVisit[] {
  try {
    const raw = localStorage.getItem(RECENT_STORAGE_KEY)
    if (!raw) return []
    const parsed = JSON.parse(raw)
    return Array.isArray(parsed) ? parsed.slice(0, 8) : []
  } catch {
    return []
  }
}

function recordVisit(path: string, title: string, module: string) {
  if (!path || path === '/login' || !title) return
  const next = [
    { path, title, module, visitedAt: Date.now() },
    ...recentVisits.value.filter(item => item.path !== path),
  ].slice(0, 8)
  recentVisits.value = next
  try { localStorage.setItem(RECENT_STORAGE_KEY, JSON.stringify(next)) } catch { /* ignore */ }
}

function clearRecentVisits() {
  recentVisits.value = []
  try { localStorage.removeItem(RECENT_STORAGE_KEY) } catch { /* ignore */ }
}

function initOpenGroups() {
  const saved = readOpenGroups()
  const active = findActiveGroupLabel()
  if (saved) {
    if (active) saved.add(active)
    openGroups.value = saved
    return
  }
  const defaults = new Set<string>(['管理驾驶舱'])
  if (active) defaults.add(active)
  if (!active && menuGroups.value[0]) defaults.add(menuGroups.value[0].label)
  openGroups.value = defaults
}

function syncViewport() {
  const compact = window.matchMedia('(max-width: 860px)').matches
  const rail = !compact && window.matchMedia('(max-width: 1100px)').matches
  isCompactViewport.value = compact
  if (rail && !isRailViewport.value) narrowCollapsed.value = true
  isRailViewport.value = rail
  if (!compact) mobileOpen.value = false
}

function toggleSidebar() {
  if (isCompactViewport.value) {
    mobileOpen.value = !mobileOpen.value
    return
  }
  if (isRailViewport.value) {
    narrowCollapsed.value = !narrowCollapsed.value
    return
  }
  sidebarCollapsed.value = !sidebarCollapsed.value
}

function toggleGroup(label: string) {
  const copy = new Set(openGroups.value)
  if (copy.has(label)) copy.delete(label)
  else copy.add(label)
  openGroups.value = copy
  writeOpenGroups(copy)
}

function toggleAllGroups() {
  const copy = new Set<string>()
  if (!allGroupsExpanded.value) {
    menuGroups.value.forEach(group => copy.add(group.label))
  } else {
    const active = findActiveGroupLabel()
    if (active) copy.add(active)
  }
  openGroups.value = copy
  writeOpenGroups(copy)
}

function selectMenu(item: MenuItem) {
  if (item.path) router.push(item.path)
  else window.dispatchEvent(new CustomEvent('v2-placeholder', { detail: item.label }))
  mobileOpen.value = false
}

function togglePanel(name: 'todo' | 'message' | 'settings') {
  panel.value = panel.value === name ? '' : name
}

function go(path: string) {
  panel.value = ''
  mobileOpen.value = false
  if (path && route.path !== path) router.push(path)
}

function openHelp() {
  helpOpen.value = true
  panel.value = ''
  mobileOpen.value = false
}

function openCommandFromPanel() {
  panel.value = ''
  commandOpen.value = true
}

async function signOut() {
  panel.value = ''
  await authStore.logout()
  await router.replace('/login')
}

function onGlobalKeydown(event: KeyboardEvent) {
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
    event.preventDefault()
    panel.value = ''
    helpOpen.value = false
    commandOpen.value = !commandOpen.value
    return
  }
  if (event.key === 'Escape') {
    if (panel.value) panel.value = ''
    if (helpOpen.value) helpOpen.value = false
    if (mobileOpen.value) mobileOpen.value = false
  }
}

function onDocumentClick(event: MouseEvent) {
  if (!panel.value) return
  const target = event.target as Node | null
  if (actionsRef.value && target && !actionsRef.value.contains(target)) {
    panel.value = ''
  }
}

watch(sidebarCollapsed, value => writeSidebarPreference(value))

watch(
  () => route.path,
  () => {
    panel.value = ''
    const active = findActiveGroupLabel()
    if (active && !openGroups.value.has(active)) {
      const copy = new Set(openGroups.value)
      copy.add(active)
      openGroups.value = copy
      writeOpenGroups(copy)
    }
    recordVisit(route.path, String(route.meta.title || ''), String(route.meta.module || '工作台'))
  }
)

onMounted(() => {
  sidebarCollapsed.value = readSidebarPreference()
  recentVisits.value = readRecentVisits()
  initOpenGroups()
  recordVisit(route.path, String(route.meta.title || ''), String(route.meta.module || '工作台'))
  syncViewport()
  void loadInbox()
  window.addEventListener('resize', syncViewport)
  window.addEventListener('keydown', onGlobalKeydown)
  document.addEventListener('click', onDocumentClick)
})

onUnmounted(() => {
  window.removeEventListener('resize', syncViewport)
  window.removeEventListener('keydown', onGlobalKeydown)
  document.removeEventListener('click', onDocumentClick)
})
</script>

<style scoped>
.platform-shell {
  display: grid;
  grid-template-columns: var(--sidebar-width) minmax(0, 1fr);
  min-height: 100vh;
  transition: grid-template-columns 220ms var(--ease-out);
}

/* ── Redesigned Modern Soft Sidebar ── */
.sidebar {
  position: fixed;
  inset: 0 auto 0 0;
  z-index: var(--z-sidebar);
  width: var(--sidebar-width);
  display: flex;
  flex-direction: column;
  background: var(--color-surface);
  border-right: 1px solid var(--color-border);
  box-shadow: 1px 0 14px rgba(16, 42, 48, 0.035);
  transition: width 220ms var(--ease-out), transform 220ms var(--ease-out);
}

/* Brand Header: aligned strictly to 60px topbar */
.sidebar-header {
  height: var(--topbar-height);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 0 12px 0 14px;
  border-bottom: 1px solid var(--color-border);
  flex-shrink: 0;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
  padding: 4px 2px;
  border: 0;
  background: transparent;
  text-align: left;
  cursor: pointer;
}

.brand-mark {
  width: 34px;
  height: 34px;
  display: grid;
  flex: 0 0 34px;
  place-items: center;
  overflow: hidden;
  border: 1px solid rgba(0, 88, 109, 0.14);
  border-radius: 10px;
  background: linear-gradient(145deg, #ffffff 0%, #eff7f8 100%);
  box-shadow: 0 2px 6px rgba(0, 88, 109, 0.08);
}

.brand-mark img {
  width: 26px;
  height: 26px;
  display: block;
  object-fit: contain;
}

.brand-copy {
  min-width: 0;
  overflow: hidden;
}

.brand-copy strong {
  display: block;
  color: var(--color-text);
  font-size: 15px;
  font-weight: var(--weight-semibold);
  letter-spacing: 0.04em;
  line-height: 1.2;
  white-space: nowrap;
}

.brand-copy small {
  display: block;
  margin-top: 2px;
  color: var(--color-text-tertiary);
  font-size: 12px;
  line-height: 1;
  white-space: nowrap;
}

.header-collapse {
  width: 30px;
  height: 30px;
  display: grid;
  place-items: center;
  flex-shrink: 0;
  border: 1px solid transparent;
  border-radius: 8px;
  color: var(--color-text-tertiary);
  background: transparent;
  cursor: pointer;
  transition: background-color var(--motion-fast), color var(--motion-fast), border-color var(--motion-fast);
}

.header-collapse:hover {
  border-color: var(--color-border);
  color: var(--linsy-immersive);
  background: var(--color-surface-soft);
}

/* Expanded Navigation Tree */
.nav {
  flex: 1;
  overflow-y: auto;
  overflow-x: hidden;
  padding: 12px 10px 14px;
}

.nav-list {
  display: grid;
  gap: 3px;
}

.nav-group {
  border-radius: 10px;
}

.group-trigger {
  width: 100%;
  height: 38px;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 10px;
  border: 0;
  border-radius: 9px;
  color: var(--color-text-secondary);
  font-size: 13px;
  font-weight: var(--weight-medium);
  text-align: left;
  background: transparent;
  cursor: pointer;
  transition: background-color var(--motion-fast), color var(--motion-fast);
}

.group-trigger:hover {
  color: var(--color-text);
  background: var(--color-surface-soft);
}

.nav-group.has-active .group-trigger {
  color: var(--linsy-immersive-deep);
  font-weight: var(--weight-semibold);
}

.group-icon {
  width: 26px;
  height: 26px;
  display: grid;
  place-items: center;
  flex-shrink: 0;
  border-radius: 7px;
  color: var(--color-text-tertiary);
  background: transparent;
  transition: background-color var(--motion-fast), color var(--motion-fast);
}

.group-trigger:hover .group-icon {
  color: var(--linsy-immersive);
}

.nav-group.has-active .group-icon {
  color: var(--linsy-immersive);
  background: var(--linsy-immersive-soft);
}

.group-label {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.group-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--linsy-vitality-strong);
  flex-shrink: 0;
}

.group-arrow {
  color: var(--color-text-tertiary);
  transition: transform 200ms var(--ease-out);
  flex-shrink: 0;
}

.nav-group:not(.is-open) .group-arrow {
  transform: rotate(-90deg);
}

/* Smooth CSS Grid Accordion */
.group-body {
  display: grid;
  grid-template-rows: 0fr;
  transition: grid-template-rows 200ms var(--ease-out);
}

.nav-group.is-open .group-body {
  grid-template-rows: 1fr;
}

.group-children {
  overflow: hidden;
  margin: 0 0 0 22px;
  padding: 2px 0 4px 10px;
  border-left: 1.5px solid #e5eeec;
}

.nav-group:not(.is-open) .group-children {
  padding-top: 0;
  padding-bottom: 0;
  border-left-color: transparent;
}

.nav-item {
  position: relative;
  width: 100%;
  height: 34px;
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 2px 0;
  padding: 0 10px;
  border: 0;
  border-radius: 8px;
  color: var(--color-text-secondary);
  font-size: 13px;
  font-weight: var(--weight-regular);
  text-align: left;
  background: transparent;
  cursor: pointer;
  transition: background-color var(--motion-fast), color var(--motion-fast);
}

.nav-item:hover {
  color: var(--linsy-immersive);
  background: var(--color-surface-soft);
}

.nav-item.active {
  color: var(--linsy-immersive-deep);
  font-weight: var(--weight-medium);
  background: linear-gradient(90deg, rgba(0, 88, 109, 0.09) 0%, rgba(58, 239, 208, 0.1) 100%);
}

.nav-indicator {
  position: absolute;
  left: -11.5px;
  top: 7px;
  bottom: 7px;
  width: 2.5px;
  border-radius: 2px;
  background: transparent;
  transition: background-color var(--motion-fast);
}

.nav-item.active .nav-indicator {
  background: var(--linsy-immersive);
}

.nav-label {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.nav-badge {
  margin-left: auto;
  padding: 1px 6px;
  border-radius: 999px;
  color: white;
  font-size: 12px;
  font-style: normal;
  background: var(--color-danger);
}

/* Collapsed Rail Mode */
.sidebar.is-collapsed .sidebar-header {
  justify-content: center;
  padding: 0 10px;
}

.rail-nav {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 14px 10px;
}

.rail-group-btn {
  position: relative;
  width: 44px;
  height: 44px;
  display: grid;
  place-items: center;
  border: 1px solid transparent;
  border-radius: 11px;
  color: var(--color-text-secondary);
  background: transparent;
  cursor: pointer;
  transition: background-color var(--motion-fast), color var(--motion-fast), border-color var(--motion-fast);
}

.rail-group-btn:hover {
  color: var(--linsy-immersive);
  background: var(--color-surface-soft);
}

.rail-group-btn.active {
  border-color: rgba(0, 88, 109, 0.16);
  color: var(--linsy-immersive);
  background: var(--linsy-immersive-soft);
}

.rail-active-bar {
  position: absolute;
  left: -10px;
  top: 10px;
  bottom: 10px;
  width: 3px;
  border-radius: 0 3px 3px 0;
  background: var(--linsy-immersive);
}

/* Compact Sidebar Footer */
.sidebar-footer {
  padding: 10px;
  border-top: 1px solid var(--color-border);
  background: var(--color-surface-soft);
  flex-shrink: 0;
}

.footer-tools {
  display: grid;
  grid-template-columns: 1.25fr 0.85fr 0.85fr;
  gap: 4px;
}

.footer-tool-btn {
  height: 34px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  padding: 0 6px;
  border: 1px solid transparent;
  border-radius: 8px;
  color: var(--color-text-secondary);
  font-size: 12px;
  background: transparent;
  white-space: nowrap;
  cursor: pointer;
  transition: background-color var(--motion-fast), color var(--motion-fast), border-color var(--motion-fast);
}

.footer-tool-btn:hover {
  border-color: var(--color-border);
  color: var(--linsy-immersive);
  background: white;
}

.footer-tool-btn.danger:hover {
  border-color: rgba(212, 73, 83, 0.22);
  color: var(--color-danger);
  background: var(--color-danger-soft);
}

.sidebar-footer.is-rail {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 10px 8px;
}

.rail-util-btn {
  width: 40px;
  height: 36px;
  display: grid;
  place-items: center;
  border: 0;
  border-radius: 9px;
  color: var(--color-text-secondary);
  background: transparent;
  cursor: pointer;
  transition: background-color var(--motion-fast), color var(--motion-fast);
}

.rail-util-btn:hover {
  color: var(--linsy-immersive);
  background: white;
}

.rail-util-btn.danger:hover {
  color: var(--color-danger);
  background: var(--color-danger-soft);
}

/* ── Workspace & Topbar ── */
.workspace {
  grid-column: 2;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.topbar {
  position: sticky;
  top: 0;
  z-index: var(--z-sticky);
  height: var(--topbar-height);
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 0 var(--page-inline);
  background: rgba(255, 255, 255, 0.9);
  border-bottom: 1px solid var(--color-border);
  backdrop-filter: blur(14px);
}

.topbar-left {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.sidebar-toggle,
.mobile-menu,
.icon-action {
  position: relative;
  width: 36px;
  height: 36px;
  display: grid;
  place-items: center;
  flex-shrink: 0;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  color: var(--color-text-secondary);
  background: var(--color-surface);
  cursor: pointer;
  transition: border-color var(--motion-fast), color var(--motion-fast), background-color var(--motion-fast);
}

.badge-dot {
  position: absolute;
  top: -4px;
  right: -6px;
  min-width: 16px;
  height: 16px;
  padding: 0 4px;
  border-radius: 999px;
  color: #fff;
  font-size: 12px;
  font-style: normal;
  line-height: 16px;
  background: #cf5b59;
}

.sidebar-toggle:hover,
.mobile-menu:hover,
.icon-action:hover,
.icon-action[aria-expanded='true'] {
  border-color: var(--color-border-strong);
  color: var(--linsy-immersive);
  background: var(--color-surface-soft);
}

/* Interactive Breadcrumb */
.breadcrumb {
  display: flex;
  align-items: center;
  gap: 4px;
  min-width: 0;
  font-size: 13px;
  white-space: nowrap;
}

.crumb-link {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 28px;
  padding: 0 8px;
  border: 0;
  border-radius: 7px;
  color: var(--color-text-secondary);
  font-size: 13px;
  background: transparent;
  cursor: pointer;
  transition: background-color var(--motion-fast), color var(--motion-fast);
}

.crumb-link:hover {
  color: var(--linsy-immersive);
  background: var(--linsy-immersive-soft);
}

.crumb-sep {
  color: var(--color-text-tertiary);
  flex-shrink: 0;
}

.crumb-current {
  padding: 0 6px;
  color: var(--color-text);
  font-size: 13px;
  font-weight: var(--weight-semibold);
  overflow: hidden;
  text-overflow: ellipsis;
}

/* Global Command Search Trigger */
.global-search {
  width: min(360px, 32vw);
  height: 36px;
  display: flex;
  align-items: center;
  gap: 8px;
  margin-left: auto;
  padding: 0 8px 0 12px;
  border: 1px solid var(--color-border);
  border-radius: 9px;
  color: var(--color-text-tertiary);
  background: var(--color-surface-soft);
  cursor: pointer;
  transition: border-color var(--motion-fast), background-color var(--motion-fast), box-shadow var(--motion-fast);
}

.global-search:hover {
  border-color: var(--color-border-strong);
  color: var(--color-text-secondary);
  background: var(--color-surface);
  box-shadow: var(--shadow-xs);
}

.search-placeholder {
  flex: 1;
  min-width: 0;
  text-align: left;
  font-size: 13px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.global-search kbd {
  padding: 2px 6px;
  border: 1px solid var(--color-border);
  border-radius: 5px;
  color: var(--color-text-secondary);
  font-family: var(--font-mono);
  font-size: 12px;
  background: white;
  flex-shrink: 0;
}

/* Topbar Actions & User Chip */
.top-actions-wrap {
  position: relative;
}

.top-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.user-chip {
  height: 36px;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 3px 9px 3px 4px;
  border: 1px solid var(--color-border);
  border-radius: 9px;
  background: var(--color-surface);
  cursor: pointer;
  transition: border-color var(--motion-fast), background-color var(--motion-fast);
}

.user-chip:hover,
.user-chip[aria-expanded='true'] {
  border-color: var(--color-border-strong);
  background: var(--color-surface-soft);
}

.user-avatar {
  width: 26px;
  height: 26px;
  display: grid;
  place-items: center;
  border-radius: 7px;
  color: white;
  font-size: 12px;
  font-weight: var(--weight-semibold);
  background: linear-gradient(135deg, var(--linsy-immersive), #0d7a6c);
}

.user-meta {
  display: grid;
  text-align: left;
  line-height: 1.2;
}

.user-meta strong {
  color: var(--color-text);
  font-size: 12px;
  font-weight: var(--weight-semibold);
  max-width: 92px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.user-meta small {
  color: var(--color-text-tertiary);
  font-size: 12px;
  max-width: 108px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.user-caret {
  color: var(--color-text-tertiary);
}

/* Topbar Popover Panel */
.top-panel {
  position: absolute;
  top: calc(100% + 10px);
  right: 0;
  z-index: var(--z-dropdown);
  width: min(320px, calc(100vw - 24px));
  overflow: hidden;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  box-shadow: var(--shadow-float);
}

.top-panel header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 14px;
  border-bottom: 1px solid var(--color-border);
  background: var(--color-surface-soft);
}

.top-panel header strong {
  font-size: 13px;
  font-weight: var(--weight-semibold);
}

.top-panel header button {
  width: 26px;
  height: 26px;
  display: grid;
  place-items: center;
  border: 0;
  border-radius: 6px;
  color: var(--color-text-secondary);
  background: transparent;
  cursor: pointer;
}

.top-panel header button:hover {
  color: var(--color-text);
  background: var(--color-surface-muted);
}

.panel-body {
  padding: 12px 14px 14px;
}

.panel-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
  color: var(--color-text-secondary);
  font-size: 12px;
}

.panel-toolbar button,
.panel-empty-hint button {
  border: 0;
  color: var(--linsy-immersive);
  background: transparent;
  cursor: pointer;
}

.panel-empty-hint {
  margin: 0 0 10px;
  color: var(--color-text-secondary);
  font-size: 12px;
  line-height: 1.6;
}

.inbox-list {
  display: grid;
  gap: 6px;
  margin-bottom: 12px;
  max-height: 280px;
  overflow: auto;
}

.inbox-list button {
  display: grid;
  gap: 3px;
  padding: 9px 10px;
  border: 1px solid var(--color-border);
  border-radius: 9px;
  text-align: left;
  background: var(--color-surface);
  cursor: pointer;
}

.inbox-list button.unread {
  border-color: rgba(0, 88, 109, 0.22);
  background: rgba(58, 239, 208, 0.08);
}

.inbox-list strong,
.inbox-list small {
  display: block;
}

.inbox-list strong {
  font-size: 12px;
  color: var(--color-text);
}

.inbox-list small {
  color: var(--color-text-tertiary);
  font-size: 12px;
}

.account-summary {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 10px;
  margin-bottom: 10px;
  border: 1px solid var(--color-border);
  border-radius: 10px;
  background: var(--color-surface-soft);
}

.account-avatar {
  width: 40px;
  height: 40px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  border-radius: 10px;
  color: #ffffff;
  font-size: 16px;
  font-weight: var(--weight-semibold);
  line-height: 1;
  background: linear-gradient(135deg, var(--linsy-immersive), #0d7a6c);
  box-shadow: 0 3px 10px rgba(0, 88, 109, 0.2);
}

.account-info {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.account-info .account-greeting,
.account-info strong,
.account-info small {
  display: block;
}

.account-info .account-greeting {
  color: var(--linsy-accent-text);
  font-size: 12px;
  font-weight: var(--weight-semibold);
  line-height: 1.3;
}

.account-info strong {
  color: var(--color-text);
  font-size: 14px;
  line-height: 1.35;
}

.account-info small {
  color: var(--color-text-tertiary);
  font-size: 12px;
  line-height: 1.35;
}

.panel-links {
  display: grid;
  gap: 4px;
}

.panel-links button {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 9px 10px;
  border: 0;
  border-radius: var(--radius-sm);
  color: var(--color-text);
  font-size: 13px;
  text-align: left;
  background: transparent;
  cursor: pointer;
  transition: background-color var(--motion-fast), color var(--motion-fast);
}

.panel-links button:hover {
  color: var(--linsy-immersive);
  background: var(--color-surface-soft);
}

.panel-links .danger-link {
  color: var(--color-danger);
}

.panel-links .danger-link:hover {
  color: var(--color-danger);
  background: var(--color-danger-soft);
}

/* Help Dialog */
.help-layer {
  position: fixed;
  inset: 0;
  z-index: var(--z-command);
  display: grid;
  place-items: center;
  padding: 16px;
  background: rgba(12, 34, 40, 0.38);
  backdrop-filter: blur(4px);
}

.help-card {
  width: min(480px, 100%);
  overflow: hidden;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  background: var(--color-surface);
  box-shadow: var(--shadow-float);
}

.help-card header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  padding: 18px 20px 14px;
  border-bottom: 1px solid var(--color-border);
}

.help-card header strong {
  display: block;
  margin-top: 3px;
  color: var(--color-text);
  font-size: 17px;
}

.help-card header button {
  width: 30px;
  height: 30px;
  display: grid;
  place-items: center;
  border: 1px solid var(--color-border);
  border-radius: 8px;
  color: var(--color-text-secondary);
  background: white;
  cursor: pointer;
}

.help-body {
  padding: 16px 20px;
}

.shortcut-grid {
  display: grid;
  gap: 8px;
  padding: 12px;
  border: 1px solid var(--color-border);
  border-radius: 10px;
  background: var(--color-surface-soft);
}

.shortcut-grid > div {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  font-size: 13px;
  color: var(--color-text);
}

.shortcut-grid kbd {
  display: inline-grid;
  place-items: center;
  min-width: 24px;
  padding: 2px 7px;
  margin-left: 4px;
  border: 1px solid var(--color-border);
  border-radius: 6px;
  color: var(--color-text-secondary);
  font-family: var(--font-mono);
  font-size: 12px;
  background: white;
}

.help-notes {
  margin-top: 14px;
  display: grid;
  gap: 8px;
}

.help-notes p {
  margin: 0;
  color: var(--color-text-secondary);
  font-size: 13px;
  line-height: 1.65;
}

.help-card footer {
  display: flex;
  justify-content: flex-end;
  padding: 12px 20px;
  border-top: 1px solid var(--color-border);
  background: var(--color-surface-soft);
}

.help-primary {
  height: 36px;
  padding: 0 18px;
  border: 0;
  border-radius: var(--radius-sm);
  color: white;
  font-size: 13px;
  font-weight: var(--weight-medium);
  background: var(--linsy-immersive);
  cursor: pointer;
}

.help-primary:hover {
  background: var(--linsy-immersive-hover);
}

.mobile-menu {
  display: none;
}

.page {
  flex: 1;
  min-height: calc(100vh - var(--topbar-height));
}

.backdrop {
  display: none;
}

.popover-fade-enter-active,
.popover-fade-leave-active {
  transition: opacity 140ms ease, transform 160ms var(--ease-out);
}

.popover-fade-enter-from,
.popover-fade-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

@media (max-width: 1100px) {
  .user-meta,
  .global-search kbd {
    display: none;
  }

  .global-search {
    width: min(240px, 28vw);
  }
}

@media (max-width: 860px) {
  .platform-shell,
  .platform-shell.sidebar-collapsed {
    grid-template-columns: 1fr;
  }

  .workspace {
    grid-column: 1;
  }

  .sidebar,
  .sidebar.is-collapsed {
    width: 260px;
    transform: translateX(-105%);
    box-shadow: var(--shadow-float);
  }

  .sidebar.is-open {
    transform: translateX(0);
  }

  .sidebar-toggle,
  .desktop-only {
    display: none !important;
  }

  .mobile-menu {
    display: grid;
  }

  .backdrop {
    position: fixed;
    inset: 0;
    z-index: 25;
    display: block;
    border: 0;
    background: rgba(12, 34, 40, 0.3);
    backdrop-filter: blur(2px);
  }
}

@media (max-width: 760px) {
  .topbar {
    gap: 10px;
    padding: 0 14px;
  }

  .breadcrumb,
  .user-meta,
  .user-caret,
  .global-search kbd {
    display: none;
  }

  .global-search {
    width: auto;
    flex: 1;
    margin-left: 0;
  }

  .user-chip {
    padding: 3px;
  }

  .icon-action:first-child {
    display: none;
  }
}
</style>

<!-- Global styles for Teleported Rail Submenu Popover -->
<style>
.rail-submenu-popover.el-popper {
  padding: 8px !important;
  border: 1px solid var(--color-border) !important;
  border-radius: 12px !important;
  box-shadow: var(--shadow-float) !important;
}

.rail-popover-title {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 6px 8px 8px;
  margin-bottom: 4px;
  border-bottom: 1px solid var(--color-border);
  color: var(--color-text);
  font-size: 12px;
  font-weight: 600;
}

.rail-popover-title .el-icon {
  color: var(--linsy-immersive);
}

.rail-popover-list {
  display: grid;
  gap: 2px;
}

.rail-popover-item {
  width: 100%;
  height: 34px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 10px;
  border: 0;
  border-radius: 8px;
  color: var(--color-text-secondary);
  font-size: 13px;
  text-align: left;
  background: transparent;
  cursor: pointer;
  transition: background-color 120ms ease, color 120ms ease;
}

.rail-popover-item:hover {
  color: var(--linsy-immersive);
  background: var(--color-surface-soft);
}

.rail-popover-item.active {
  color: var(--linsy-immersive-deep);
  font-weight: 600;
  background: var(--linsy-immersive-soft);
}
</style>
