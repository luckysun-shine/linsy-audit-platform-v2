import request from '@/utils/request'

interface Envelope<T> {
  code: string | number
  message: string
  data: T
  tip?: string
}

export interface TravelBatchMeta {
  batchId?: string
  etlTime?: string
}

export interface TravelLedgerRow {
  tripId?: string
  applyNo?: string
  applicantName?: string
  applicantEmp?: string
  deptName?: string
  applyStatus?: string
  travelType?: string
  startTime?: string
  endTime?: string
  destList?: string
  memberCnt?: number
  linkedAirCnt?: number
  linkedTrainCnt?: number
  linkedHotelCnt?: number
  hasTravelReport?: string
  complianceSummary?: string
  maxRisk?: string
  [key: string]: unknown
}

export interface TravelLedgerResult {
  list: TravelLedgerRow[]
  total: number
  hasMore: boolean
  batchMeta: TravelBatchMeta
  tip?: string
}

const BASE = '/v2/reports/travel-compliance'

export const travelComplianceApi = {
  queryLedger: (params: Record<string, unknown>) =>
    request.get<unknown, Envelope<TravelLedgerResult>>(BASE + '/ledger', { params, timeout: 180000 } as any),

  tripDetail: (tripId: string) =>
    request.get<unknown, Envelope<Record<string, unknown>>>(`${BASE}/trip/${encodeURIComponent(tripId)}`, {
      timeout: 120000,
    } as any),

  exportLedger: (params: Record<string, unknown>, format: 'excel' | 'csv' = 'excel') =>
    request.get(BASE + '/export', {
      params: { ...params, format },
      responseType: 'blob',
      timeout: 300000,
    } as any),

  analysis: (params: Record<string, unknown>) =>
    request.get<unknown, Envelope<Record<string, any>>>(BASE + '/analysis', { params, timeout: 180000 } as any),

  findings: (params: Record<string, unknown>) =>
    request.get<unknown, Envelope<Record<string, any>>>(BASE + '/findings', { params, timeout: 60000 } as any),

  finding: (findingId: string) =>
    request.get<unknown, Envelope<Record<string, any>>>(`${BASE}/finding/${encodeURIComponent(findingId)}`, {
      timeout: 60000,
    } as any),

  employee: (empK: string) =>
    request.get<unknown, Envelope<Record<string, any>>>(`${BASE}/employee/${encodeURIComponent(empK)}`, {
      timeout: 60000,
    } as any),
}

/** Compatibility wrappers matching the old report.js names. */
export function getTravelComplianceReportDetail(params: Record<string, unknown>) {
  return travelComplianceApi.queryLedger(params)
}
export function getTravelComplianceAnalysis(params: Record<string, unknown>) {
  return travelComplianceApi.analysis(params)
}
export function getTravelComplianceFindings(params: Record<string, unknown>) {
  return travelComplianceApi.findings(params)
}
export function getTravelComplianceFinding(findingId: string) {
  return travelComplianceApi.finding(findingId)
}
export function getTravelComplianceEmployee(empK: string) {
  return travelComplianceApi.employee(empK)
}
export function getTravelComplianceTripDetail(tripId: string, params: Record<string, unknown> = {}) {
  return travelComplianceApi.tripDetail(tripId)
}
export function exportTravelComplianceLedger(params: Record<string, unknown>, format: 'excel' | 'csv' = 'excel') {
  return travelComplianceApi.exportLedger(params, format)
}
