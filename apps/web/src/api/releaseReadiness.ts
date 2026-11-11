import request from '@/utils/request'

interface Envelope<T>{code:string;message:string;data:T}
export interface Gate {code:string;name:string;status:string;evidence:string}
export interface UatCase {code:string;role:string;scenario:string;status:string;owner:string;evidence:string}
export interface ProductionCheck {code:string;name:string;status:string;source:string}
export interface SignOff {role:string;name:string;status:string}
export interface ReleaseWorkspace {persisted:false;migrationPending:true;decision:string;decisionReason:string;gates:Gate[];summary:Record<string,number>;roleMatrix:Array<Record<string,unknown>>;targets:Record<string,number>}
export interface CutoverWorkspace {persisted:false;migrationPending:true;decision:string;phase:string;defects:Record<string,number>;uat:{cases:UatCase[];passed:number;total:number};productionChecks:ProductionCheck[];initialization:{mode:string;users:number;roles:number;organizations:number;dataScopes:number;unmatched:number};migration:{batch:string;baseline:string;incremental:string;reason:string};parallelRun:{status:string;requiredDays:number;completedDays:number;targets:string[]};rollout:Array<{stage:string;name:string;traffic:number;durationHours:number;status:string}>;legacyEntries:{current:string;planned:string;rollbackWindowHours:number};signOffs:SignOff[];blockers:string[]}

export const releaseReadinessRepository={
  readiness:()=>request.get<unknown,Envelope<ReleaseWorkspace>>('/v2/release/readiness',{silentError:true} as any),
  cutover:()=>request.get<unknown,Envelope<CutoverWorkspace>>('/v2/release/cutover',{silentError:true} as any),
  recordUat:(code:string,data:{status:string;evidence:string;tester?:string})=>request.post<unknown,Envelope<{persisted:false;case:UatCase}>>(`/v2/release/uat/${encodeURIComponent(code)}/result`,data),
  productionPreflight:(checks:Record<string,string>)=>request.post<unknown,Envelope<{persisted:false;status:string;checks:ProductionCheck[];blockers:ProductionCheck[]}>>('/v2/release/production-preflight',{checks}),
  initializationPreview:(data:{users:number;roles:number;organizations:number;dataScopes:number;unmatched:number})=>request.post<unknown,Envelope<Record<string,unknown>>>('/v2/release/initialization-preview',data),
  rolloutPreview:(stages:Array<{stage:string;traffic:number}>)=>request.post<unknown,Envelope<Record<string,unknown>>>('/v2/release/rollout-preview',{stages}),
  legacyModePreview:(mode:'readonly'|'redirect')=>request.post<unknown,Envelope<Record<string,unknown>>>('/v2/release/legacy-mode-preview',{mode,dryRun:true}),
  signOff:(role:string,decision:'approved'|'rejected',note:string)=>request.post<unknown,Envelope<{persisted:false;signOff:SignOff}>>(`/v2/release/sign-offs/${encodeURIComponent(role)}`,{decision,note}),
  evaluateCutover:(data:Record<string,boolean>)=>request.post<unknown,Envelope<{persisted:false;decision:string;checks:Record<string,boolean>;blockers:string[]}>>('/v2/release/cutover-evaluation',data),
}
