import request from '@/utils/request'

export interface RoleSummary { id: string; code: string; name: string; permissions: string[] }
export interface DataScope { id: string; type: string; value?: string }
export interface CurrentUser {
  id: string; username: string; name: string; employeeNo?: string; departmentId?: string
  roles: RoleSummary[]; permissions: string[]; dataScopes: DataScope[]
}
export interface SessionPayload { accessToken: string; user: CurrentUser }

export const authApi = {
  login: (username: string, password: string) => request.post<any, { data: SessionPayload }>('/v2/auth/login', { username, password }),
  refresh: () => request.post<any, { data: SessionPayload }>('/v2/auth/refresh', undefined, { silentError: true } as any),
  me: () => request.get<any, { data: CurrentUser }>('/v2/auth/me'),
  logout: () => request.post('/v2/auth/logout', undefined, { silentError: true } as any),
}
