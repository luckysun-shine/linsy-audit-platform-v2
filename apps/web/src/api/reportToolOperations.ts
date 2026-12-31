import request from '@/utils/request'

interface Envelope<T>{code:string;message:string;data:T}
export interface OperationTask {code:string;reportId?:string;toolId?:string;name:string;status:'queued'|'running'|'completed'|'failed'|'cancelled';progress:number;format?:string;filters?:Record<string,unknown>;total?:number;completed?:number;requestedAt?:string;createdAt?:string;finishedAt:string;retentionUntil:string;operator:string;error:string;resultReady?:boolean;resultFileName?:string;downloadPath?:string}
export interface ReportOperation {id:string;name:string;category:string;owner:string;batch:string;priority:string;status:string;subscribed:boolean;lastUsedAt:string;accessCount:number;reconciliation:{filters:string;count:string;amount:string;export:string}}
export interface ToolOperation {id:string;name:string;path:string;category:string;subscribed:boolean;status:string;quota:{daily:number;used:number;remaining:number};retentionDays:number;inputModes:string[]}
export interface ReportWorkspace {persisted:boolean;migrationPending:boolean;subscriptionPersisted?:boolean;source:string;catalog:ReportOperation[];batches:Array<{code:string;name:string;scope:number;ready:number;status:string;targetDate:string;traffic:number}>;runs:OperationTask[];subscriptions:string[];summary:{total:number;ready:number;reconciling:number;running:number}}
export interface ToolWorkspace {persisted:boolean;migrationPending:boolean;subscriptionPersisted?:boolean;source:string;catalog:ToolOperation[];tasks:OperationTask[];subscriptions:string[];summary:{tools:number;running:number;failed:number;usedToday:number}}

export const reportToolOperationsRepository={
  reports:()=>request.get<unknown,Envelope<ReportWorkspace>>('/v2/operations/reports',{silentError:true} as any),
  subscribeReport:(id:string,enabled:boolean)=>request.put<unknown,Envelope<{persisted:boolean;reportId:string;enabled:boolean}>>(`/v2/operations/reports/${encodeURIComponent(id)}/subscription`,{enabled}),
  runReport:(id:string,filters:Record<string,string>)=>request.post<unknown,Envelope<{persisted:boolean;reportId:string;status:string;rowCount:number;sourceLive?:boolean;previewRows?:Array<Record<string,unknown>>;columns?:string[];source?:string;sourceUnavailableReason?:string}>>(`/v2/operations/reports/${encodeURIComponent(id)}/run`,{filters}),
  exportReport:(id:string,filters:Record<string,string>,format='xlsx')=>request.post<unknown,Envelope<{persisted:boolean;task:OperationTask}>>(`/v2/operations/reports/${encodeURIComponent(id)}/exports`,{filters,format}),
  reportTaskAction:(code:string,action:'cancel'|'retry')=>request.post<unknown,Envelope<{persisted:boolean;task:OperationTask}>>(`/v2/operations/report-tasks/${encodeURIComponent(code)}/${action}`,{}),
  downloadReportResult:(code:string)=>request.get<unknown,Blob>(`/v2/operations/report-tasks/${encodeURIComponent(code)}/result`,{responseType:'blob'} as any),
  tools:()=>request.get<unknown,Envelope<ToolWorkspace>>('/v2/operations/tools',{silentError:true} as any),
  subscribeTool:(id:string,enabled:boolean)=>request.put<unknown,Envelope<{persisted:boolean;toolId:string;enabled:boolean}>>(`/v2/operations/tools/${encodeURIComponent(id)}/subscription`,{enabled}),
  createToolTask:(id:string,total:number,filters?:Record<string,unknown>,files?:File[])=>{
    if(files?.length){
      const form=new FormData()
      form.append('payload',JSON.stringify({total,filters:filters||{}}))
      files.forEach(file=>form.append('files',file))
      return request.post<unknown,Envelope<{persisted:boolean;task:OperationTask;stagedInputs?:number}>>(`/v2/operations/tools/${encodeURIComponent(id)}/tasks`,form)
    }
    return request.post<unknown,Envelope<{persisted:boolean;task:OperationTask}>>(`/v2/operations/tools/${encodeURIComponent(id)}/tasks`,{total,filters:filters||undefined})
  },
  toolTaskAction:(code:string,action:'cancel'|'retry')=>request.post<unknown,Envelope<{persisted:boolean;task:OperationTask}>>(`/v2/operations/tool-tasks/${encodeURIComponent(code)}/${action}`,{}),
  downloadToolResult:(code:string)=>request.get<unknown,Blob>(`/v2/operations/tool-tasks/${encodeURIComponent(code)}/result`,{responseType:'blob'} as any),
}
