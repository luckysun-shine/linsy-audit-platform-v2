import request from '@/utils/request'

export type ProjectStatus = 'planning' | 'developing' | 'trial' | 'running' | 'maintenance' | 'disabled'
export type RunStatus = 'queued' | 'running' | 'success' | 'failed' | 'cancelled'

export interface ModelRunRecord {
  id: string
  runCode: string
  startedAt: string
  finishedAt: string
  trigger: string
  status: RunStatus
  duration: string
  durationSeconds: number
  rows: number
  operator: string
  message: string
  log: string
  sqlVersionId: string
}

export interface ModelDependency {
  id?: string
  sequenceNo: number
  type: 'table' | 'procedure' | 'script' | 'validation' | 'output'
  objectName: string
  description: string
  required: boolean
}

export interface ModelProject {
  id: string
  code: string
  name: string
  projectType: string
  businessDomain: string
  owner: string
  status: ProjectStatus
  version: string
  lockVersion: number
  description: string
  runCycle: string
  cron: string
  scheduleWindow: string
  scheduleEnabled: boolean
  retryEnabled: boolean
  retryCount: number
  timeoutMinutes: number
  alertOwners: string
  lastRunDate: string
  nextRunDate: string
  healthNote: string
  modelLogic: string
  inputScope: string
  rules: string[]
  outputDescription: string
  sqlCode: string
  sqlVersion: number
  sourceTables: string
  procedure: string
  updateOrder: string
  validationRule: string
  parameters: Array<Record<string, unknown>>
  outputLocation: string
  maintenanceNote: string
  dependencies: ModelDependency[]
  updatedAt: string
  runs: ModelRunRecord[]
}

interface Envelope<T> { code: string; message: string; data: T }

export function listModelProjects(params: { status?: string; keyword?: string } = {}) {
  return request.get<unknown, Envelope<ModelProject[]>>('/v2/model-projects', { params })
}

export function createModelProject(data: Partial<ModelProject>) {
  return request.post<unknown, Envelope<ModelProject>>('/v2/model-projects', data)
}

export function updateModelProject(id: string, data: Partial<ModelProject> & { lockVersion: number; changeNote?: string }) {
  return request.put<unknown, Envelope<ModelProject>>(`/v2/model-projects/${id}`, data)
}

export function executeModelProject(id: string) {
  return request.post<unknown, Envelope<ModelRunRecord>>(`/v2/model-projects/${id}/runs`, {})
}

export function listModelSqlVersions(id: string) {
  return request.get<unknown, Envelope<Array<{ id: string; versionNo: number; sqlCode: string; changeNote: string; createdAt: string }>>>(`/v2/model-projects/${id}/sql-versions`)
}

export function listModelProjectRevisions(id: string) {
  return request.get<unknown, Envelope<Array<{ id: string; revisionNo: number; snapshot: ModelProject; changeNote: string; createdAt: string }>>>(`/v2/model-projects/${id}/revisions`)
}
