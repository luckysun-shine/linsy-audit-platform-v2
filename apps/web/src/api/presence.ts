import request from '@/utils/request'

interface Envelope<T> {
  code: string | number
  message: string
  data: T
}

export interface PresenceHealth {
  status: 'UP' | 'DOWN'
  configured?: boolean
  rowCount?: number
  dateFrom?: string
  dateTo?: string
  message?: string
}

export interface PresenceNote {
  id: string
  author: string
  time: string
  content: string
  employeeNo?: string
  bizDate?: string
}

export interface PresenceSegment {
  track: string
  trackLabel?: string
  segmentType?: string
  time: string
  sortTime?: string
  seq?: number
  label: string
  place: string
  source: string
  sourceId: string
  marked?: boolean
  hasPhoto?: boolean
  intranetLabel?: string
  terminalIp?: string
  macAddr?: string
  terminalName?: string
  terminalUser?: string
  assetNo?: string
  mergedCount?: number
  mergedLastTime?: string
  mergedIds?: string[]
}

export interface PresenceMarkDetail {
  title: string
  detail?: string
  ruleCode?: string
  severity?: string
}

export interface PresenceTerminalSession {
  sessionId: string
  terminalIp?: string
  macAddr?: string
  terminalName?: string
  terminalUser?: string
  assetNo?: string
  startTime?: string
  endTime?: string
  activeMinutes?: number
  intranetLabel?: string
}

export interface PresenceRow {
  id: string
  date: string
  org: string
  orgFull?: string
  employeeNo: string
  name: string
  homeSite?: string
  expectType: string
  expectText: string
  expectSite?: string
  expectCity?: string
  expectDocType?: string
  expectDocNo?: string
  trajectory: string
  startPlace: string
  endPlace: string
  cityPath: string
  pattern: string
  signal: string
  marks: string[]
  markDetails?: PresenceMarkDetail[]
  hasFace?: boolean
  hasSession?: boolean
  hasRemoteSession?: boolean
  hasPunch?: boolean
  hasVehicle?: boolean
  hasTicket?: boolean
  travelCity?: string
  travelRequestNo?: string
  punchIn?: string
  punchOut?: string
  punchCount?: number
  facePassCount?: number
  faceFirstIn?: string
  faceLastOut?: string
  activeMinutes?: number
  segmentCount?: number
  ticketLinkStatus?: string
  terminalIps?: string[]
  terminalMacs?: string[]
  terminalNames?: string[]
  terminalSessions?: PresenceTerminalSession[]
  segments: {
    timeline: PresenceSegment[]
    declared?: PresenceSegment[]
    observed?: PresenceSegment[]
    support?: PresenceSegment[]
  }
  segmentsLoaded?: boolean
  notes: PresenceNote[]
}

export interface PresenceOrgDay {
  org: string
  date: string
  person_day: number
  on_site: number
  short_leave: number
  travel: number
  base_during_travel: number
  punch_only: number
  remote_online: number
  leave_or_rest: number
  unknown: number
  marked: number
  with_face?: number
  with_session?: number
  with_remote_session?: number
  with_punch?: number
  with_vehicle?: number
  with_ticket?: number
}

export interface PresenceBundle {
  BATCH_LABEL: string
  dateFrom: string
  dateTo: string
  orgs: string[]
  orgsByMonth?: Record<string, string[]>
  latestFreezeYm?: string
  ORG_DAYS: PresenceOrgDay[]
  ROWS: PresenceRow[]
  SOURCE_DOCS?: Record<string, PresenceSourceDoc>
  meta?: { rowCount?: number; orgCount?: number; segmentCount?: number; markCount?: number }
}

export interface PresenceSourceDoc {
  type: string
  title: string
  subtitle?: string
  hasPhoto?: boolean
  photoId?: string
  fields: Array<[string, string]>
}

export interface PresenceDataIssue {
  issue_id?: string
  issue_type?: string
  object_key?: string
  employee_no?: string
  biz_date?: string
  issue_status?: string
  opened_at?: string
  resolved_at?: string
  [key: string]: unknown
}

const BASE = '/v2/presence'

export interface PresenceStagingSource {
  key: string
  label: string
  table: string
  accept: string[]
  hint: string
  rowCount: number
  dateFrom?: string | null
  dateTo?: string | null
  batchCount: number
  lastLoad?: string | null
}

export interface PresenceStagingJob {
  id: string
  type?: string
  status: string
  startedAt?: string | null
  finishedAt?: string | null
  source?: string
  mode?: string
  filename?: string
  step?: string
  error?: string
  parsed?: number
  inserted?: number
  deleted?: number
  after?: number
  rebuiltDays?: number
  rebuild?: boolean
  rebuildTotal?: number
  heartbeatAt?: string
  action?: string
  dateFrom?: string | null
  dateTo?: string | null
  current?: number
  total?: number
  percent?: number
  currentDate?: string
  tables?: Record<string, { before: number; after: number; removed: number }>
}

export interface PresenceWarehouseStatus {
  dwsFrom?: string | null
  dwsTo?: string | null
  dwsDays: number
  dwsRows: number
  attendanceFrom?: string | null
  attendanceTo?: string | null
  suggestedFrom: string
  suggestedTo: string
  actions: Array<{ key: string; label: string }>
}

export interface PresenceStagingOverview {
  sources: PresenceStagingSource[]
  jobs: PresenceStagingJob[]
  running: boolean
  warehouse?: PresenceWarehouseStatus
}

export const presenceApi = {
  health: () => request.get<unknown, Envelope<PresenceHealth>>(`${BASE}/health`, { silentError: true } as never),
  bundle: (params: { from?: string; to?: string; includeSegments?: number | boolean } = {}) =>
    request.get<unknown, Envelope<PresenceBundle>>(`${BASE}/bundle`, { params, timeout: 180000 } as never),
  dayTimeline: (employeeNo: string, date: string) =>
    request.get<unknown, Envelope<{ employeeNo: string; bizDate: string; timeline: PresenceSegment[] }>>(
      `${BASE}/day-timeline`,
      { params: { employeeNo, date } },
    ),
  sourceDoc: (source: string, id: string, extra: { employeeNo?: string; date?: string } = {}) =>
    request.get<unknown, Envelope<PresenceSourceDoc>>(`${BASE}/source-doc`, { params: { source, id, ...extra } }),
  facePhoto: (id: string) =>
    request.get<unknown, Blob>(`${BASE}/face-photo`, { params: { id }, responseType: 'blob', timeout: 30000 } as never),
  addNote: (payload: { employeeNo: string; bizDate: string; content: string; author?: string }) =>
    request.post<unknown, Envelope<PresenceNote>>(`${BASE}/notes`, payload),
  deleteNote: (noteId: string) => request.delete<unknown, Envelope<{ id: string }>>(`${BASE}/notes/${encodeURIComponent(noteId)}`),
  dataIssues: () => request.get<unknown, Envelope<{ items: PresenceDataIssue[]; total: number }>>(`${BASE}/data-issues`),
  staging: () => request.get<unknown, Envelope<PresenceStagingOverview>>(`${BASE}/staging`),
  stagingJob: (jobId: string) => request.get<unknown, Envelope<PresenceStagingJob>>(`${BASE}/staging/jobs/${encodeURIComponent(jobId)}`, { silentError: true } as never),
  importStaging: (payload: { source: string; mode: 'full' | 'incremental'; file: File }) => {
    const form = new FormData()
    form.append('source', payload.source)
    form.append('mode', payload.mode)
    form.append('file', payload.file)
    return request.post<unknown, Envelope<{ id: string; status: string }>>(`${BASE}/staging/import`, form, { timeout: 300000 } as never)
  },
  compactStaging: () => request.post<unknown, Envelope<{ id: string; status: string }>>(`${BASE}/staging/compact`),
  runWarehouse: (payload: { action: string; dateFrom?: string; dateTo?: string }) =>
    request.post<unknown, Envelope<{ id: string; status: string }>>(`${BASE}/staging/warehouse`, payload),
}
