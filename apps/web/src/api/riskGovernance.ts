import request from '@/utils/request'

export interface RiskTypeRecord {
  id: number
  level1: string
  level2: string
  level3: string
  remark: string
  example: string
  modifyDescription: string
  adjuster: string
  version: number
  updatedAt: string
  status: 'active' | 'disabled'
  referenceCount: number
  historyId?: number
}

export interface RiskIndicator { code:string; name:string; dimension:string; weight:number; threshold:number; enabled:boolean }
export interface RiskConfig { subject:'partner'|'employee'|'position'; versionCode:string; status:string; name:string; weights:Record<string,number>; thresholds:{medium:number;high:number}; indicators:RiskIndicator[]; publishedAt:string; publishedBy:string }
export interface AssessmentTask { code:string; subject:string; mode:string; modeLabel:string; statusCode:string; status:string; scheduledAt:string; startedAt:string; finishedAt:string; total:number; success:number; failed:number; retryOf:string; operator:string }
export interface CoverageSnapshotRecord {
  code:string
  period:string
  formulaVersion:string
  asOf:string
  scope?:string
  source?:string
  createdBy?:string
  createdAt?:string
  summary?:CoverageWorkspace['summary']
  note?:string
}
export interface CoverageWorkspace {
  persisted:boolean
  snapshotPersisted?:boolean
  source?:string
  scope:'all'|'self'
  snapshot:{
    code:string
    asOf:string
    period:string
    formulaVersion:string
    lastSavedCode?:string
    lastSavedPeriod?:string
    lastSavedFormulaVersion?:string
    lastSavedAt?:string
    lastSavedBy?:string
  }
  latestSnapshot?:CoverageSnapshotRecord|null
  snapshots?:CoverageSnapshotRecord[]
  formula:{riskCoverage:string;departmentCoverage:string;closureRate:string}
  summary:{
    caseCount:number
    rectificationCount:number
    riskCoverage:number
    departmentCoverage:number
    closedCount:number
    closureRate:number
    riskTotal?:number
    coveredRisks?:number
    departmentBase?:number
    coveredDepartments?:number
  }
  departmentCards:Array<{department:string;caseCount:number;highRiskCount:number;openCount:number;rectificationCount:number;closureRate:number}>
  riskStructure:Array<{risk:string;count:number;openCount:number}>
  cases:Array<Record<string,unknown>>
  rectifications:Array<Record<string,unknown>>
}
export interface RiskGovernanceWorkspace {source:string;migrationPending:boolean;persisted:boolean;taxonomyPersisted:boolean;taxonomy:RiskTypeRecord[];taxonomyHistory:Record<number,RiskTypeRecord[]>;configs:Record<'partner'|'employee'|'position',RiskConfig>;assessmentTasks:AssessmentTask[];coverage:CoverageWorkspace}
interface Envelope<T>{code:string;message:string;data:T}

export const riskGovernanceRepository={
  workspace:()=>request.get<unknown,Envelope<RiskGovernanceWorkspace>>('/v2/risk-governance/workspace'),
  upsertTaxonomy:(data:Partial<RiskTypeRecord>)=>request.post<unknown,Envelope<{persisted:boolean;record:RiskTypeRecord;previous:RiskTypeRecord|null}>>('/v2/risk-governance/taxonomy/validate',data),
  disableTaxonomy:(id:number,data:{reason:string;action:'disable'|'delete'})=>request.post<unknown,Envelope<{persisted:boolean;record:RiskTypeRecord}>>(`/v2/risk-governance/taxonomy/${id}/disable`,data),
  rollbackTaxonomy:(id:number,targetVersion:number,historyId?:number)=>request.post<unknown,Envelope<{persisted:boolean;record:RiskTypeRecord}>>(`/v2/risk-governance/taxonomy/${id}/rollback`,{targetVersion,historyId}),
  taxonomyHistory:(id:number)=>request.get<unknown,Envelope<{persisted:boolean;current:RiskTypeRecord;items:RiskTypeRecord[]}>>(`/v2/risk-governance/taxonomy/${id}/history`),
  downloadTaxonomyTemplate:()=>request.get<unknown,Blob>('/v2/risk-governance/taxonomy/template',{responseType:'blob'} as any),
  importTaxonomy:(file:File)=>{const body=new FormData();body.append('file',file);return request.post<unknown,Envelope<{persisted:boolean;created:number;updated:number;failed:number;errors:string[]}>>('/v2/risk-governance/taxonomy/import',body)},
  validateConfig:(subject:'partner'|'employee'|'position',data:Partial<RiskConfig>)=>request.post<unknown,Envelope<{persisted:false;valid:true;summary:Record<string,unknown>}>>(`/v2/risk-governance/configs/${subject}/validate`,data),
  simulateConfig:(subject:'partner'|'employee'|'position',data:Partial<RiskConfig>&{samples?:Array<Record<string,unknown>>})=>request.post<unknown,Envelope<{persisted:false;sampleCount:number;distribution:Record<'high'|'medium'|'low',number>;results:Array<{code:string;score:number;level:string}>}>>(`/v2/risk-governance/configs/${subject}/simulate`,data),
  publishConfig:(subject:'partner'|'employee'|'position',data:Partial<RiskConfig>&{versionCode:string;publishNote:string})=>request.post<unknown,Envelope<{persisted:false;record:RiskConfig}>>(`/v2/risk-governance/configs/${subject}/publish`,data),
  scheduleAssessment:(data:{mode:'full'|'incremental';scheduledAt:string})=>request.post<unknown,Envelope<{persisted:false;record:AssessmentTask}>>('/v2/risk-governance/assessments/schedule',data),
  retryAssessment:(code:string)=>request.post<unknown,Envelope<{persisted:false;record:AssessmentTask}>>(`/v2/risk-governance/assessments/${encodeURIComponent(code)}/retry`,{}),
  coverage:()=>request.get<unknown,Envelope<CoverageWorkspace>>('/v2/risk-governance/coverage',{silentError:true} as any),
  listSnapshots:(limit=20)=>request.get<unknown,Envelope<{persisted:boolean;count:number;items:CoverageSnapshotRecord[]}>>('/v2/risk-governance/coverage/snapshots',{params:{limit}}),
  createSnapshot:(data:{period:string;formulaVersion:string;note?:string})=>request.post<unknown,Envelope<{persisted:boolean;snapshotPersisted:boolean;snapshot:CoverageWorkspace['snapshot'];summary:CoverageWorkspace['summary'];record:CoverageSnapshotRecord}>>('/v2/risk-governance/coverage/snapshots',data),
  drilldown:(dimension:string,value:string)=>request.get<unknown,Envelope<{persisted:boolean;dimension:string;value:string;count:number;rows:Array<Record<string,unknown>>;relatedRectifications:Array<Record<string,unknown>>}>>('/v2/risk-governance/coverage/drilldown',{params:{dimension,value}}),
}
