import request from '@/utils/request'
import type { ApiEnvelope, PageResult } from '@/api/core/types'

export type ImportError={row:number;field:string;column?:string|null;message:string}
export type ImportBatch={
  id:string;templateCode:string;templateVersion:string;status:string;originalName:string
  sheetName?:string;headerRow?:number;attachmentId:string;mapping:Record<string,string>
  context:Record<string,unknown>;summary:{missingHeaders?:string[];errorSamples?:ImportError[];riskDistribution?:{high:number;medium:number;low:number};[key:string]:unknown}
  totalCount:number;validCount:number;errorCount:number;failureMessage?:string|null
  committedAt?:string|null;rolledBackAt?:string|null;createdAt:string
}

export const importRepository={
  preflight:(file:File,templateCode:string,context:Record<string,unknown>={})=>{
    const form=new FormData();form.append('file',file);form.append('templateCode',templateCode);form.append('context',JSON.stringify(context))
    return request.post<unknown,ApiEnvelope<ImportBatch>>('/v2/imports/preflight',form)
  },
  downloadTemplate:(templateCode:string,context:Record<string,unknown>={})=>request.get<unknown,Blob>(`/v2/imports/templates/${encodeURIComponent(templateCode)}/download`,{params:context,responseType:'blob'} as any),
  batches:(params:{templateCode?:string;status?:string;page?:number;pageSize?:number}={})=>request.get<unknown,ApiEnvelope<PageResult<ImportBatch>>>('/v2/imports/batches',{params}),
  detail:(id:string,rowStatus?:string)=>request.get<unknown,ApiEnvelope<ImportBatch&{rows:unknown[]}>>(`/v2/imports/batches/${id}`,{params:{rowStatus}}),
  commit:(id:string)=>request.post<unknown,ApiEnvelope<ImportBatch>>(`/v2/imports/batches/${id}/commit`),
  rollback:(id:string)=>request.post<unknown,ApiEnvelope<ImportBatch>>(`/v2/imports/batches/${id}/rollback`),
}
