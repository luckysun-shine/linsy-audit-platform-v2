import request from '@/utils/request'
import type { ApiEnvelope, PageResult } from '@/api/core/types'

export type MetricMonth={id:string;metricId:string;period:string;planValue:number|null;actualValue:number|null;note:string;source:string;version:number;updatedAt:string}
export type ManagementMetric={id:string;year:number;module:string;name:string;annualTarget:number;unit:string;aggregation:'sum'|'latest';status:string;version:number;months:Record<string,MetricMonth>}
export type ConsultationRecord={id:string;code:string;consultMonth:string;module:string;department:string;requester:string;content:string;category:string;status:string;handler:string;handlingOpinion:string;result:string;notes:string;version:number;updatedAt:string}
export type ConsultationSummary={period:string;total:number;completed:number;completionRate:number;intervention:number;incomplete:number;statusDistribution:Record<string,number>}
export type WorkDetail={id:string;detailType:string;period?:string;businessCode?:string;title:string;department?:string;owner?:string;status:string;occurredOn?:string;closedOn?:string;amount?:number;data:Record<string,unknown>;version:number;updatedAt:string}
export type MonthlyPlanRecord={id:string;code:string;month:string;sequence:number;module:string;primaryProject:string;secondaryPlan:string;deliverable:string;owner:string;collaborators:string;startDate:string;endDate:string;actualCompletionDate:string;status:string;progress:number;notes:string;supportNeeded:string;review1Status:string;review1:string;review2Status:string;review2:string;version:number;updatedAt:string}
export type ManagementDashboardData={
  roleKey:'chief'|'inspectionLead'|'auditLead'|'digitalLead'|'inspector'|'auditor';roleName:string;canSwitchRole:boolean;user:string;scope:string;period:string;updatedAt:string;
  metrics:Array<{key:string;label:string;value:string;note:string;path:string;tone:string}>;
  trend:{title:string;seriesA:string;seriesB:string;labels:string[];a:number[];b:number[]};
  focus:Array<{title:string;meta:string;status:string;tone:string;path:string}>;
  pipeline:Array<{label:string;count:number;note:string;tone:string}>;
  workload:Array<{label:string;note:string;value:number}>;
}

export const managementRepository={
  dashboard:(period:string,role?:string,scope='month')=>request.get<unknown,ApiEnvelope<ManagementDashboardData>>('/v2/management/dashboard',{params:{period,role,scope}}),
  metrics:(year:string|number)=>request.get<unknown,ApiEnvelope<ManagementMetric[]>>('/v2/management/metrics',{params:{year}}),
  createMetric:(data:Record<string,unknown>)=>request.post<unknown,ApiEnvelope<ManagementMetric>>('/v2/management/metrics',data),
  saveMetricMonth:(metricId:string,period:string,data:Record<string,unknown>)=>request.put<unknown,ApiEnvelope<MetricMonth>>(`/v2/management/metrics/${metricId}/months/${period}`,data),
  workDetails:(params:{period?:string;detailType?:string}={})=>request.get<unknown,ApiEnvelope<WorkDetail[]>>('/v2/management/work-details',{params}),
  createWorkDetail:(data:Record<string,unknown>)=>request.post<unknown,ApiEnvelope<WorkDetail>>('/v2/management/work-details',data),
  updateWorkDetail:(id:string,data:Record<string,unknown>)=>request.put<unknown,ApiEnvelope<WorkDetail>>(`/v2/management/work-details/${id}`,data),
  deleteWorkDetail:(id:string,version:number)=>request.delete<unknown,ApiEnvelope<null>>(`/v2/management/work-details/${id}`,{params:{version}}),
  downloadWorkDetailTemplate:(params:{detailType:string;year?:string|number})=>request.get<unknown,Blob>('/v2/management/work-details/template',{params,responseType:'blob'} as any),
  exportWorkDetails:(params:{detailType:string;period?:string;year?:string|number})=>request.get<unknown,Blob>('/v2/management/work-details/export',{params,responseType:'blob'} as any),
  importWorkDetails:(file:File,params:{detailType?:string;year?:string|number}={})=>{
    const form=new FormData();form.append('file',file)
    if(params.detailType)form.append('detailType',params.detailType)
    if(params.year!=null)form.append('year',String(params.year))
    return request.post<unknown,ApiEnvelope<{created:number;total:number;summary:Record<string,number>;sheets:string[]}>>('/v2/management/work-details/import',form)
  },
  monthlyPlans:(period:string)=>request.get<unknown,ApiEnvelope<MonthlyPlanRecord[]>>('/v2/management/monthly-plans',{params:{period}}),
  monthlyPlanSummary:(period:string)=>request.get<unknown,ApiEnvelope<Record<string,unknown>>>('/v2/management/monthly-plans/summary',{params:{period}}),
  createMonthlyPlan:(data:Record<string,unknown>)=>request.post<unknown,ApiEnvelope<MonthlyPlanRecord>>('/v2/management/monthly-plans',data),
  updateMonthlyPlan:(id:string,data:Record<string,unknown>)=>request.put<unknown,ApiEnvelope<MonthlyPlanRecord>>(`/v2/management/monthly-plans/${id}`,data),
  addMonthlyPlanProgress:(id:string,data:Record<string,unknown>)=>request.post<unknown,ApiEnvelope<MonthlyPlanRecord>>(`/v2/management/monthly-plans/${id}/progress`,data),
  copyPreviousPlans:(targetPeriod:string)=>request.post<unknown,ApiEnvelope<{createdCount:number;sourcePeriod:string;targetPeriod:string}>>('/v2/management/monthly-plans/copy-previous',{targetPeriod}),
  deleteMonthlyPlan:(id:string,version:number)=>request.delete<unknown,ApiEnvelope<null>>(`/v2/management/monthly-plans/${id}`,{params:{version}}),
  consultations:(period:string,params:Record<string,unknown>={})=>request.get<unknown,ApiEnvelope<PageResult<ConsultationRecord>>>('/v2/management/consultations',{params:{period,pageSize:200,...params}}),
  consultationSummary:(period:string)=>request.get<unknown,ApiEnvelope<ConsultationSummary>>('/v2/management/consultations/summary',{params:{period}}),
  createConsultation:(data:Record<string,unknown>)=>request.post<unknown,ApiEnvelope<ConsultationRecord>>('/v2/management/consultations',data),
  updateConsultation:(id:string,data:Record<string,unknown>)=>request.put<unknown,ApiEnvelope<ConsultationRecord>>(`/v2/management/consultations/${id}`,data),
  deleteConsultation:(id:string,version:number)=>request.delete<unknown,ApiEnvelope<null>>(`/v2/management/consultations/${id}`,{params:{version}}),
}
