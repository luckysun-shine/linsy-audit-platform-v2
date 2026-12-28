import seedJson from '@/data/partnerQuerySeed.json'

export type RiskLevel = '高风险' | '中风险' | '低风险'
export type ListTag = '关注列表' | '黑名单' | '白名单'
export type PartnerSort = 'score_desc' | 'vol_desc' | 'rules_desc'
export type GraphMode = 'single' | 'path'

export interface PartnerShareholder {
  name: string
  personKey: string | null
  ratio: string
  amount: string
  type: string
}

export interface PartnerKeyPerson {
  name: string
  personKey: string
  role: string
}

export interface PartnerChange {
  date: string
  item: string
  before: string
  after: string
  sensitive: boolean
  note: string
}

export interface PartnerEvidence {
  rule: string
  level: string
  title: string
  detail: string
}

export interface PartnerLog {
  time: string
  user: string
  action: string
  detail: string
}

export interface PartnerRecord {
  id: string
  name: string
  short: string
  creditCode: string
  category: string
  department: string
  coopStatus: string
  icStatus: string
  riskLevel: RiskLevel
  riskScore: number
  volume12m: number
  volumeTotal: number
  orderCount12m: number
  categoryShare: string
  established: string
  regCapital: string
  paidCapital: string
  insuredCount: number
  legalPerson: string
  personKey: string
  contact: string
  phoneMasked: string
  phoneFull: string
  email: string
  address: string
  bankAccountMasked: string
  bankAccountFull: string
  bankName: string
  onboardDate: string
  crawlTime: string
  clusterId: string | null
  clusterName: string | null
  listTags: ListTag[]
  hitRules: string[]
  radar: number[]
  businessScope: string
  actualCategories: string[]
  scopeMismatch: string[]
  shareholders: PartnerShareholder[]
  keyPersons: PartnerKeyPerson[]
  changes: PartnerChange[]
  monthlyVolume: number[]
  evidence: PartnerEvidence[]
  logs: PartnerLog[]
}

export interface PartnerPersonRelation {
  companyId: string
  companyName: string
  isPartner: boolean
  role: string
  volumeWan: number
  dept: string
  status: string
}

export interface PartnerPerson {
  personKey: string
  name: string
  disambigHint: string
  phoneMasked: string
  riskLevel: RiskLevel
  partnerCount: number
  externalCount: number
  totalVolumeWan: number
  relations: PartnerPersonRelation[]
}

export interface PartnerCluster {
  id: string
  name: string
  riskLevel: RiskLevel
  memberCount: number
  combinedVolumeWan: number
  departments: string[]
  categories: string[]
  keyLinks: string[]
  corePerson: string
  members: string[]
  suspicion: string
}

export interface PartnerRule {
  code: string
  cat: string
  name: string
  level: string
  weight: number
  enabled: boolean
  hits: number
  paramDesc: string
  threshold: string
}

export interface PartnerNoiseFilter {
  id: string
  type: string
  value: string
  reason: string
  affected: number
  addedBy: string
  date: string
}

export interface PartnerGraphNode {
  id: string
  name: string
  fullName: string
  category: string
  volume: string
  risk: string | number
  cluster?: string
}

export interface PartnerGraphEdge {
  source: string
  target: string
  type: string
  label: string
}

export interface PartnerSummary {
  totalPartners: number
  activePartners: number
  highRiskCount: number
  midRiskCount: number
  lowRiskCount: number
  pendingHighAlerts: number
  totalPendingAlerts: number
  highRiskClusters: number
  totalClusters: number
  exposedVolumeWan: number
  totalVolumeWan: number
  alignRate: number
  unmatchedCount: number
  crawlerLastSync: string
  ruleLastRun: string
  neo4jStatus: string
}

export interface PartnerTrend {
  labels: string[]
  newAlerts: number[]
  closedAlerts: number[]
  highAlerts: number[]
}

export interface PartnerDepartment {
  name: string
  partners: number
  highRisk: number
  exposedWan: number
  totalWan: number
}

export interface PartnerRuleHitStat {
  category: string
  count: number
  rules: string
  color: string
}

export interface PartnerQuerySeed {
  summary: PartnerSummary
  trends: Record<'6m' | '12m', PartnerTrend>
  departments: PartnerDepartment[]
  ruleHitStats: PartnerRuleHitStat[]
  industries: Array<{ name: string; count: number; high: number }>
  partners: PartnerRecord[]
  clusters: PartnerCluster[]
  persons: PartnerPerson[]
  rules: PartnerRule[]
  noiseFilters: PartnerNoiseFilter[]
  graph: { nodes: PartnerGraphNode[]; edges: PartnerGraphEdge[] }
}

export interface PartnerListFilters {
  keyword?: string
  risk?: string
  department?: string
  icStatus?: string
  coopStatus?: string
  listTag?: ListTag | ''
  sort?: PartnerSort
}

export interface PartnerPathResult {
  nodes: string[]
  edges: number[]
}

interface DemoState {
  partnerTags: Record<string, ListTag[]>
  ruleUpdates: Record<string, Partial<Pick<PartnerRule, 'enabled' | 'threshold' | 'weight'>>>
  extraNoise: PartnerNoiseFilter[]
  removedNoise: string[]
}

const STORE_KEY = 'linsy.partnerQuery.demo.v1'
const seed = seedJson as PartnerQuerySeed

function emptyState(): DemoState {
  return { partnerTags: {}, ruleUpdates: {}, extraNoise: [], removedNoise: [] }
}

function loadState(): DemoState {
  try {
    const raw = sessionStorage.getItem(STORE_KEY)
    if (raw) return { ...emptyState(), ...JSON.parse(raw) as DemoState }
  } catch {
    /* keep empty demo state */
  }
  return emptyState()
}

function saveState(state: DemoState) {
  sessionStorage.setItem(STORE_KEY, JSON.stringify(state))
}

function clone<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T
}

export function formatWan(value: number) {
  if (!value) return '¥0'
  return `¥${Number(value).toLocaleString('zh-CN')}万`
}

export function riskTone(level?: string) {
  if (level === '高风险' || level === '高' || level === '中高') return 'danger'
  if (level === '中风险' || level === '中' || level === '中低') return 'warning'
  return 'success'
}

export function partnerQueryRepository() {
  const getPartners = (): PartnerRecord[] => {
    const state = loadState()
    return seed.partners.map((item) => ({
      ...clone(item),
      listTags: state.partnerTags[item.id] ? [...state.partnerTags[item.id]] : [...item.listTags],
    }))
  }

  const getPartner = (id: string) => getPartners().find((item) => item.id === id) || null

  const listPartners = (filters: PartnerListFilters = {}) => {
    const keyword = (filters.keyword || '').trim().toLowerCase()
    let list = getPartners().filter((item) => {
      if (keyword) {
        const haystack = [
          item.name, item.short, item.creditCode, item.legalPerson, item.phoneMasked,
          item.bankAccountMasked, item.contact, item.email, item.address, item.id,
        ].join(' ').toLowerCase()
        if (!haystack.includes(keyword)) return false
      }
      if (filters.risk && filters.risk !== '全部' && item.riskLevel !== filters.risk) return false
      if (filters.department && filters.department !== '全部' && item.department !== filters.department) return false
      if (filters.icStatus === '存续' && !(item.icStatus.includes('存续') || item.icStatus.includes('在业'))) return false
      if (filters.icStatus === '吊销，未注销' && !item.icStatus.includes('吊销')) return false
      if (filters.coopStatus && filters.coopStatus !== '全部' && item.coopStatus !== filters.coopStatus) return false
      if (filters.listTag && !item.listTags.includes(filters.listTag)) return false
      return true
    })
    const sort = filters.sort || 'score_desc'
    if (sort === 'score_desc') list = list.sort((a, b) => b.riskScore - a.riskScore || b.volume12m - a.volume12m)
    if (sort === 'vol_desc') list = list.sort((a, b) => b.volume12m - a.volume12m)
    if (sort === 'rules_desc') list = list.sort((a, b) => b.hitRules.length - a.hitRules.length)
    return list
  }

  const toggleTag = (partnerId: string, tag: ListTag) => {
    const partner = getPartner(partnerId)
    if (!partner) return null
    const state = loadState()
    const current = new Set(state.partnerTags[partnerId] || partner.listTags)
    if (current.has(tag)) current.delete(tag)
    else current.add(tag)
    state.partnerTags[partnerId] = [...current]
    saveState(state)
    return getPartner(partnerId)
  }

  const removeTag = (partnerId: string, tag: ListTag) => {
    const partner = getPartner(partnerId)
    if (!partner) return null
    const state = loadState()
    state.partnerTags[partnerId] = (state.partnerTags[partnerId] || partner.listTags).filter((item) => item !== tag)
    saveState(state)
    return getPartner(partnerId)
  }

  const getRules = (): PartnerRule[] => {
    const state = loadState()
    return seed.rules.map((rule) => ({ ...rule, ...(state.ruleUpdates[rule.code] || {}) }))
  }

  const updateRule = (code: string, patch: Partial<Pick<PartnerRule, 'enabled' | 'threshold' | 'weight'>>) => {
    const state = loadState()
    state.ruleUpdates[code] = { ...(state.ruleUpdates[code] || {}), ...patch }
    saveState(state)
    return getRules().find((item) => item.code === code) || null
  }

  const getNoiseFilters = () => {
    const state = loadState()
    return [
      ...seed.noiseFilters.filter((item) => !state.removedNoise.includes(item.id)),
      ...state.extraNoise,
    ]
  }

  const addNoiseFilter = (payload: { type: string; value: string; reason: string }) => {
    const state = loadState()
    const record: PartnerNoiseFilter = {
      id: `NF-${Date.now()}`,
      type: payload.type,
      value: payload.value,
      reason: payload.reason || '人工核实公共特征',
      affected: 0,
      addedBy: '当前用户',
      date: new Date().toISOString().slice(0, 10),
    }
    state.extraNoise.push(record)
    saveState(state)
    return record
  }

  const removeNoiseFilter = (id: string) => {
    const state = loadState()
    state.removedNoise.push(id)
    state.extraNoise = state.extraNoise.filter((item) => item.id !== id)
    saveState(state)
  }

  const searchPersons = (keyword: string) => {
    const q = keyword.trim().toLowerCase()
    return seed.persons.filter((item) => !q || item.name.toLowerCase().includes(q) || item.phoneMasked.includes(q) || item.personKey.toLowerCase().includes(q))
  }

  const expandDemoGraph = (centerId: string, depth: number, types: string[]) => {
    const allowed = new Set(types)
    const edges = seed.graph.edges.filter((edge) => allowed.has(edge.type))
    const nodeIds = new Set<string>([centerId])
    for (let hop = 0; hop < depth; hop += 1) {
      edges.forEach((edge) => {
        if (nodeIds.has(edge.source)) nodeIds.add(edge.target)
        if (nodeIds.has(edge.target)) nodeIds.add(edge.source)
      })
    }
    return {
      nodes: seed.graph.nodes.filter((node) => nodeIds.has(node.id)),
      edges: edges.filter((edge) => nodeIds.has(edge.source) && nodeIds.has(edge.target)),
      focusIds: [centerId],
    }
  }

  const findShortestPaths = (source: string, target: string, maxHop: number, types: string[]): PartnerPathResult[] => {
    const allowed = new Set(types)
    const edges = seed.graph.edges.filter((edge) => allowed.has(edge.type))
    const adj: Record<string, Array<{ to: string; idx: number }>> = {}
    edges.forEach((edge, idx) => {
      ;(adj[edge.source] ||= []).push({ to: edge.target, idx })
      ;(adj[edge.target] ||= []).push({ to: edge.source, idx })
    })
    const paths: PartnerPathResult[] = []
    let bestLen = Infinity
    const queue: Array<[string, string[], number[]]> = [[source, [source], []]]
    while (queue.length) {
      const [node, nodePath, edgePath] = queue.shift() as [string, string[], number[]]
      if (edgePath.length > maxHop || edgePath.length > bestLen) continue
      if (node === target && edgePath.length) {
        bestLen = edgePath.length
        paths.push({ nodes: nodePath, edges: edgePath })
        continue
      }
      for (const next of adj[node] || []) {
        if (!nodePath.includes(next.to)) queue.push([next.to, [...nodePath, next.to], [...edgePath, next.idx]])
      }
    }
    return paths
  }

  const graphFromPaths = (paths: PartnerPathResult[], types: string[]) => {
    const allowed = new Set(types)
    const edges = seed.graph.edges.filter((edge) => allowed.has(edge.type))
    const nodeIds = new Set<string>()
    const edgeIdx = new Set<number>()
    paths.forEach((path) => {
      path.nodes.forEach((id) => nodeIds.add(id))
      path.edges.forEach((idx) => edgeIdx.add(idx))
    })
    return {
      nodes: seed.graph.nodes.filter((node) => nodeIds.has(node.id)),
      edges: [...edgeIdx].map((idx) => edges[idx]).filter(Boolean),
    }
  }

  const neighborhood = (partnerId: string, depth = 2) => expandDemoGraph(partnerId, depth, seed.graph.edges.map((edge) => edge.type))

  const resetDemo = () => sessionStorage.removeItem(STORE_KEY)

  return {
    seed,
    summary: seed.summary,
    trends: seed.trends,
    departments: seed.departments,
    ruleHitStats: seed.ruleHitStats,
    industries: seed.industries,
    clusters: seed.clusters,
    persons: seed.persons,
    graph: seed.graph,
    getPartners,
    getPartner,
    listPartners,
    toggleTag,
    removeTag,
    getRules,
    updateRule,
    getNoiseFilters,
    addNoiseFilter,
    removeNoiseFilter,
    searchPersons,
    getPerson: (key: string) => seed.persons.find((item) => item.personKey === key) || null,
    getCluster: (id: string) => seed.clusters.find((item) => item.id === id) || null,
    expandDemoGraph,
    findShortestPaths,
    graphFromPaths,
    neighborhood,
    resetDemo,
  }
}

export const partnerQuery = partnerQueryRepository()
