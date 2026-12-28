import request from '@/utils/request'

export interface PositionSkillProfileRef { profileKey: string; displayName: string }
export interface PositionSkillInputField { name?: string; label?: string; required?: boolean }
export interface PositionSkillItem {
  skillKey: string
  displayName: string
  category: string
  categoryLabel: string
  version: string
  description: string
  body?: string
  inputFields?: PositionSkillInputField[]
  outputNotes?: string
  safetyNotes?: string
  mcpTools?: string[]
  applicableProfiles?: string[]
  profiles?: PositionSkillProfileRef[]
  layout?: { label: string; note: string } | null
  grantStatus?: 'none' | 'pending' | 'approved'
  grantStatusLabel?: string
}
export interface PositionSkillProfile {
  profileKey: string
  displayName: string
  knowledgeDomains: string[]
  skillKeys: string[]
}
export interface PositionSkillApplication {
  id: string
  code: string
  skillKey: string
  skillName: string
  reason: string
  status: string
  statusLabel: string
  reviewNote: string
  applicantName: string
  reviewerName: string
  createdAt: string
}
export interface PositionSkillRequirement {
  id: string
  code: string
  title: string
  category: string
  categoryLabel: string
  profileKey: string
  description: string
  reason: string
  status: string
  statusLabel: string
  reviewNote: string
  requesterName: string
  reviewerName: string
  createdAt: string
}
export interface PositionSkillWorkspace {
  package: { name?: string; version?: string; skillCount?: number; profileCount?: number; signatureStatus?: string }
  profiles: PositionSkillProfile[]
  items: PositionSkillItem[]
  source: string
  complete: boolean
  expectedSkillCount: number
  sourceNote: string
  summary: {
    total: number
    shared: number
    audit: number
    supervision: number
    profiles: number
    myApplications: number
    pendingApplications: number
    requirements: number
  }
  permissions: { review: boolean; apply: boolean }
}
interface Envelope<T> { code: string; message: string; data: T }

export const positionSkillApi = {
  workspace: (params?: { query?: string; category?: string; profileKey?: string }) =>
    request.get<unknown, Envelope<PositionSkillWorkspace>>('/v2/position-skills', { params, silentError: true } as any),
  detail: (skillKey: string) =>
    request.get<unknown, Envelope<PositionSkillItem>>(`/v2/position-skills/${encodeURIComponent(skillKey)}`),
  applications: () =>
    request.get<unknown, Envelope<{ items: PositionSkillApplication[]; total: number }>>('/v2/position-skills/applications'),
  apply: (data: { skillKey: string; reason: string }) =>
    request.post<unknown, Envelope<PositionSkillApplication>>('/v2/position-skills/applications', data),
  reviewApplication: (id: string, data: { action: 'approve' | 'reject'; note?: string }) =>
    request.post<unknown, Envelope<PositionSkillApplication>>(`/v2/position-skills/applications/${encodeURIComponent(id)}/review`, data),
  requirements: () =>
    request.get<unknown, Envelope<{ items: PositionSkillRequirement[]; total: number }>>('/v2/position-skills/requirements'),
  submitRequirement: (data: { title: string; category: string; profileKey?: string; description: string; reason?: string }) =>
    request.post<unknown, Envelope<PositionSkillRequirement>>('/v2/position-skills/requirements', data),
  reviewRequirement: (id: string, data: { action: 'accept' | 'reject'; note?: string }) =>
    request.post<unknown, Envelope<PositionSkillRequirement>>(`/v2/position-skills/requirements/${encodeURIComponent(id)}/review`, data),
}
