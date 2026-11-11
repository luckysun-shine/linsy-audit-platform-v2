import type { DrawerField } from '@/components/ledger/RecordDrawer.vue'
import type { LedgerColumn, LedgerRow, LedgerView } from '@/types/ledger'

export interface LedgerMetric { label: string; value: string; note: string; tone: 'blue' | 'green' | 'orange' | 'purple' }
export interface LedgerModuleConfig {
  eyebrow: string
  title: string
  description: string
  ledgerTitle: string
  ledgerSubtitle: string
  searchPlaceholder: string
  metrics: LedgerMetric[]
  views: LedgerView[]
  columns: LedgerColumn[]
  fields: DrawerField[]
  rows: LedgerRow[]
}

const taskStatus = [
  { label: '正常推进', value: 'active', tone: 'success' as const },
  { label: '待处理', value: 'pending', tone: 'info' as const },
  { label: '存在风险', value: 'risk', tone: 'warning' as const },
  { label: '已逾期', value: 'overdue', tone: 'danger' as const },
  { label: '已完成', value: 'done', tone: 'neutral' as const }
]
const userStatus = [
  { label: '正常', value: 'active', tone: 'success' as const },
  { label: '待激活', value: 'pending', tone: 'warning' as const },
  { label: '已停用', value: 'disabled', tone: 'neutral' as const }
]

export const ledgerModules: Record<string, LedgerModuleConfig> = {
  department: {
    eyebrow: 'MANAGEMENT LEDGER', title: '部门管理台账', description: '统一记录部门重点工作、风险事项和协同进展，数据实时沉淀并形成统计口径。', ledgerTitle: '管理事项清单', ledgerSubtitle: '双击可编辑字段，点击记录进入详情', searchPlaceholder: '搜索事项名称、部门或负责人',
    metrics: [
      { label: '本月事项', value: '36', note: '较上月新增 8 项', tone: 'blue' }, { label: '按期完成率', value: '87.5%', note: '同比提升 4.2%', tone: 'green' },
      { label: '风险事项', value: '6', note: '其中高风险 2 项', tone: 'orange' }, { label: '跨部门协同', value: '12', note: '涉及 7 个部门', tone: 'purple' }
    ],
    views: [{ label: '全部事项', value: 'all', count: 6 }, { label: '正常推进', value: 'active', count: 2 }, { label: '风险关注', value: 'risk', count: 1 }, { label: '已逾期', value: 'overdue', count: 1 }],
    columns: [
      { key: 'code', label: '事项编号', width: 110, sortable: true }, { key: 'name', label: '事项名称', minWidth: 220, sortable: true, editable: true },
      { key: 'department', label: '责任部门', width: 130, editable: true }, { key: 'owner', label: '负责人', type: 'person', width: 110, editable: true },
      { key: 'status', label: '状态', type: 'status', width: 100, editable: true, options: taskStatus }, { key: 'progress', label: '完成进度', type: 'progress', width: 120, sortable: true },
      { key: 'dueDate', label: '计划完成日', type: 'date', width: 120, sortable: true, editable: true }, { key: 'updatedAt', label: '最近更新', width: 120, sortable: true }
    ],
    fields: [
      { key: 'name', label: '事项名称', required: true, wide: true, placeholder: '请输入管理事项名称' }, { key: 'department', label: '责任部门', required: true, placeholder: '请选择责任部门' },
      { key: 'owner', label: '负责人', required: true, placeholder: '请输入负责人' }, { key: 'status', label: '当前状态', options: taskStatus }, { key: 'dueDate', label: '计划完成日', type: 'date' },
      { key: 'description', label: '事项说明', wide: true, multiline: true, placeholder: '说明工作目标、交付标准及协同要求' }
    ],
    rows: [
      { id: 1, code: 'GL2026-041', name: '审监平台 V2 建设与历史数据迁移', department: '审计监察部', owner: '林智远', status: 'active', progress: 68, dueDate: '2026-12-20', updatedAt: '今天 10:26' },
      { id: 2, code: 'GL2026-039', name: '经销商返利政策执行专项复盘', department: '渠道运营中心', owner: '李明', status: 'risk', progress: 45, dueDate: '2026-11-18', updatedAt: '今天 09:42' },
      { id: 3, code: 'GL2026-035', name: '供应商准入资料完整性整改', department: '采购中心', owner: '陈立', status: 'pending', progress: 30, dueDate: '2026-11-25', updatedAt: '昨天 17:10' },
      { id: 4, code: 'GL2026-032', name: '员工差旅费用制度宣导', department: '人力行政中心', owner: '王倩', status: 'active', progress: 76, dueDate: '2026-11-15', updatedAt: '昨天 15:36' },
      { id: 5, code: 'GL2026-028', name: '产品毛利监测模型优化', department: '财务中心', owner: '周敏', status: 'overdue', progress: 52, dueDate: '2026-10-30', updatedAt: '10月30日' },
      { id: 6, code: 'GL2026-024', name: '廉洁风险岗位清单年度更新', department: '审计监察部', owner: '何静', status: 'done', progress: 100, dueDate: '2026-10-25', updatedAt: '10月25日' }
    ]
  },
  inquiry: {
    eyebrow: 'INQUIRY LEDGER', title: '质询台账', description: '对重点异常和管理问题发起质询，跟踪回复、复核与关闭全过程。', ledgerTitle: '质询事项清单', ledgerSubtitle: '统一管理质询发起、业务回复和审监复核', searchPlaceholder: '搜索质询编号、主题或被质询部门',
    metrics: [
      { label: '本月发起', value: '18', note: '同比增加 3 项', tone: 'blue' }, { label: '待回复', value: '5', note: '今日到期 2 项', tone: 'orange' },
      { label: '平均响应', value: '1.8天', note: '较上月缩短 0.4 天', tone: 'green' }, { label: '已关闭', value: '42', note: '年度累计', tone: 'purple' }
    ],
    views: [{ label: '全部质询', value: 'all', count: 5 }, { label: '待回复', value: 'pending', count: 2 }, { label: '复核中', value: 'active', count: 1 }, { label: '已逾期', value: 'overdue', count: 1 }],
    columns: [
      { key: 'code', label: '质询编号', width: 120, sortable: true }, { key: 'name', label: '质询主题', minWidth: 230, editable: true },
      { key: 'department', label: '被质询部门', width: 140, editable: true }, { key: 'owner', label: '发起人', type: 'person', width: 110 },
      { key: 'status', label: '状态', type: 'status', width: 100, editable: true, options: taskStatus }, { key: 'replyOwner', label: '回复负责人', type: 'person', width: 120, editable: true },
      { key: 'dueDate', label: '回复截止日', type: 'date', width: 120, sortable: true, editable: true }, { key: 'updatedAt', label: '最近动态', width: 120 }
    ],
    fields: [
      { key: 'name', label: '质询主题', required: true, wide: true, placeholder: '请简要概括质询事项' }, { key: 'department', label: '被质询部门', required: true }, { key: 'replyOwner', label: '回复负责人', required: true },
      { key: 'dueDate', label: '回复截止日', type: 'date', required: true }, { key: 'status', label: '状态', options: taskStatus }, { key: 'description', label: '质询内容与依据', wide: true, multiline: true, placeholder: '说明异常事实、数据依据和需要回复的问题' }
    ],
    rows: [
      { id: 11, code: 'ZX2026-018', name: '经销商返利核算差异原因说明', department: '渠道运营中心', owner: '何静', status: 'pending', replyOwner: '李明', dueDate: '2026-11-05', updatedAt: '今天 11:03' },
      { id: 12, code: 'ZX2026-017', name: '产品毛利异常波动整改计划', department: '财务中心', owner: '周敏', status: 'active', replyOwner: '赵凯', dueDate: '2026-11-08', updatedAt: '今天 09:18' },
      { id: 13, code: 'ZX2026-015', name: '供应商重复准入资料核实', department: '采购中心', owner: '陈立', status: 'overdue', replyOwner: '孙蕾', dueDate: '2026-10-31', updatedAt: '昨天 16:40' },
      { id: 14, code: 'ZX2026-012', name: '差旅报销附件缺失情况说明', department: '人力行政中心', owner: '王倩', status: 'pending', replyOwner: '郭琳', dueDate: '2026-11-10', updatedAt: '11月01日' },
      { id: 15, code: 'ZX2026-009', name: '门店竞品信息采集合规复核', department: '零售运营中心', owner: '李明', status: 'done', replyOwner: '吴凡', dueDate: '2026-10-28', updatedAt: '10月28日' }
    ]
  },
  audit: {
    eyebrow: 'AUDIT BUSINESS', title: '审计项目台账', description: '覆盖立项、执行、问题发现、整改跟踪、挽损与结项的审计项目全生命周期。', ledgerTitle: '审计项目列表', ledgerSubtitle: '项目状态与问题整改数据实时联动', searchPlaceholder: '搜索项目编码、名称、负责人或被审计单位',
    metrics: [
      { label: '执行中项目', value: '12', note: '本月新立项 3 个', tone: 'blue' }, { label: '发现问题', value: '86', note: '高风险问题 9 个', tone: 'orange' },
      { label: '整改完成率', value: '81.6%', note: '逾期整改 7 项', tone: 'green' }, { label: '实际挽损', value: '328.6万', note: '年度目标完成 78%', tone: 'purple' }
    ],
    views: [{ label: '全部项目', value: 'all', count: 5 }, { label: '执行中', value: 'active', count: 2 }, { label: '存在风险', value: 'risk', count: 1 }, { label: '已结项', value: 'done', count: 2 }],
    columns: [
      { key: 'code', label: '项目编码', width: 120, sortable: true }, { key: 'name', label: '项目名称', minWidth: 230, editable: true },
      { key: 'projectType', label: '项目类型', width: 110, editable: true }, { key: 'department', label: '被审计单位', width: 140, editable: true },
      { key: 'owner', label: '项目负责人', type: 'person', width: 115, editable: true }, { key: 'status', label: '项目状态', type: 'status', width: 100, editable: true, options: taskStatus },
      { key: 'issueCount', label: '问题数', type: 'number', width: 80, sortable: true }, { key: 'progress', label: '整改进度', type: 'progress', width: 120 }, { key: 'dueDate', label: '计划结项日', type: 'date', width: 120, sortable: true }
    ],
    fields: [
      { key: 'name', label: '项目名称', required: true, wide: true, placeholder: '请输入审计项目名称' }, { key: 'projectType', label: '项目类型', required: true, options: [{ label: '专项审计', value: '专项审计' }, { label: '常规审计', value: '常规审计' }, { label: '离任审计', value: '离任审计' }] },
      { key: 'department', label: '被审计单位', required: true }, { key: 'owner', label: '项目负责人', required: true }, { key: 'dueDate', label: '计划结项日', type: 'date' }, { key: 'status', label: '项目状态', options: taskStatus },
      { key: 'description', label: '项目背景与审计范围', wide: true, multiline: true, placeholder: '填写项目背景、审计目标、覆盖期间和重点范围' }
    ],
    rows: [
      { id: 21, code: 'SJ2026-012', name: '经销商返利政策执行专项审计', projectType: '专项审计', department: '渠道运营中心', owner: '李明', status: 'active', issueCount: 12, progress: 68, dueDate: '2026-12-15' },
      { id: 22, code: 'SJ2026-011', name: '产品与渠道毛利真实性审计', projectType: '专项审计', department: '财务中心', owner: '周敏', status: 'risk', issueCount: 8, progress: 42, dueDate: '2026-11-30' },
      { id: 23, code: 'SJ2026-009', name: '供应商准入及采购合规审计', projectType: '常规审计', department: '采购中心', owner: '陈立', status: 'active', issueCount: 16, progress: 74, dueDate: '2026-12-28' },
      { id: 24, code: 'SJ2026-007', name: '员工费用报销专项检查', projectType: '专项审计', department: '人力行政中心', owner: '王倩', status: 'done', issueCount: 7, progress: 100, dueDate: '2026-10-20' },
      { id: 25, code: 'SJ2026-005', name: '零售门店运营管理审计', projectType: '常规审计', department: '零售运营中心', owner: '何静', status: 'done', issueCount: 21, progress: 100, dueDate: '2026-09-30' }
    ]
  },
  users: {
    eyebrow: 'SYSTEM MANAGEMENT', title: '用户管理', description: '集中维护平台账号、角色、组织归属和数据访问范围。', ledgerTitle: '用户账号列表', ledgerSubtitle: '账号变更将同步记录至系统审计日志', searchPlaceholder: '搜索姓名、账号、部门或角色',
    metrics: [
      { label: '平台用户', value: '268', note: '本月新增 12 人', tone: 'blue' }, { label: '活跃用户', value: '231', note: '近30天活跃率 86%', tone: 'green' },
      { label: '待激活', value: '9', note: '邀请将在 7 天后失效', tone: 'orange' }, { label: '角色与权限', value: '18', note: '5 类业务角色', tone: 'purple' }
    ],
    views: [{ label: '全部用户', value: 'all', count: 6 }, { label: '正常账号', value: 'active', count: 4 }, { label: '待激活', value: 'pending', count: 1 }, { label: '已停用', value: 'disabled', count: 1 }],
    columns: [
      { key: 'username', label: '账号', width: 120, sortable: true }, { key: 'name', label: '姓名', type: 'person', width: 120, editable: true },
      { key: 'department', label: '所属部门', minWidth: 150, editable: true }, { key: 'role', label: '平台角色', width: 120, editable: true },
      { key: 'scope', label: '数据范围', minWidth: 150, editable: true }, { key: 'status', label: '账号状态', type: 'status', width: 100, editable: true, options: userStatus },
      { key: 'lastLogin', label: '最近登录', width: 140, sortable: true }, { key: 'createdAt', label: '创建日期', type: 'date', width: 120, sortable: true }
    ],
    fields: [
      { key: 'username', label: '登录账号', required: true, placeholder: '建议使用工号' }, { key: 'name', label: '用户姓名', required: true }, { key: 'department', label: '所属部门', required: true },
      { key: 'role', label: '平台角色', required: true, options: [{ label: '管理员', value: '管理员' }, { label: '管理者', value: '管理者' }, { label: '审计人员', value: '审计人员' }, { label: '监察人员', value: '监察人员' }, { label: '普通员工', value: '普通员工' }] },
      { key: 'scope', label: '数据范围', options: [{ label: '全公司', value: '全公司' }, { label: '本部门及下级', value: '本部门及下级' }, { label: '本部门', value: '本部门' }, { label: '本人参与', value: '本人参与' }] },
      { key: 'status', label: '账号状态', options: userStatus }, { key: 'description', label: '权限说明', wide: true, multiline: true, placeholder: '补充特殊授权原因或账号说明' }
    ],
    rows: [
      { id: 31, username: '100328', name: '林智远', department: '审计监察部', role: '管理者', scope: '全公司', status: 'active', lastLogin: '今天 10:18', createdAt: '2025-04-12' },
      { id: 32, username: '100512', name: '何静', department: '审计监察部', role: '审计人员', scope: '本人参与', status: 'active', lastLogin: '今天 09:45', createdAt: '2025-05-03' },
      { id: 33, username: '100617', name: '李明', department: '渠道运营中心', role: '管理者', scope: '本部门及下级', status: 'active', lastLogin: '昨天 17:26', createdAt: '2025-06-18' },
      { id: 34, username: '100826', name: '王倩', department: '人力行政中心', role: '普通员工', scope: '本部门', status: 'pending', lastLogin: '尚未登录', createdAt: '2026-11-01' },
      { id: 35, username: '100241', name: '陈立', department: '采购中心', role: '监察人员', scope: '本人参与', status: 'active', lastLogin: '10月31日', createdAt: '2025-03-20' },
      { id: 36, username: '090187', name: '赵凯', department: '财务中心', role: '普通员工', scope: '本人参与', status: 'disabled', lastLogin: '2026-08-15', createdAt: '2024-08-09' }
    ]
  }
}
