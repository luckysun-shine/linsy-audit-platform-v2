import seedJson from '@/data/employeePortraitSeed.json'

export type WatchLevel = '重点关注' | '关注' | '一般'
export type RiskLevel = '高' | '中' | '低'
export type PortraitGroup = 'A' | 'B' | 'C' | 'D' | 'E' | 'F' | 'G' | 'H'
export type PortraitSub = 'track' | 'attend' | 'expense' | 'handle'
export type CompareMode = 'peer' | 'prev' | 'after'

export interface PortraitDim { name: string; level: RiskLevel }
export interface PortraitLifecycle { date: string; kind: string; text: string }
export interface PortraitRelation { target: string; type: string; rel: string; source: string; evidence: string }
export interface PortraitCalendarDay { date: string; pattern: string; label: string; mark?: string; city?: string; note?: string }
export interface PortraitAnalysis {
  peer: { marks: number; applyCount: number; paid: number; relations: number; travel: number }
  prev: { marks: number; applyCount: number; paid: number; relations: number; travel: number }
  after: { marks: number; applyCount: number; paid: number; relations: number; travel: number }
  patterns: Array<{ key: string; days: number }>
  weeks: Array<{ label: string; apply: number; paid: number }>
  expenseMix: Array<{ name: string; apply: number; paid: number }>
  calendar: PortraitCalendarDay[]
  dayFacts: Record<string, string[]>
}

export interface PortraitEmployee {
  id: string
  name: string
  org: string
  post: string
  postType: string
  employType: string
  status: string
  site: string
  hireDate: string
  regularDate: string
  leaveDate?: string
  tenure: string
  orgPath: string
  phone: string
  plateNo: string
  terminalBound: string
  plateBound?: string
  postRisk: { level: RiskLevel; version: string; hits: string[]; perms: string[]; baseline: string; dims: PortraitDim[] }
  watch: WatchLevel
  watchParts: { post: string; fact: string; trace: string }
  completeness: number
  days: number
  marks: number
  applyAmount: number
  links: number
  summary: string
  lifecycle: PortraitLifecycle[]
  positionRisk?: string
  trajectory: { onSite: number; travel: number; unknown: number; marked: number; cities: string }
  attendance: string
  officialTrip: string
  compare: string
  timeline?: Array<{ date: string; text: string }>
  expense: {
    apply: Array<{ no: string; type: string; item: string; amount: number; status: string; partner: string }>
    occur: { paid: number; flight: number; hotel: number; taxi: number }
  }
  approve: Array<{ no: string; applicant: string; item: string; amount: number; result: string }>
  handle: Array<{ partner: string; kind: string; count: number; amount: number; note: string }>
  relations: PortraitRelation[]
  access: string
  assets: string
  compliance: string
  traces: Array<{ date: string; text: string }>
  attendanceRows: Array<{ item: string; value: string }>
  trips: Array<{ no: string; kind: string; city: string; date: string; align: string }>
  logins: Array<{ date: string; system: string; result: string; flag: string }>
  permChanges: Array<{ date: string; text: string }>
  assetItems: Array<{ name: string; state: string }>
  complianceItems: Array<{ item: string; result: string; note: string }>
  cases: Array<{ no: string; role: string; status: string; date: string; text: string }>
  caseRole?: string
  cooccur: Array<{ text: string }>
  signals: { face: number; session: number; ticket: number; expected: number; actual: number }
  gaps: string[]
  unconnected: string[]
  matchRate: string
  analysis: PortraitAnalysis
}

export interface PortraitSeed {
  batch: string
  windowLabel: string
  employees: PortraitEmployee[]
  homeRisk: {
    months: string[]
    prevDims: Record<string, PortraitDim[]>
    signals: Record<string, { marks: number[]; rel: number[] }>
  }
  patternLabel: Record<string, string>
}

export const PORTRAIT_GROUPS: Array<[PortraitGroup, string, string]> = [
  ['A', '身份任职', '身份、生命周期、岗位权限'],
  ['B', '履职行为', '轨迹、考勤公务、费用、审批经办'],
  ['C', '外部关联', '合作商、外部公司、外部自然人'],
  ['D', '系统权限', '登录、权限使用、资产占用'],
  ['E', '制度履约', '申报、礼品、回避、培训'],
  ['F', '监察痕迹', '备注、线索、案件角色、整改'],
  ['G', '数据完整', '完整度、信号覆盖、未接入源'],
  ['H', '同期对照', '同岗中位、本人上期、调岗后窗口'],
]

export const HOME_DIMS: Array<[string, string]> = [
  ['岗位', '岗位风险'],
  ['行为', '行为风险'],
  ['财务', '财务风险'],
  ['操作', '操作风险'],
  ['关联', '关联风险'],
  ['背景', '背景风险'],
]

const seed = seedJson as unknown as PortraitSeed
const FOLLOW_KEY = 'portrait-follow'
const EXTRA_REL_KEY = 'portrait-extra-rel'

function readMap<T>(key: string): Record<string, T> {
  try { return JSON.parse(localStorage.getItem(key) || '{}') as Record<string, T> } catch { return {} }
}
function writeMap(key: string, value: unknown) {
  localStorage.setItem(key, JSON.stringify(value))
}

export const employeePortrait = {
  seed,
  employees: () => seed.employees,
  get: (id: string) => seed.employees.find((item) => item.id === id),
  relationsOf(emp: PortraitEmployee) {
    const extra = readMap<PortraitRelation[]>(EXTRA_REL_KEY)[emp.id] || []
    return emp.relations.concat(extra)
  },
  followed(emp: PortraitEmployee) {
    const manual = readMap<string>(FOLLOW_KEY)[emp.id]
    if (manual === 'off') return false
    if (manual === 'on') return true
    return emp.watch === '关注' || emp.watch === '重点关注'
  },
  displayWatch(emp: PortraitEmployee): WatchLevel {
    if (this.followed(emp) && emp.watch === '一般') return '关注'
    return emp.watch
  },
  toggleFollow(emp: PortraitEmployee) {
    const map = readMap<string>(FOLLOW_KEY)
    map[emp.id] = this.followed(emp) ? 'off' : 'on'
    writeMap(FOLLOW_KEY, map)
  },
  addRelation(empId: string, relation: PortraitRelation) {
    const map = readMap<PortraitRelation[]>(EXTRA_REL_KEY)
    map[empId] = [...(map[empId] || []), relation]
    writeMap(EXTRA_REL_KEY, map)
  },
  dimScore(level: string) {
    if (level === '高') return 86
    if (level === '中') return 64
    return 42
  },
  dimLevelOf(emp: PortraitEmployee, shortName: string, prev = false) {
    const dims = prev ? (seed.homeRisk.prevDims[emp.id] || emp.postRisk.dims) : emp.postRisk.dims
    return dims.find((item) => item.name === shortName)?.level || '低'
  },
  avgDimScore(rows: PortraitEmployee[], shortName: string, prev = false) {
    if (!rows.length) return 0
    return Math.round(rows.reduce((sum, emp) => sum + this.dimScore(this.dimLevelOf(emp, shortName, prev)), 0) / rows.length)
  },
  watchTone(watch: string) {
    if (watch === '重点关注') return 'danger'
    if (watch === '关注') return 'warning'
    return 'success'
  },
  riskTone(level: string) {
    if (level === '高') return 'danger'
    if (level === '中') return 'warning'
    return 'success'
  },
  money(value: number) {
    return Number(value || 0).toLocaleString('zh-CN')
  },
  defaultGroup(emp: PortraitEmployee): PortraitGroup {
    return this.defaultView(emp).dim
  },
  defaultView(emp: PortraitEmployee): { dim: PortraitGroup; sub: PortraitSub } {
    if (emp.status === '离职') return { dim: 'D', sub: 'track' }
    if (emp.postType.includes('财务')) return { dim: 'B', sub: 'expense' }
    if (emp.postType.includes('区域')) return { dim: 'B', sub: 'track' }
    if (emp.postType.includes('采购')) return { dim: 'C', sub: 'track' }
    return { dim: 'A', sub: 'track' }
  },
  deptRisk(org: string, rows: PortraitEmployee[]) {
    const group = rows.filter((item) => item.org === org)
    const high = group.filter((item) => item.postRisk.level === '高').length
    const marks = group.reduce((sum, item) => sum + item.marks, 0)
    const rels = group.reduce((sum, item) => sum + this.relationsOf(item).length, 0)
    const weak = group.filter((item) => item.completeness < 80).length
    const found = group.reduce((sum, item) => sum + this.relationsOf(item).filter((row) => row.source === '系统发现').length, 0)
    const score = high * 3 + marks * 2 + rels + weak * 2 + found * 2
    let tone = '正常'
    if (group.some((item) => item.watch === '重点关注') || found > 0) tone = '较高'
    else if (group.some((item) => item.watch === '关注') || weak || marks) tone = '关注'
    return { group, high, marks, rels, weak, found, score, tone }
  },
  dimFacts(rows: PortraitEmployee[], shortName: string) {
    if (!rows.length) return '当前名单为空。'
    if (shortName === '岗位') {
      const high = rows.filter((item) => item.postRisk.level === '高')
      const hits = Array.from(new Set(high.flatMap((item) => item.postRisk.hits)))
      return `高敏感 ${high.length} 人。命中指标：${hits.join('、') || '无'}。岗位风险说明能接触什么，不说明已经违规。`
    }
    if (shortName === '行为') {
      const marked = rows.filter((item) => item.marks > 0)
      const unknown = rows.reduce((sum, item) => sum + (item.trajectory?.unknown || 0), 0)
      return `有轨迹标注 ${marked.length} 人，画不出 ${unknown} 日。标注日可点回人日台账。`
    }
    if (shortName === '财务') {
      const amount = rows.reduce((sum, item) => sum + (item.applyAmount || 0), 0)
      const rejected = rows.reduce((sum, item) => sum + (item.expense?.apply || []).filter((row) => row.status === '驳回').length, 0)
      return `费用申请合计 ${this.money(amount)} 元，驳回 ${rejected} 笔。申请、审批和发生分开阅读。`
    }
    if (shortName === '操作') {
      const perm = rows.reduce((sum, item) => sum + (item.permChanges || []).length, 0)
      const badLogin = rows.reduce((sum, item) => sum + (item.logins || []).filter((row) => row.flag).length, 0)
      return `权限变更 ${perm} 条，带标记登录 ${badLogin} 次。不展示终端账号和操作内容。`
    }
    if (shortName === '关联') {
      const found = rows.reduce((sum, item) => sum + this.relationsOf(item).filter((row) => row.source === '系统发现').length, 0)
      const filed = rows.reduce((sum, item) => sum + this.relationsOf(item).filter((row) => row.source === '已报备').length, 0)
      return `系统发现 ${found} 条，已报备 ${filed} 条。关系按来源分开列出。`
    }
    const weak = rows.filter((item) => item.completeness < 80).length
    const cases = rows.reduce((sum, item) => sum + (item.cases || []).length, 0)
    return `完整度低于 80% 的有 ${weak} 人，关联案件或整改 ${cases} 条。完整度低时先看数据缺口。`
  },
  cardTone(emp: PortraitEmployee, rels: PortraitRelation[], key: PortraitGroup) {
    if (key === 'A' && (emp.postRisk.level === '高' || (emp.permChanges || []).length || emp.status === '离职')) return 'danger'
    if (key === 'B') {
      if (emp.marks > 0) return 'danger'
      if (emp.trajectory.unknown > 0 || emp.expense.apply.some((row) => row.status.includes('驳回'))) return 'warn'
    }
    if (key === 'C') {
      if (rels.some((row) => row.source === '系统发现')) return 'danger'
      if (rels.some((row) => row.source === '监察掌握')) return 'warn'
    }
    if (key === 'D') {
      const badLogin = (emp.logins || []).some((row) => row.flag && row.flag !== '成功')
      const assetOpen = (emp.assetItems || []).some((row) => row.state.includes('待回收') || (row.state.includes('未归还') && !row.state.includes('无未归还')))
      if (badLogin || assetOpen || (emp.permChanges || []).length) return 'danger'
    }
    if (key === 'E') {
      const open = (emp.complianceItems || []).filter((row) => !row.result.includes('已'))
      if (open.some((row) => row.result.includes('仍') || row.result.includes('未') || row.result.includes('缺'))) return 'danger'
    }
    if (key === 'F') {
      if ((emp.cases || []).some((row) => String(row.status).includes('未'))) return 'danger'
      if ((emp.cases || []).length || (emp.traces || []).length) return 'warn'
    }
    if (key === 'G') {
      if (emp.completeness < 80) return 'danger'
      if ((emp.gaps || []).length || (emp.unconnected || []).length) return 'warn'
    }
    if (key === 'H') {
      const peer = emp.analysis?.peer
      if (peer && (emp.marks > peer.marks || emp.expense.apply.length > peer.applyCount)) return 'warn'
    }
    return ''
  },
  panoramaFact(emp: PortraitEmployee, rels: PortraitRelation[], key: PortraitGroup) {
    if (key === 'A') return `${emp.post} · 司龄 ${emp.tenure} · 岗位风险 ${emp.postRisk.level}`
    if (key === 'B') return `人日 ${emp.days} / 标注 ${emp.marks} · 申请 ${emp.expense.apply.length} 笔`
    if (key === 'C') return `${rels.length} 条 · ${rels.some((row) => row.source === '系统发现') ? '含系统发现' : '无系统发现'}`
    if (key === 'D') return `${(emp.logins || []).length} 次登录记录 · 资产 ${(emp.assetItems || []).length} 项`
    if (key === 'E') {
      const duty = (emp.complianceItems || []).filter((row) => !row.result.includes('已')).length
      return duty ? `${duty} 项未按制度完成` : '申报与培训均有记录'
    }
    if (key === 'F') return `${(emp.traces || []).length} 条备注 · ${(emp.cases || []).length} 条组织记录`
    if (key === 'G') return `完整度 ${emp.completeness}% · 缺口 ${(emp.gaps || []).length} 项`
    return '对照同岗中位、本人上期和调岗后窗口'
  },
  windowPoints(emp: PortraitEmployee, rels: PortraitRelation[]) {
    const items: Array<{ tone: string; label: string; text: string; drill: string }> = []
    rels.filter((row) => row.source === '系统发现').forEach((row) => {
      items.push({ tone: 'danger', label: '系统发现', text: `${row.target} · ${row.rel}`, drill: row.evidence })
    })
    ;(emp.complianceItems || []).filter((row) => !row.result.includes('已')).forEach((row) => {
      items.push({ tone: 'warn', label: '制度履约', text: `${row.item} · ${row.result}`, drill: row.item })
    })
    ;(emp.assetItems || []).filter((row) => row.state.includes('待回收') || (row.state.includes('未归还') && !row.state.includes('无未归还'))).forEach((row) => {
      items.push({ tone: 'warn', label: '资产', text: `${row.name} · ${row.state}`, drill: row.name })
    })
    ;(emp.logins || []).filter((row) => row.flag && row.flag !== '成功').forEach((row) => {
      items.push({ tone: 'warn', label: '登录', text: `${row.date} · ${row.system} · ${row.flag}`, drill: row.system })
    })
    ;(emp.permChanges || []).forEach((row) => {
      items.push({ tone: 'warn', label: '权限', text: `${row.date} · ${row.text}`, drill: row.text })
    })
    if (emp.completeness < 80) items.push({ tone: 'danger', label: '证据不足', text: `完整度 ${emp.completeness}%`, drill: '完整度' })
    if (!items.length) items.push({ tone: 'ok', label: '本窗', text: '当前没有未闭环或超出基线的事实。', drill: '' })
    return items.slice(0, 6)
  },
  evidenceItems(emp: PortraitEmployee) {
    const bills: Array<{ text: string; drill: string }> = []
    emp.expense.apply.forEach((row) => bills.push({ text: `${row.type} ${row.no} · ${row.item}`, drill: row.no }))
    ;(emp.approve || []).forEach((row) => bills.push({ text: `审批 ${row.no} · ${row.item}`, drill: row.no }))
    ;(emp.cases || []).forEach((row) => bills.push({ text: `${row.no} · ${row.role} · ${row.status}`, drill: row.no }))
    return bills.slice(0, 5)
  },
  weekday(date: string) {
    return ['日', '一', '二', '三', '四', '五', '六'][new Date(`${date}T00:00:00`).getDay()]
  },
  dayFactsOf(emp: PortraitEmployee, date: string) {
    const cell = (emp.analysis.calendar || []).find((item) => item.date === date)
    const facts: string[] = []
    const seen = new Set<string>()
    const add = (text?: string) => {
      if (!text || seen.has(text)) return
      seen.add(text)
      facts.push(text)
    }
    if (cell) {
      add(`形态：${cell.label} · ${cell.city}`)
      if (cell.mark) add(`标注：${cell.mark}`)
      if (cell.note) add(cell.note)
    }
    ;(emp.analysis.dayFacts?.[date] || []).forEach(add)
    const dateKey = date.replace(/-/g, '')
    emp.expense.apply.forEach((row) => {
      if (row.no && row.no.includes(dateKey)) add(`${row.type} ${row.no} · ${row.item} · ${this.money(row.amount)} 元 · ${row.status}`)
    })
    ;(emp.timeline || []).forEach((item) => { if (item.date === date) add(item.text) })
    return { cell, facts }
  },
}
