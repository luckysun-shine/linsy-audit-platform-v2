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
  syncRunId?: number | null
  bizDate?: string
  syncRun?: SyncPipelineRun
}

export interface SyncPipelineOption {
  id: number
  name: string
  description: string
  enabled: boolean
  scheduleLabel: string
  stepCount: number
  lastStatus: string
}

export interface SyncPipelineRunStep {
  seq: number
  step_type: string
  name_snapshot: string
  status: string
  error?: string | null
  detail?: {
    tables?: Array<Record<string, unknown>>
    procedure?: string
    db?: string
    args?: unknown[]
  } | null
}

export interface SyncPipelineRun {
  id: number
  name_snapshot: string
  source_type: string
  source_id: number
  trigger_mode: string
  biz_date?: string
  status: string
  duration?: string
  error?: string | null
  failed_step?: string
  started_at?: string
  created_at?: string
  steps?: SyncPipelineRunStep[]
  progress?: { percent: number; finished_steps: number; total_steps: number; message?: string; current_step?: string | null }
}

export interface ModelSqlScript {
  id: string
  versionNo: number
  title: string
  sqlCode: string
  changeNote: string
  createdAt: string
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
  syncPipelineId: number | null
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
  ledgerCategory: string
  monitorCycle: string
  nextAction: string
  progress: number
  assistant: string
  planPriority: string
  plannedOnlineDate: string
  actualOnlineDate: string
  pendingSteps: number
  needsAttention: boolean
  cycleNote: string
  planDetail: string
  codeBackup: string
  codeNote: string
  sqlScripts: ModelSqlScript[]
  steps: Array<{ id: string; title: string; detail: string; status: 'pending' | 'done'; sortOrder: number; doneAt: string }>
  executions: Array<{ id: string; executedAt: string; result: string; summary: string; evidenceNote: string }>
}

export interface MonitorLedgerImportReport {
  total: number
  inserted?: number
  updated?: number
  skipped?: number
  statuses?: Record<string, number>
  categories?: Record<string, number>
  sample?: Array<Record<string, unknown>>
}

interface Envelope<T> { code: string; message: string; data: T }

export function listModelProjects(params: { status?: string; keyword?: string } = {}) {
  return request.get<unknown, Envelope<ModelProject[]>>('/v2/model-projects', { params })
}

export function downloadModelProjectImportTemplate() {
  return request.get<unknown, Blob>('/v2/model-projects/import-template', { responseType: 'blob' } as any)
}

export function importMonitorProjectLedger(file: File, options: { refresh?: boolean; preview?: boolean } = {}) {
  const form = new FormData()
  form.append('file', file)
  if (options.refresh) form.append('refresh', 'true')
  if (options.preview) form.append('preview', 'true')
  return request.post<unknown, Envelope<MonitorLedgerImportReport>>('/v2/model-projects/import', form)
}

export function createModelProject(data: Partial<ModelProject>) {
  return request.post<unknown, Envelope<ModelProject>>('/v2/model-projects', data)
}

export function updateModelProject(id: string, data: Partial<ModelProject> & { lockVersion: number; changeNote?: string }) {
  return request.put<unknown, Envelope<ModelProject>>(`/v2/model-projects/${id}`, data)
}

export function executeModelProject(id: string, data: { bizDate?: string; syncPipelineId?: number | null; trigger?: string } = {}) {
  return request.post<unknown, Envelope<ModelRunRecord>>(`/v2/model-projects/${id}/runs`, data)
}

export function listModelSyncPipelines() {
  return request.get<unknown, Envelope<SyncPipelineOption[]>>('/v2/model-projects/sync-pipelines')
}

export function getModelSyncRun(syncRunId: number) {
  return request.get<unknown, Envelope<SyncPipelineRun>>(`/v2/model-projects/sync-runs/${syncRunId}`)
}

export function refreshModelRunSync(projectId: string, runId: string) {
  return request.get<unknown, Envelope<ModelRunRecord>>(`/v2/model-projects/${projectId}/runs/${runId}/sync`)
}

export function listModelSqlVersions(id: string) {
  return request.get<unknown, Envelope<Array<{ id: string; versionNo: number; sqlCode: string; changeNote: string; createdAt: string }>>>(`/v2/model-projects/${id}/sql-versions`)
}

export function listModelProjectRevisions(id: string) {
  return request.get<unknown, Envelope<Array<{ id: string; revisionNo: number; snapshot: ModelProject; changeNote: string; createdAt: string }>>>(`/v2/model-projects/${id}/revisions`)
}

export function addModelProjectStep(id: string, data: { title: string; detail?: string; status?: 'pending' | 'done' }) {
  return request.post<unknown, Envelope<ModelProject>>(`/v2/model-projects/${id}/steps`, data)
}

export function updateModelProjectStep(id: string, stepId: string, data: { status?: 'pending' | 'done'; title?: string; detail?: string; sortOrder?: number }) {
  return request.put<unknown, Envelope<ModelProject>>(`/v2/model-projects/${id}/steps/${stepId}`, data)
}

export function deleteModelProjectStep(id: string, stepId: string) {
  return request.delete<unknown, Envelope<ModelProject>>(`/v2/model-projects/${id}/steps/${stepId}`)
}

export function createModelSqlScript(id: string, data: { title: string; sqlCode?: string }) {
  return request.post<unknown, Envelope<ModelProject>>(`/v2/model-projects/${id}/sql-scripts`, data)
}

export function updateModelSqlScript(id: string, scriptId: string, data: { title: string; sqlCode: string }) {
  return request.put<unknown, Envelope<ModelProject>>(`/v2/model-projects/${id}/sql-scripts/${scriptId}`, data)
}

export function deleteModelSqlScript(id: string, scriptId: string) {
  return request.delete<unknown, Envelope<ModelProject>>(`/v2/model-projects/${id}/sql-scripts/${scriptId}`)
}
