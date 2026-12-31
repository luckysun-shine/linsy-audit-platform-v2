import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { authStore } from '@/stores/auth'

const children: RouteRecordRaw[] = [
  { path: '', name: 'management-dashboard', component: () => import('@/views/cockpit/ManagementDashboard.vue'), meta: { title: '管理看板', module: '管理驾驶舱', permission: 'management:dashboard:read' } },
  { path: 'management/department-ledger', name: 'department-ledger', component: () => import('@/views/management/DepartmentLedgerMatrix.vue'), meta: { title: '部门管理台账', module: '管理驾驶舱', permission: 'management:ledger:read' } },
  { path: 'management/consultation-ledger', name: 'consultation-ledger', component: () => import('@/views/consultation/ConsultationLedger.vue'), meta: { title: '咨询类工作台账', module: '管理驾驶舱', permission: 'management:consultation:read' } },
  { path: 'management/weekly-overview', name: 'weekly-overview', component: () => import('@/views/management/WeeklyReportOverview.vue'), meta: { title: '部门周报概览分析', module: '管理驾驶舱', permission: 'management:weekly:read' } },
  { path: 'management/monthly-plan', name: 'monthly-plan', component: () => import('@/views/management/MonthlyPlan.vue'), meta: { title: '月度计划', module: '管理驾驶舱', permission: 'management:plan:read' } },

  { path: 'system/users', name: 'users', component: () => import('@/views/system/UserAccessManagement.vue'), meta: { title: '用户管理', module: '系统管理', permission: 'system:user:read' } },
  { path: 'system/position-risk', name: 'position-risk-config', component: () => import('@/views/system/SystemManagement.vue'), props: { mode: 'position' }, meta: { title: '岗位风险评估配置', module: '系统管理', permission: 'system:position-risk:read' } },
  { path: 'system/partner-risk', name: 'partner-risk-config', component: () => import('@/views/system/SystemManagement.vue'), props: { mode: 'partner' }, meta: { title: '合作商风险评估配置', module: '系统管理', permission: 'system:config:read' } },
  { path: 'system/employee-risk', name: 'employee-risk-config', component: () => import('@/views/system/SystemManagement.vue'), props: { mode: 'employee' }, meta: { title: '员工风险评估配置', module: '系统管理', permission: 'system:config:read' } },
  { path: 'system/parameters', name: 'system-params', component: () => import('@/views/system/SystemManagement.vue'), props: { mode: 'parameters' }, meta: { title: '系统参数管理', module: '系统管理', permission: 'system:config:read' } },
  { path: 'system/release-readiness', name: 'release-readiness', component: () => import('@/views/system/ReleaseReadiness.vue'), meta: { title: '上线准备中心', module: '系统管理', permission: 'release:read' } },
  { path: 'system/data-sync', name: 'data-sync', component: () => import('@/views/system/DataSync.vue'), meta: { title: '数据同步', module: '系统管理', adminOnly: true } },

  { path: 'models/projects', name: 'model-projects', component: () => import('@/views/models/ModelRegistry.vue'), meta: { title: '项目台账', module: '模型与数据', permission: 'models:project:read' } },
  { path: 'models/data-requirements', name: 'data-requirements', component: () => import('@/views/models/DataRequirementLedger.vue'), meta: { title: '数据需求台账', module: '模型与数据', permission: 'models:requirement:read' } },

  { path: 'audit/projects', name: 'audit-projects', component: () => import('@/views/audit/AuditWorkspace.vue'), props: { mode: 'projects' }, meta: { title: '审计项目列表', module: '审计业务台账', permission: 'audit:workspace:read' } },
  { path: 'audit/issues', name: 'audit-issues', component: () => import('@/views/audit/AuditWorkspace.vue'), props: { mode: 'issues' }, meta: { title: '审计问题列表', module: '审计业务台账', permission: 'audit:workspace:read' } },
  { path: 'audit/rectifications', name: 'audit-rectifications', component: () => import('@/views/audit/AuditWorkspace.vue'), props: { mode: 'rectifications' }, meta: { title: '审计整改台账', module: '审计业务台账', permission: 'audit:workspace:read' } },
  { path: 'audit/recoveries', name: 'audit-recoveries', component: () => import('@/views/audit/AuditWorkspace.vue'), props: { mode: 'recoveries' }, meta: { title: '审计挽损台账', module: '审计业务台账', permission: 'audit:workspace:read' } },
  { path: 'audit/dashboard', name: 'audit-dashboard', component: () => import('@/views/dashboard/BusinessManagementDashboard.vue'), props: { mode: 'audit' }, meta: { title: '审计管理看板', module: '审计业务台账', permission: 'audit:workspace:read' } },

  { path: 'inspection/cases', name: 'inspection-cases', component: () => import('@/views/inspection/CaseWorkspace.vue'), meta: { title: '监察案件台账', module: '监察业务', permission: 'supervision:workspace:read' } },
  { path: 'inspection/dashboard', name: 'inspection-dashboard', component: () => import('@/views/dashboard/BusinessManagementDashboard.vue'), props: { mode: 'inspection' }, meta: { title: '监察管理看板', module: '监察业务', permission: 'supervision:workspace:read' } },
  { path: 'inspection/visits', name: 'visits', component: () => import('@/views/inspection/VisitLedger.vue'), meta: { title: '走访记录', module: '监察业务', permission: 'supervision:workspace:read' } },

  { path: 'risk/categories', name: 'risk-categories', component: () => import('@/views/risk/RiskTypeLibrary.vue'), meta: { title: '风险类型库', module: '风险管理', permission: 'risk:governance:read' } },
  { path: 'risk/coverage', name: 'risk-coverage', component: () => import('@/views/risk/CaseRiskCoverageDashboard.vue'), meta: { title: '风险覆盖率', module: '风险管理', permission: 'risk:governance:read' } },

  { path: 'supervision/clues', name: 'clues', component: () => import('@/views/supervision/ClueWorkspace.vue'), meta: { title: '举报投诉线索库', module: '监察业务', permission: 'supervision:workspace:read' } },
  { path: 'supervision/clues/:id', name: 'clue-detail', component: () => import('@/views/supervision/ClueWorkspace.vue'), meta: { title: '线索研判详情', module: '监察业务', permission: 'supervision:workspace:read' } },
  { path: 'supervision/employees', name: 'employee-profiles', component: () => import('@/views/supervision/employee/EmployeePortraitHome.vue'), meta: { title: '员工画像', module: '监察业务', permission:'supervision:profile:read' } },
  { path: 'supervision/employees/monitor-list', redirect: '/supervision/employees' },
  { path: 'supervision/employees/:id', name: 'employee-profile-detail', component: () => import('@/views/supervision/employee/EmployeePortraitDetail.vue'), meta: { title: '员工画像详情', module: '监察业务', permission:'supervision:profile:read' } },
  { path: 'supervision/presence', name: 'employee-presence', component: () => import('@/views/supervision/presence/EmployeeTrajectory.vue'), meta: { title: '员工轨迹', module: '监察业务', permission:'supervision:profile:read' } },
  { path: 'supervision/presence/data-issues', name: 'presence-data-issues', component: () => import('@/views/supervision/presence/PresenceDataIssues.vue'), meta: { title: '轨迹数据问题', module: '监察业务', permission:'supervision:profile:read' } },
  { path: 'supervision/partners', name: 'partner-profiles', component: () => import('@/views/supervision/partner/PartnerQueryLibrary.vue'), meta: { title: '合作商画像', module: '监察业务', permission:'supervision:profile:read' } },
  { path: 'supervision/partners/relation-graph', name: 'partner-relation-graph', component: () => import('@/views/supervision/partner/PartnerRelationGraph.vue'), meta: { title: '合作商关系图谱', module: '监察业务', permission:'supervision:profile:read' } },
  { path: 'supervision/partners/person-search', name: 'partner-person-search', component: () => import('@/views/supervision/partner/PartnerPersonSearch.vue'), meta: { title: '自然人反查', module: '监察业务', permission:'supervision:profile:read' } },
  { path: 'supervision/partners/watchlist', name: 'partner-watchlist', component: () => import('@/views/supervision/partner/PartnerLists.vue'), props: { tab: '关注列表' }, meta: { title: '合作商关注列表', module: '监察业务', permission:'supervision:profile:read' } },
  { path: 'supervision/partners/blacklist', name: 'partner-blacklist', component: () => import('@/views/supervision/partner/PartnerLists.vue'), props: { tab: '黑名单' }, meta: { title: '合作商黑名单', module: '监察业务', permission:'supervision:profile:read' } },
  { path: 'supervision/partners/whitelist', name: 'partner-whitelist', component: () => import('@/views/supervision/partner/PartnerLists.vue'), props: { tab: '白名单' }, meta: { title: '合作商豁免白名单', module: '监察业务', permission:'supervision:profile:read' } },
  { path: 'supervision/partners/clusters', name: 'partner-clusters', component: () => import('@/views/supervision/partner/PartnerClusters.vue'), meta: { title: '合作商关联团伙', module: '监察业务', permission:'supervision:profile:read' } },
  { path: 'supervision/partners/assessment', redirect: '/system/partner-risk' },
  { path: 'supervision/partners/:id', name: 'partner-profile-detail', component: () => import('@/views/supervision/partner/PartnerPortrait.vue'), meta: { title: '合作商画像详情', module: '监察业务', permission:'supervision:profile:read' } },

  { path:'knowledge/policies',name:'policies',component:()=>import('@/views/knowledge/PolicyLibrary.vue'),meta:{title:'制度库',module:'知识库管理',permission:'knowledge:document:read'} },
  { path:'knowledge/business-standards',name:'business-standards',component:()=>import('@/views/knowledge/KnowledgeLibrary.vue'),props:{library:'business-standards'},meta:{title:'业务标准库',module:'知识库管理',permission:'knowledge:document:read'} },
  { path:'knowledge/work-templates',name:'work-templates',component:()=>import('@/views/knowledge/KnowledgeLibrary.vue'),props:{library:'work-templates'},meta:{title:'工作模板库',module:'知识库管理',permission:'knowledge:document:read'} },
  { path:'knowledge/position-risks',name:'position-risk-library',component:()=>import('@/views/knowledge/KnowledgeLibrary.vue'),props:{library:'position-risks'},meta:{title:'岗位风险标准库',module:'知识库管理',permission:'knowledge:document:read'} },
  { path:'knowledge/position-skills',name:'position-skills',component:()=>import('@/views/knowledge/PositionSkillLibrary.vue'),meta:{title:'岗位技能库',module:'知识库管理',permission:'knowledge:document:read'} },

  { path: 'tools', name: 'tool-center', component: () => import('@/views/tools/ToolCenter.vue'), meta: { title: '审监工具', module: '审监工具', permission: 'tools:catalog:read' } },
  { path: 'reports', name: 'reports', component: () => import('@/views/reports/ReportCenter.vue'), meta: { title: '审监报表', module: '审监报表', permission: 'reports:catalog:read' } },
  { path: 'reports/travel-compliance', name: 'travel-compliance', component: () => import('@/views/reports/travel/TravelComplianceLedger.vue'), meta: { title: '全员差旅监管台账', module: '审监报表', permission: 'reports:run:execute' } },
  { path: 'reports/travel-compliance/analysis', name: 'travel-compliance-analysis', component: () => import('@/views/reports/travel/TravelComplianceAnalysis.vue'), meta: { title: '差旅合规监管看板', module: '审监报表', permission: 'reports:run:execute' } },
  { path: 'reports/:reportId', name: 'report-runner', component: () => import('@/views/reports/ReportCenter.vue'), meta: { title: '审监报表详情', module: '审监报表', permission: 'reports:catalog:read' } },
  { path: 'tools/ip-query', name: 'ip-query', component: () => import('@/views/tools/MigratedToolView.vue'), props: { tool:'ip' }, meta: { title:'IP 地址归属地查询', module:'审监工具', permission:'tools:run:execute' } },
  { path: 'tools/ps-check', name: 'ps-check', component: () => import('@/views/tools/MigratedToolView.vue'), props: { tool:'ps' }, meta: { title:'图片 PS 篡改验证', module:'审监工具', permission:'tools:run:execute' } },
  { path: 'tools/competitor-analysis', name: 'competitor-analysis', component: () => import('@/views/tools/MigratedToolView.vue'), props: { tool:'competitor' }, meta: { title:'门店周边竞品分析', module:'审监工具', permission:'tools:run:execute' } },
  { path: 'tools/invoice-red-check', name: 'invoice-red-check', component: () => import('@/views/tools/MigratedToolView.vue'), props: { tool:'invoice' }, meta: { title:'发票真伪与红冲查验', module:'审监工具', permission:'tools:run:execute' } },
  { path: 'tools/excel', name: 'excel-tool', component: () => import('@/views/tools/MigratedToolView.vue'), props: { tool:'excel' }, meta: { title:'Excel 表格整合/拆分', module:'审监工具', permission:'tools:run:execute' } },

  { path: 'models/registry', redirect: '/models/projects' },
  { path: 'management/inquiry-ledger', redirect: '/management/consultation-ledger' }
  ,{ path: 'tools/reports', redirect: '/reports' }
  ,{ path: 'tools/reports/:reportId', redirect: to => `/reports/${String(to.params.reportId)}` }
  ,{ path: '/report/list', redirect: '/reports' }
  ,{ path: '/report/purchase-bom-change', redirect: '/reports/purchase-bom-change' }
  ,{ path: '/report/employee-attendance', redirect: '/reports/employee-attendance' }
  ,{ path: '/report/employee-outing', redirect: '/reports/employee-outing' }
  ,{ path: '/report/vehicle-presence', redirect: '/reports/vehicle-presence' }
  ,{ path: '/report/flexible-office', redirect: '/reports/flexible-office' }
  ,{ path: '/report/employee-makeup-exception', redirect: '/reports/employee-makeup-exception' }
  ,{ path: '/report/dealer-lead', redirect: '/reports/dealer-lead' }
  ,{ path: '/report/dealer-private-outlet', redirect: '/reports/dealer-private-outlet' }
  ,{ path: '/report/dealer-aftersale-transfer', redirect: '/reports/dealer-aftersale-transfer' }
  ,{ path: '/report/product-margin', redirect: '/reports/product-margin' }
  ,{ path: '/report/travel-compliance', redirect: '/reports/travel-compliance' }
  ,{ path: '/report/travel-compliance-analysis', redirect: '/reports/travel-compliance/analysis' }
  ,{ path: 'forbidden', name: 'forbidden', component: () => import('@/views/auth/ForbiddenView.vue'), meta: { title: '无权访问' } }
  ,{ path: ':pathMatch(.*)*', name: 'not-found', component: () => import('@/views/auth/NotFoundView.vue'), meta: { title: '页面不存在' } }
]

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', name: 'login', component: () => import('@/views/auth/LoginView.vue'), meta: { title: '登录' } },
    { path: '/', component: () => import('@/layouts/PlatformLayout.vue'), meta: { requiresAuth: true }, children },
  ],
})

const homeFallbacks: Array<[string, string]> = [
  ['management:dashboard:read', '/'],
  ['audit:workspace:read', '/audit/projects'],
  ['supervision:workspace:read', '/inspection/cases'],
  ['models:project:read', '/models/projects'],
  ['reports:catalog:read', '/reports'],
  ['tools:catalog:read', '/tools'],
  ['risk:governance:read', '/risk/categories'],
  ['system:user:read', '/system/users'],
  ['knowledge:document:read', '/knowledge/policies'],
]

function fallbackHome(excludePath?: string) {
  const next = homeFallbacks.find(([code, path]) => authStore.can(code) && path !== excludePath)
  return next ? next[1] : '/login'
}

router.beforeEach(async (to) => {
  if (import.meta.env.VITE_AUTH_ENABLED === 'false') return true
  if (to.name === 'login') {
    const authenticated = await authStore.restore()
    return authenticated ? { path: String(to.query.redirect || fallbackHome()) } : true
  }
  if (to.matched.some(record => record.meta.requiresAuth)) {
    const authenticated = await authStore.restore()
    if (!authenticated) return { name: 'login', query: { redirect: to.fullPath } }
    if (to.matched.some(record => record.meta.adminOnly) && !authStore.isPlatformAdmin()) {
      return { name: 'forbidden', query: { from: String(to.meta.title || to.path) } }
    }
    const permission = typeof to.meta.permission === 'string' ? to.meta.permission : undefined
    if (!authStore.can(permission)) {
      return { name: 'forbidden', query: { from: String(to.meta.title || to.path) } }
    }
  }
  return true
})

router.afterEach((to, from) => {
  document.title = `${String(to.meta.title || '工作台')} · 林氏智鉴`
  // 仅切换页面路径时回顶；同页改 query（如选项目/筛选项）保持当前滚动位置
  if (to.path !== from.path) {
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }
})

export default router
