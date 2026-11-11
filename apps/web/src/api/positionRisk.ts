import request from '@/utils/request'
import type { ApiEnvelope } from '@/api/core/types'

export interface PositionRiskDimension {
  id?:string; code:string; name:string; category:string; description?:string
  sortOrder:number; enabled:boolean
}
export interface PositionRiskRule {
  id?:string; code:string; name:string; description?:string; dimensionCodes:string[]
  highRiskThreshold:{count:number;mediumCount:number}
  mediumRiskThreshold:{count:number;mediumCount:number}
  sortOrder:number; enabled:boolean
}
export interface PositionRiskVersion {
  id:string; versionCode:string; name:string; description?:string; status:'draft'|'published'|'archived'
  sourceVersionId?:string; createdBy:string; publishedBy?:string; publishedAt?:string; publishNote?:string
  dimensionCount:number; ruleCount:number; createdAt:string; updatedAt:string
  dimensions?:PositionRiskDimension[]; rules?:PositionRiskRule[]
}
export interface PositionRiskValidation {
  valid:boolean; errors:string[]; dimensionCount:number; ruleCount:number; legacyBaseline:boolean
}

export const positionRiskRepository={
  versions:(status?:string)=>request.get<unknown,ApiEnvelope<PositionRiskVersion[]>>('/v2/risk/position/versions',{params:{status}}),
  current:()=>request.get<unknown,ApiEnvelope<PositionRiskVersion|null>>('/v2/risk/position/versions/current'),
  detail:(id:string)=>request.get<unknown,ApiEnvelope<PositionRiskVersion>>(`/v2/risk/position/versions/${id}`),
  create:(payload:{versionCode:string;name:string;description?:string;sourceVersionId?:string})=>request.post<unknown,ApiEnvelope<PositionRiskVersion>>('/v2/risk/position/versions',payload),
  saveConfig:(id:string,payload:{name?:string;description?:string;dimensions:PositionRiskDimension[];rules:PositionRiskRule[]})=>request.put<unknown,ApiEnvelope<PositionRiskVersion&{validation:PositionRiskValidation}>>(`/v2/risk/position/versions/${id}/config`,payload),
  validate:(id:string)=>request.post<unknown,ApiEnvelope<PositionRiskValidation>>(`/v2/risk/position/versions/${id}/validate`),
  publish:(id:string,publishNote:string)=>request.post<unknown,ApiEnvelope<PositionRiskVersion>>(`/v2/risk/position/versions/${id}/publish`,{publishNote}),
  clone:(id:string,payload:{versionCode:string;name:string;description?:string})=>request.post<unknown,ApiEnvelope<PositionRiskVersion>>(`/v2/risk/position/versions/${id}/clone`,payload),
  trial:(id:string,records:Record<string,unknown>[])=>request.post<unknown,ApiEnvelope<unknown>>(`/v2/risk/position/versions/${id}/trial`,{records}),
}
