import request from '@/utils/request'

export interface ProfileItem {id:string;code:string;name:string;short:string;category:string;description:string;meta:string;status:string;score:number;tone:string;source:string;facts:Array<{label:string;value:string}>;signals:Array<{title:string;detail:string;level:string;tone:string;source?:string;occurredAt?:string}>;radar:number[];trend:number[];relations:Array<Record<string,unknown>>;events:Array<Record<string,unknown>>;actions:string[];masterId?:string;watchlisted?:boolean;blacklisted?:boolean;assessmentHistory?:Array<Record<string,unknown>>}
export interface ProfileWorkspace {source:string;migrationPending:true;persisted:false;scope:'all'|'self';subject:'employees'|'partners';items:ProfileItem[];summary:{total:number;highRisk:number;watchlisted:number;pendingSignals:number};radarLabels:string[];sourceFields:string[]}
export interface KnowledgeDocument {id:string;library:string;code:string;title:string;category:string;tags:string[];version:string;status:string;statusLabel:string;owner:string;effectiveFrom:string;effectiveTo:string;visibility:string;attachmentCount:number;source:string;updatedAt:string;summary:string}
export interface KnowledgeWorkspace {source:string;migrationPending:true;persisted:false;library:{code:string;name:string};items:KnowledgeDocument[];summary:{total:number;published:number;pending:number;expiring:number};workflow:string[];visibilityOptions:string[]}
interface Envelope<T>{code:string;message:string;data:T}

export const intelligenceKnowledgeRepository={
  profiles:(subject:'employees'|'partners')=>request.get<unknown,Envelope<ProfileWorkspace>>(`/v2/intelligence/profiles/${subject}`,{silentError:true} as any),
  profile:(subject:'employees'|'partners',id:string)=>request.get<unknown,Envelope<{persisted:false;record:ProfileItem;attachments:Array<Record<string,unknown>>;auditTrail:Array<Record<string,unknown>>}>>(`/v2/intelligence/profiles/${subject}/${encodeURIComponent(id)}`),
  updatePartnerWatch:(id:string,data:{action:'watch'|'unwatch'|'blacklist'|'remove_blacklist';reason?:string})=>request.post<unknown,Envelope<{persisted:false;record:ProfileItem;event:Record<string,unknown>}>>(`/v2/intelligence/partners/${encodeURIComponent(id)}/watch`,data),
  reversePerson:(keyword:string)=>request.get<unknown,Envelope<{persisted:false;keyword:string;count:number;nodes:Array<Record<string,unknown>>;edges:Array<Record<string,unknown>>}>>('/v2/intelligence/partners/reverse-person',{params:{keyword}}),
  evaluatePartner:(id:string,mode:'full'|'incremental')=>request.post<unknown,Envelope<{persisted:false;partnerId:string;result:Record<string,unknown>;factors:Array<Record<string,unknown>>}>>(`/v2/intelligence/partners/${encodeURIComponent(id)}/evaluate`,{mode}),
  knowledge:(library:string,params?:{query?:string;status?:string})=>request.get<unknown,Envelope<KnowledgeWorkspace>>(`/v2/intelligence/knowledge/${library}`,{params,silentError:true} as any),
  validateDocument:(library:string,data:Partial<KnowledgeDocument>)=>request.post<unknown,Envelope<{persisted:false;record:KnowledgeDocument}>>(`/v2/intelligence/knowledge/${library}/documents/validate`,data),
  transitionDocument:(id:string,data:{action:string;currentStatus:string;note?:string})=>request.post<unknown,Envelope<{persisted:false;record:KnowledgeDocument;event:Record<string,unknown>}>>(`/v2/intelligence/knowledge/documents/${encodeURIComponent(id)}/transition`,data),
}
