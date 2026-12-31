import { getToken } from '@/utils/auth'

export interface SyncConnection {
  name?: string
  host?: string
  port?: number | string
  ident_type?: string
  service_name?: string
  username?: string
  expire_at?: string
  jumpserver_url?: string
  note?: string
  client_lib?: string
  password_set?: boolean
  status?: string
  last_test_message?: string
  last_test_at?: string
  last_test_ok?: number | null
}

export interface SyncColumn {
  name: string
  oracle_type?: string
  oracle_label?: string
  precision?: number | null
  scale?: number | null
  length?: number | null
  mysql_type?: string
  warning?: string | null
  supported?: boolean
  selected?: boolean
  pk?: boolean
}

export interface SyncTable {
  source_kind?: 'table' | 'query'
  source_schema: string
  source_table: string
  source_sql?: string | null
  target_db: string
  target_table: string
  mode: string
  pk_columns: string[]
  watermark_column?: string | null
  columns: SyncColumn[]
  landing_exists?: boolean
}

export interface SyncMysqlColumn {
  name: string
  column_type: string
  data_type?: string
  nullable?: boolean
  column_key?: string
}

export interface SyncProcParam {
  name?: string
  kind: 'biz_date' | 'today' | 'yesterday' | 'const' | 'expr'
  value?: string
  data_type?: string
  mode?: string
}

export interface SyncProgram {
  id: number
  name: string
  description?: string
  enabled: number | boolean
  table_count?: number
  mode_label?: string
  used_by?: string[]
  last_run?: string
  last_status?: string
  tables?: SyncTable[]
}

export interface SyncStep {
  step_type: 'extract' | 'procedure'
  program_id?: number | null
  program_name?: string
  table_count?: number
  proc_db?: string | null
  proc_name?: string | null
  param_mode?: string | null
  const_value?: string | null
  params?: SyncProcParam[]
  display_name?: string
}

export interface SyncPipeline {
  id: number
  name: string
  description?: string
  enabled: number | boolean
  schedule_mode: string
  schedule: Record<string, unknown>
  schedule_label?: string
  next_run?: string
  step_count?: number
  last_status?: string
  steps?: SyncStep[]
}

export interface SyncRunStep {
  seq: number
  step_type: string
  name_snapshot: string
  status: string
  error?: string | null
  detail?: { tables?: Array<Record<string, unknown>>; procedure?: string; db?: string; args?: unknown[] } | null
}

export interface SyncRun {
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
  ended_at?: string
  cancel_requested?: number
  steps?: SyncRunStep[]
  progress?: { percent: number; finished_steps: number; total_steps: number; message?: string; current_step?: string | null }
}

export interface SyncOverview {
  oracle: SyncConnection | null
  mysql: SyncConnection | null
  failed_today: number
  recent_runs: SyncRun[]
  enabled_pipelines: SyncPipeline[]
  upcoming: SyncPipeline | null
  program_count: number
  pipeline_count: number
}

export interface SyncRuntime {
  container: boolean
  timezone: string
  driver: string | null
  driver_path: string | null
  driver_source: string | null
  driver_fallback: boolean
  java_home: string | null
  error: string | null
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken()
  const response = await fetch(`/api/sync${path}`, {
    ...init,
    headers: {
      Accept: 'application/json',
      ...(init.body ? { 'Content-Type': 'application/json' } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init.headers || {}),
    },
  })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    const detail = data.detail || data.message || (response.status >= 500 ? '数据同步服务处理失败，请稍后重试' : '请求没有完成')
    throw new Error(typeof detail === 'string' ? detail : '请求没有完成')
  }
  return data as T
}

export const syncApi = {
  overview: () => request<SyncOverview>('/api/overview'),
  runtime: (clientLib?: string) => request<SyncRuntime>(clientLib === undefined ? '/api/runtime' : `/api/runtime?client_lib=${encodeURIComponent(clientLib)}`),
  databases: () => request<{ databases: string[] }>('/api/mysql/databases'),
  connections: () => request<{ oracle: SyncConnection | null; mysql: SyncConnection | null }>('/api/connections'),
  saveConnection: (kind: 'oracle' | 'mysql', body: Record<string, unknown>) => request<SyncConnection>(`/api/connections/${kind}`, { method: 'POST', body: JSON.stringify(body) }),
  testConnection: (kind: 'oracle' | 'mysql', body: Record<string, unknown>) => request<{ ok: boolean; message: string }>(`/api/connections/${kind}/test`, { method: 'POST', body: JSON.stringify(body) }),
  programs: () => request<{ programs: SyncProgram[] }>('/api/programs'),
  program: (id: number) => request<SyncProgram>(`/api/programs/${id}`),
  saveProgram: (id: number | null, body: Record<string, unknown>) => request<{ id: number }>(id ? `/api/programs/${id}` : '/api/programs', { method: id ? 'PUT' : 'POST', body: JSON.stringify(body) }),
  copyProgram: (id: number) => request<{ id: number }>(`/api/programs/${id}/copy`, { method: 'POST', body: '{}' }),
  enableProgram: (id: number, enabled: boolean) => request(`/api/programs/${id}/enabled`, { method: 'POST', body: JSON.stringify({ enabled }) }),
  deleteProgram: (id: number) => request(`/api/programs/${id}`, { method: 'DELETE' }),
  runProgram: (id: number, bizDate: string) => request<{ id: number }>(`/api/programs/${id}/run`, { method: 'POST', body: JSON.stringify({ biz_date: bizDate }) }),
  schemas: () => request<{ schemas: string[] }>('/api/oracle/schemas'),
  tables: async (schema: string) => {
    const data = await request<{ tables: Array<string | { name: string }> }>(`/api/oracle/tables?schema=${encodeURIComponent(schema)}`)
    return { tables: data.tables.map(item => typeof item === 'string' ? item : item.name) }
  },
  columns: (schema: string, table: string) => request<{ primary_key: string[]; columns: SyncColumn[] }>(`/api/oracle/columns?schema=${encodeURIComponent(schema)}&table=${encodeURIComponent(table)}`),
  queryColumns: (sql: string) => request<{ primary_key: string[]; columns: SyncColumn[] }>('/api/oracle/query-columns', { method: 'POST', body: JSON.stringify({ sql }) }),
  mysqlColumns: (database: string, table: string) => request<{ exists: boolean; columns: SyncMysqlColumn[] }>(`/api/mysql/columns?database=${encodeURIComponent(database)}&table=${encodeURIComponent(table)}`),
  pipelines: () => request<{ pipelines: SyncPipeline[] }>('/api/pipelines'),
  pipeline: (id: number) => request<SyncPipeline>(`/api/pipelines/${id}`),
  savePipeline: (id: number | null, body: Record<string, unknown>) => request<{ id: number }>(id ? `/api/pipelines/${id}` : '/api/pipelines', { method: id ? 'PUT' : 'POST', body: JSON.stringify(body) }),
  copyPipeline: (id: number) => request<{ id: number }>(`/api/pipelines/${id}/copy`, { method: 'POST', body: '{}' }),
  enablePipeline: (id: number, enabled: boolean) => request(`/api/pipelines/${id}/enabled`, { method: 'POST', body: JSON.stringify({ enabled }) }),
  deletePipeline: (id: number) => request(`/api/pipelines/${id}`, { method: 'DELETE' }),
  runPipeline: (id: number, bizDate: string) => request<{ id: number }>(`/api/pipelines/${id}/run`, { method: 'POST', body: JSON.stringify({ biz_date: bizDate }) }),
  procedures: (database: string) => request<{ procedures: string[] }>(`/api/mysql/procedures?database=${encodeURIComponent(database)}`),
  procedureParams: (database: string, name: string) => request<{ params: Array<{ name: string; data_type?: string; mode?: string; position?: number }> }>(`/api/mysql/procedure-params?database=${encodeURIComponent(database)}&name=${encodeURIComponent(name)}`),
  runs: (status = 'all', trigger = 'all', q = '') => request<{ runs: SyncRun[] }>(`/api/runs?status=${encodeURIComponent(status)}&trigger=${encodeURIComponent(trigger)}&q=${encodeURIComponent(q)}`),
  run: (id: number) => request<SyncRun>(`/api/runs/${id}`),
  cancelRun: (id: number) => request(`/api/runs/${id}/cancel`, { method: 'POST', body: '{}' }),
  rerun: (id: number, mode: string, bizDate?: string) => request<{ id: number }>(`/api/runs/${id}/rerun`, { method: 'POST', body: JSON.stringify({ mode, biz_date: bizDate }) }),
  settings: () => request<Record<string, number>>('/api/settings'),
  saveSettings: (body: Record<string, number>) => request<Record<string, number>>('/api/settings', { method: 'PUT', body: JSON.stringify(body) }),
}

export function syncStatusTone(status?: string) {
  if (!status) return ''
  if (['有效', '连通', '成功', '沿用上次成功'].includes(status)) return 'ui-status--success'
  if (['即将过期', '执行中', '排队中', '跳过'].includes(status)) return 'ui-status--warning'
  if (['已过期', '失败', '未通过测试'].includes(status)) return 'ui-status--danger'
  if (['未执行', '已取消'].includes(status)) return 'ui-status--info'
  return ''
}

export function syncTime(value?: string | null) {
  return value ? value.slice(5, 16).replace('T', ' ') : '—'
}

export function syncError(err: unknown, fallback: string) {
  return err instanceof Error && err.message ? err.message : fallback
}

export const SYNC_IDENT = /^[\p{L}_][\p{L}\p{N}_$#]{0,127}$/u
export const SYNC_MYSQL_TYPE = /^(BIGINT|DOUBLE|TEXT|LONGTEXT|DATETIME|DATETIME\(6\)|VARCHAR\(\d{1,4}\)|VARBINARY\(\d{1,3}\)|DECIMAL\(\d{1,2},\d{1,2}\))$/

export function yesterday() {
  const date = new Date()
  date.setDate(date.getDate() - 1)
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${month}-${day}`
}
