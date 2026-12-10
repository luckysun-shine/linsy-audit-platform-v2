import request from '@/utils/request'

export type RequirementStatus = 'pending' | 'processing' | 'acceptance' | 'completed' | 'cancelled'
export type RequirementPriority = 'low' | 'normal' | 'high' | 'urgent'
export type DeliveryStatus = 'pending' | 'in_progress' | 'completed' | 'blocked'

export interface RequirementDelivery {
  id: string
  sequenceNo: number
  type: 'analysis' | 'sql' | 'sample' | 'final' | 'acceptance'
  title: string
  status: DeliveryStatus
  plannedAt: string
  completedAt: string
  sqlVersion: number
  sqlCode: string
  resultNote: string
  createdBy: string
  createdAt: string
}

export interface DataRequirement {
  id: string
  code: string
  title: string
  description: string
  dataScope: string
  requestedOn: string
  requester: string
  department: string
  priority: RequirementPriority
  assignee: string
  status: RequirementStatus
  expectedDate: string
  completedDate: string
  progress: number
  version: number
  projectId: string
  projectName: string
  sql: string
  deliveryResult: string
  acceptanceNote: string
  blockReason: string
  deliveries: RequirementDelivery[]
  updatedAt: string
}

export interface RequirementSummary {
  total: number
  active: number
  pending: number
  processing: number
  acceptance: number
  completed: number
  completionRate: number
  overdue: number
  dueSoon: number
  urgent: number
  deliveredThisMonth: number
  averageDeliveryDays: number
}

interface Envelope<T> { code: string; message: string; data: T }

export interface DataRequirementImportReport {
  total: number
  inserted?: number
  updated?: number
  skipped?: number
  errors?: Array<{ rowNo: number; message: string }>
}

export const dataRequirementApi = {
  list: (params: { status?: string; priority?: string; keyword?: string } = {}) =>
    request.get<unknown, Envelope<DataRequirement[]>>('/v2/data-requirements', { params }),
  get: (id: string) => request.get<unknown, Envelope<DataRequirement>>(`/v2/data-requirements/${id}`),
  summary: () => request.get<unknown, Envelope<RequirementSummary>>('/v2/data-requirements/summary'),
  downloadImportTemplate: () =>
    request.get<unknown, Blob>('/v2/data-requirements/import-template', { responseType: 'blob' } as any),
  importLedger: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request.post<unknown, Envelope<DataRequirementImportReport>>('/v2/data-requirements/import', form)
  },
  create: (data: Partial<DataRequirement>) => request.post<unknown, Envelope<DataRequirement>>('/v2/data-requirements', data),
  update: (id: string, data: Partial<DataRequirement> & { version: number; changeNote?: string }) =>
    request.put<unknown, Envelope<DataRequirement>>(`/v2/data-requirements/${id}`, data),
  addDelivery: (id: string, data: Partial<RequirementDelivery>) =>
    request.post<unknown, Envelope<DataRequirement>>(`/v2/data-requirements/${id}/deliveries`, data),
  updateDelivery: (id: string, deliveryId: string, data: Partial<RequirementDelivery>) =>
    request.put<unknown, Envelope<DataRequirement>>(`/v2/data-requirements/${id}/deliveries/${deliveryId}`, data),
  deleteDelivery: (id: string, deliveryId: string) =>
    request.delete<unknown, Envelope<DataRequirement>>(`/v2/data-requirements/${id}/deliveries/${deliveryId}`),
  revisions: (id: string) => request.get<unknown, Envelope<Array<{
    id: string; revisionNo: number; action: string; changeNote: string; createdAt: string
  }>>>(`/v2/data-requirements/${id}/revisions`),
}
