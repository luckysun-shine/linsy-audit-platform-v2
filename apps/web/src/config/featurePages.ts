import type { LedgerColumn, LedgerRow, LedgerView } from '@/types/ledger'

export type FeatureKind = 'ledger' | 'config' | 'dashboard' | 'library' | 'tool' | 'profile'

export interface FeatureMetric {
  label: string
  value: string
  note: string
  tone: 'blue' | 'green' | 'orange' | 'purple'
}

export interface FeaturePageConfig {
  key: string
  eyebrow: string
  title: string
  description: string
  kind: FeatureKind
  primaryAction: string
  metrics: FeatureMetric[]
  columns: LedgerColumn[]
  rows: LedgerRow[]
  views: LedgerView[]
  highlights: string[]
  toolFields?: string[]
}

const statusOptions = [
  { label: '正常', value: 'active', tone: 'success' as const },
  { label: '待处理', value: 'pending', tone: 'info' as const },
  { label: '关注', value: 'risk', tone: 'warning' as const },
  { label: '已完成', value: 'done', tone: 'neutral' as const }
]

const ledgerColumns: LedgerColumn[] = [
  { key: 'code', label: '编号', width: 120, sortable: true },
  { key: 'name', label: '事项名称', minWidth: 250, sortable: true, editable: true, wrap: true },
  { key: 'category', label: '分类', width: 130, editable: true },
  { key: 'owner', label: '负责人', type: 'person', width: 115, editable: true },
  { key: 'status', label: '状态', type: 'status', width: 105, editable: true, options: statusOptions },
  { key: 'dueDate', label: '计划日期', type: 'date', width: 125, sortable: true, editable: true },
  { key: 'updatedAt', label: '最近更新', width: 115, sortable: true }
]

const configColumns: LedgerColumn[] = [
  { key: 'code', label: '配置编码', width: 130, sortable: true },
  { key: 'name', label: '配置项', minWidth: 250, editable: true, wrap: true },
  { key: 'category', label: '配置分类', width: 140, editable: true },
  { key: 'value', label: '当前值 / 规则', minWidth: 220, editable: true, wrap: true },
  { key: 'status', label: '状态', type: 'status', width: 105, editable: true, options: statusOptions },
  { key: 'owner', label: '维护人', type: 'person', width: 115, editable: true },
  { key: 'updatedAt', label: '更新时间', width: 120, sortable: true }
]

const libraryColumns: LedgerColumn[] = [
  { key: 'code', label: '文档编号', width: 125, sortable: true },
  { key: 'name', label: '文档名称', minWidth: 280, editable: true, wrap: true },
  { key: 'category', label: '文档分类', width: 145, editable: true },
  { key: 'version', label: '版本', width: 90, editable: true },
  { key: 'owner', label: '上传 / 维护人', type: 'person', width: 135, editable: true },
  { key: 'status', label: '状态', type: 'status', width: 105, editable: true, options: statusOptions },
  { key: 'updatedAt', label: '更新时间', width: 120, sortable: true }
]

const profileColumns: LedgerColumn[] = [
  { key: 'code', label: '档案编号', width: 125, sortable: true },
  { key: 'name', label: '对象名称', minWidth: 220, sortable: true, editable: true },
  { key: 'category', label: '所属部门 / 类型', width: 160, editable: true },
  { key: 'riskLevel', label: '风险等级', width: 110, editable: true },
  { key: 'owner', label: '责任人', type: 'person', width: 115, editable: true },
  { key: 'status', label: '状态', type: 'status', width: 105, editable: true, options: statusOptions },
  { key: 'updatedAt', label: '最近更新', width: 120, sortable: true }
]

const userColumns: LedgerColumn[] = [
  { key: 'username', label: '用户账号', width: 130, sortable: true, editable: true },
  { key: 'name', label: '用户姓名', width: 120, sortable: true, editable: true },
  { key: 'department', label: '所属部门', minWidth: 170, editable: true },
  { key: 'role', label: '系统角色', width: 135, editable: true },
  { key: 'dataScope', label: '数据权限范围', minWidth: 190, editable: true, wrap: true },
  { key: 'status', label: '账号状态', type: 'status', width: 105, editable: true, options: statusOptions },
  { key: 'lastLogin', label: '最近登录', width: 145, sortable: true }
]

const defaultMetrics = (label = '记录') : FeatureMetric[] => [
  { label: `有效${label}`, value: '128', note: '当前统计口径', tone: 'blue' },
  { label: '本月新增', value: '16', note: '较上月增加 4 项', tone: 'green' },
  { label: '待处理', value: '9', note: '其中 3 项即将到期', tone: 'orange' },
  { label: '完成率', value: '91.2%', note: '较上月提升 2.6%', tone: 'purple' }
]

function rows(prefix: string, names: string[], kind: FeatureKind): LedgerRow[] {
  return names.map((name, index) => ({
    id: `${prefix}-${index + 1}`,
    code: `${prefix}2026-${String(index + 1).padStart(3, '0')}`,
    name,
    category: ['审计监察部', '渠道业务', '供应链', '职能管理'][index % 4],
    value: ['按月评估，满分100分', '高风险需二级复核', '每季度更新一次', '启用并纳入统计'][index % 4],
    version: `V${index + 1}.${index}`,
    riskLevel: ['低风险', '中风险', '高风险', '中风险'][index % 4],
    owner: ['林智远', '何静', '陈立', '王倩'][index % 4],
    status: ['active', 'pending', 'risk', 'done'][index % 4],
    dueDate: `2026-${String(11 + Math.floor(index / 2)).padStart(2, '0')}-${String(12 + index * 3).padStart(2, '0')}`,
    updatedAt: ['今天 10:26', '今天 09:18', '昨天 16:42', '10月30日'][index % 4],
    kind
  }))
}

function make(key: string, title: string, description: string, kind: FeatureKind, prefix: string, names: string[], options: Partial<FeaturePageConfig> = {}): FeaturePageConfig {
  const columns = kind === 'config' ? configColumns : kind === 'library' ? libraryColumns : kind === 'profile' ? profileColumns : ledgerColumns
  return {
    key,
    eyebrow: kind === 'dashboard' ? 'ANALYTICS COCKPIT' : kind === 'tool' ? 'AUDIT TOOLKIT' : kind === 'library' ? 'KNOWLEDGE CENTER' : 'DIGITAL WORKSPACE',
    title,
    description,
    kind,
    primaryAction: kind === 'library' ? '上传文档' : kind === 'tool' ? '开始检测' : kind === 'config' ? '新增配置' : '新增记录',
    metrics: defaultMetrics(kind === 'library' ? '文档' : kind === 'profile' ? '档案' : '记录'),
    columns,
    rows: rows(prefix, names, kind),
    views: [
      { label: '全部', value: 'all', count: names.length },
      { label: '正常', value: 'active', count: 1 },
      { label: '待处理', value: 'pending', count: 1 },
      { label: '重点关注', value: 'risk', count: 1 }
    ],
    highlights: ['所有新增、编辑、导入和状态变化均记录操作日志', '支持按部门、人员、状态和业务期间组合筛选', '统计卡片与下方明细使用同一数据口径'],
    ...options
  }
}

export const featurePages: Record<string, FeaturePageConfig> = {
  users: make('users', '用户管理', '集中管理用户账号、角色、所属部门、数据权限及账号状态。', 'config', 'USR', ['林智远', '何静', '陈立', '王倩'], { primaryAction: '新增用户', columns: userColumns, rows: [
    { id: 'U-1', username: 'lin.zhiyuan', name: '林智远', department: '审计监察部', role: '管理者', dataScope: '本部门及下属业务数据', status: 'active', lastLogin: '今天 09:26' },
    { id: 'U-2', username: 'he.jing', name: '何静', department: '审计监察部', role: '监察人员', dataScope: '监察案件与线索数据', status: 'active', lastLogin: '昨天 18:10' },
    { id: 'U-3', username: 'chen.li', name: '陈立', department: '审计监察部', role: '审计人员', dataScope: '本人负责项目及问题', status: 'pending', lastLogin: '待首次登录' },
    { id: 'U-4', username: 'wang.qian', name: '王倩', department: '人力行政中心', role: '普通用户', dataScope: '本人及本岗位数据', status: 'active', lastLogin: '10月30日 16:42' }
  ] }),
  'position-risk-config': make('position-risk-config', '岗位风险评估配置', '配置岗位风险指标、评分规则、权重、适用岗位和评估周期。', 'config', 'PRC', ['采购经理廉洁风险指标', '门店运营关键岗位指标', '财务审批岗位风险项', '产品研发保密风险项']),
  'partner-risk-config': make('partner-risk-config', '合作商风险评估配置', '维护合作商准入、履约、合规和关联风险的评价规则。', 'config', 'BRC', ['合作商工商异常规则', '准入资料完整性规则', '价格异常预警阈值', '关联关系风险规则']),
  'employee-risk-config': make('employee-risk-config', '员工风险评估配置', '配置员工风险画像指标、分级阈值、预警策略和复核要求。', 'config', 'ERC', ['异常考勤风险指标', '费用报销异常指标', '利益冲突申报规则', '高风险行为复核流程']),
  'system-params': make('system-params', '系统参数管理', '管理全局字典、编号规则、通知策略、附件限制和业务参数。', 'config', 'SYS', ['台账编号生成规则', '附件大小限制', '逾期提醒提前天数', '周报邮件采集范围']),

  'audit-projects': make('audit-projects', '审计项目列表', '管理审计项目立项、计划、实施、报告和归档全过程。', 'ledger', 'AP', ['渠道返利专项审计', '采购合规审计', '门店费用真实性审计', '信息系统权限审计']),
  'audit-issues': make('audit-issues', '审计问题列表', '统一记录审计发现、问题定性、责任部门、风险等级和整改要求。', 'ledger', 'AI', ['返利审批依据不完整', '供应商准入材料缺失', '门店费用附件不规范', '系统账号未及时停用']),
  'audit-rectifications': make('audit-rectifications', '审计整改台账', '跟踪整改方案、责任人、截止日期、验证结果及关闭状态。', 'ledger', 'AR', ['完善返利审批附件', '补齐供应商尽调资料', '清理离职人员系统权限', '更新费用报销检查规则']),
  'audit-recoveries': make('audit-recoveries', '审计挽损台账', '记录追偿、止损、降本等审计价值成果及确认依据。', 'ledger', 'AV', ['追回重复支付款项', '终止异常补贴发放', '优化采购合同价格', '减少无效系统授权']),
  'audit-dashboard': make('audit-dashboard', '审计管理看板', '汇总项目、问题、整改和挽损成果，支持按人员和项目穿透查看。', 'dashboard', 'AD', ['渠道返利专项审计', '采购合规审计', '门店费用真实性审计', '信息系统权限审计'], { metrics: [
    { label: '在审项目', value: '12', note: '3项本月计划结项', tone: 'blue' }, { label: '发现问题', value: '46', note: '高风险问题 8 项', tone: 'orange' },
    { label: '整改完成率', value: '86.4%', note: '同比提升 7.2%', tone: 'green' }, { label: '确认挽损', value: '286万', note: '年度累计成果', tone: 'purple' }
  ]}),

  'inspection-cases': make('inspection-cases', '监察案件台账', '查询监察案件、办理进度、涉事对象、处理结果并上传案件报告。', 'ledger', 'IC', ['合作商利益输送线索核查', '门店费用舞弊案件', '员工侵占公司资产案件', '招投标违规案件']),
  'inspection-dashboard': make('inspection-dashboard', '监察管理看板', '聚合案件来源、类别、办理状态、处理结果和区域分布。', 'dashboard', 'ID', ['合作商利益输送线索核查', '门店费用舞弊案件', '员工侵占公司资产案件', '招投标违规案件'], { metrics: [
    { label: '在办案件', value: '18', note: '本月新增 4 件', tone: 'blue' }, { label: '待研判线索', value: '7', note: '2件超过3个工作日', tone: 'orange' },
    { label: '办结率', value: '82.6%', note: '同比提升 5.1%', tone: 'green' }, { label: '处分人数', value: '23', note: '年度累计', tone: 'purple' }
  ]}),
  visits: make('visits', '走访记录', '记录外出走访对象、目的、参与人员、过程纪要、结论和附件。', 'ledger', 'VR', ['碎皮回收合作商现场走访', '华东门店经营情况走访', '供应商生产资质核验', '经销商补贴执行情况访谈']),

  clues: make('clues', '举报投诉线索库', '统一登记举报投诉、来源渠道、研判意见、转办情况和办理结果。', 'ledger', 'CL', ['匿名举报合作商利益输送', '客户投诉门店虚假承诺', '员工反映费用报销违规', '供应商投诉招标不公']),
  'employee-profiles': make('employee-profiles', '员工画像', '聚合员工基础信息、风险指标、关联事件和历史处置记录。', 'profile', 'EP', ['张某｜渠道运营中心', '李某｜采购中心', '王某｜财务中心', '陈某｜信息技术中心']),
  'partner-profiles': make('partner-profiles', '合作商画像', '聚合合作商工商、合作、履约、风险事件及关联关系信息。', 'profile', 'PP', ['广州某家居有限公司', '佛山某材料供应商', '杭州某经销商', '深圳某物流服务商']),

  policies: make('policies', '制度库', '集中维护员工手册、奖惩制度等公司级公共制度及历史版本。', 'library', 'KBZ', ['员工手册（2026版）', '员工奖惩管理制度', '廉洁从业管理办法', '利益冲突申报制度']),
  'business-standards': make('business-standards', '业务标准库', '沉淀经销商、合作商、产品开发及补贴管理等业务规范。', 'library', 'KBB', ['经销商管理制度', '合作商合作手册', '产品开发管理规范', '经销商补贴政策公告']),
  'work-templates': make('work-templates', '工作模板库', '维护监察报告、审计底稿、培训材料等标准工作模板。', 'library', 'KBT', ['监察案件报告模板', '审计问题底稿模板', '廉洁培训课件模板', '走访记录模板']),
  'position-risk-library': make('position-risk-library', '岗位风险标准库', '面向全员展示已发布的岗位风险标准、控制措施和评估要求。', 'library', 'KBR', ['采购经理岗位风险标准', '门店店长岗位风险标准', '财务审批岗位风险标准', '研发项目经理风险标准']),
  'position-skills': make('position-skills', '岗位技能库', '沉淀审计监察及相关岗位的能力要求、方法和学习资料。', 'library', 'KBS', ['审计访谈方法', '监察案件调查技能', 'SQL 数据分析入门', '合作商尽调操作指南']),

  reports: make('reports', '审监报表', '迁移并统一管理现有审监报表，支持条件查询、导出和订阅。', 'tool', 'RPT', ['风险预警日报', '审计整改月报', '监察案件统计表', '合作商风险清单'], { primaryAction: '运行报表', toolFields: ['报表类型', '统计期间', '所属部门', '输出格式'] }),
  'ip-query': make('ip-query', 'IP 查询', '查询 IP 归属地、运营商、风险标签及历史查询记录。', 'tool', 'IPQ', ['120.230.XX.18 查询', '183.6.XX.42 查询', '14.215.XX.9 查询', '113.96.XX.12 查询'], { primaryAction: '立即查询', toolFields: ['IP 地址', '查询场景', '关联案件编号'] }),
  'ps-check': make('ps-check', 'PS 鉴别', '上传图片并进行元数据、编辑痕迹和视觉异常辅助识别。', 'tool', 'PSC', ['报销凭证图片鉴别', '门店现场照片鉴别', '聊天记录截图鉴别', '合同签章图片鉴别'], { primaryAction: '上传鉴别', toolFields: ['图片文件', '鉴别模式', '关联事项'] }),
  'competitor-analysis': make('competitor-analysis', '门店竞品分析', '对门店周边竞品、距离、品牌密度及经营环境进行辅助分析。', 'tool', 'CPA', ['广州番禺门店竞品分析', '佛山南海门店竞品分析', '深圳龙岗门店竞品分析', '杭州余杭门店竞品分析'], { primaryAction: '开始分析', toolFields: ['门店名称 / 地址', '分析半径', '竞品范围'] }),
  'invoice-red-check': make('invoice-red-check', '发票红冲校验', '校验发票红冲状态、原票关联关系和异常重复报销风险。', 'tool', 'IRC', ['采购费用发票批量校验', '差旅发票红冲核验', '门店费用发票核验', '供应商发票批次校验'], { primaryAction: '开始校验', toolFields: ['发票号码 / 文件', '校验期间', '业务类型'] })
}
