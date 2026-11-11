import request from '@/utils/request'
import type { ApiEnvelope, PageResult } from '@/api/core/types'

export interface HealthStatus {
  service: string
  version?: string
  environment?: string
  status: 'UP' | 'READY'
  timestamp: string
  checks?: Record<string, 'UP' | 'DOWN'>
}

export const systemRepository = {
  live: () => request.get<unknown, ApiEnvelope<HealthStatus>>('/v2/health/live'),
  ready: () => request.get<unknown, ApiEnvelope<HealthStatus>>('/v2/health/ready'),
}

export type UserStatus = 'active' | 'disabled' | 'pending'
export interface RoleItem { id:string; code:string; name:string; description?:string; permissions:string[]; userCount:number }
export interface DataScopeItem { id?:string; type:'all'|'department'|'department_and_children'|'self'|'custom'; value?:string }
export interface UserItem {
  id:string; username:string; employeeNo?:string; name:string; email?:string; phone?:string
  departmentId?:string; status:UserStatus; lastLoginAt?:string; roles:RoleItem[]
  permissions:string[]; dataScopes:DataScopeItem[]
}
export interface PermissionItem { id:string; code:string; name:string; module:string }
export interface OperationLogItem {
  id:string; actorId?:string; action:string; resourceType:string; resourceId?:string
  detail?:Record<string,unknown>; traceId?:string; createdAt:string
}
export type ParameterValueType = 'string'|'integer'|'number'|'boolean'|'json'
export interface SystemParameterItem {
  id:string; key:string; group:string; label:string; value:unknown; hasValue:boolean
  valueType:ParameterValueType; encrypted:boolean; version:number; description?:string
  updatedBy?:string; updatedAt:string
}
export interface SystemParameterPayload {
  key:string; group:string; label:string; value:unknown; valueType:ParameterValueType
  encrypted?:boolean; description?:string; changeNote?:string
}
export interface DictionaryItem {
  id:string; type:string; code:string; label:string; value?:string; parentCode?:string
  sortOrder:number; status:'active'|'disabled'; description?:string
  extra:Record<string,unknown>; updatedAt:string
}
export interface UserQuery { page?:number; pageSize?:number; keyword?:string; status?:string; departmentId?:string }
export interface UserPayload {
  username?:string; password?:string; name:string; employeeNo?:string; email?:string; phone?:string
  departmentId?:string; status:UserStatus; roleIds:string[]
}

export const accessRepository = {
  users: (params:UserQuery) => request.get<unknown,ApiEnvelope<PageResult<UserItem>>>('/v2/system/users',{params}),
  createUser: (payload:UserPayload) => request.post<unknown,ApiEnvelope<UserItem>>('/v2/system/users',payload),
  updateUser: (id:string,payload:Partial<UserPayload>) => request.patch<unknown,ApiEnvelope<UserItem>>(`/v2/system/users/${id}`,payload),
  roles: () => request.get<unknown,ApiEnvelope<RoleItem[]>>('/v2/system/roles'),
  createRole: (payload:{code:string;name:string;description?:string;permissions:string[]}) => request.post<unknown,ApiEnvelope<RoleItem>>('/v2/system/roles',payload),
  updateRole: (id:string,payload:{name?:string;description?:string;permissions?:string[]}) => request.patch<unknown,ApiEnvelope<RoleItem>>(`/v2/system/roles/${id}`,payload),
  permissions: () => request.get<unknown,ApiEnvelope<PermissionItem[]>>('/v2/system/permissions'),
  replaceScopes: (id:string,scopes:DataScopeItem[]) => request.put<unknown,ApiEnvelope<DataScopeItem[]>>(`/v2/system/users/${id}/data-scopes`,scopes),
  logs: (params:{page?:number;pageSize?:number}) => request.get<unknown,ApiEnvelope<PageResult<OperationLogItem>>>('/v2/system/operation-logs',{params}),
}

export const configurationRepository = {
  parameters: (group?:string) => request.get<unknown,ApiEnvelope<SystemParameterItem[]>>('/v2/system/parameters',{params:{group}}),
  saveParameters: (items:SystemParameterPayload[]) => request.put<unknown,ApiEnvelope<SystemParameterItem[]>>('/v2/system/parameters',{items}),
  parameterHistory: (key:string) => request.get<unknown,ApiEnvelope<unknown[]>>(`/v2/system/parameters/${encodeURIComponent(key)}/history`),
  rollbackParameter: (key:string,version:number,changeNote?:string) => request.post<unknown,ApiEnvelope<SystemParameterItem>>(`/v2/system/parameters/${encodeURIComponent(key)}/rollback`,{version,changeNote}),
  dictionaries: (params?:{type?:string;status?:string}) => request.get<unknown,ApiEnvelope<DictionaryItem[]>>('/v2/system/dictionaries',{params}),
  createDictionary: (payload:Omit<DictionaryItem,'id'|'updatedAt'>) => request.post<unknown,ApiEnvelope<DictionaryItem>>('/v2/system/dictionaries',payload),
  updateDictionary: (id:string,payload:Partial<DictionaryItem>) => request.patch<unknown,ApiEnvelope<DictionaryItem>>(`/v2/system/dictionaries/${id}`,payload),
}
