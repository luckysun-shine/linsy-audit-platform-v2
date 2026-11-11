import request from '@/utils/request'

export interface MailConnectionPayload {
  host: string
  port: number
  security: 'ssl' | 'starttls'
  account: string
  password: string
  folder: string
}

export interface MailConnectionResult {
  server: string
  port: number
  security: string
  account: string
  folder: string
  messageCount: number
  latencyMs: number
  folders: Array<{ name: string; label: string; kind: 'inbox' | 'sent' | 'other' }>
  sentFolderDetected: boolean
}

export interface MailPreviewMessage {
  id: string
  subject: string
  sender: string
  senderEmail: string
  receivedAt: string
  folder: string
  folderLabel: string
  direction: 'incoming' | 'outgoing'
  attachmentCount: number
}

export interface WeeklyMailReport {
  id: string
  messageKey: string
  week: string
  department: string
  sender: string
  senderEmail: string
  recipients: string[]
  receivedAt: string
  subject: string
  folder: string
  folderLabel: string
  direction: 'incoming' | 'outgoing'
  body: string
  bodyHtml: string
  attachments: Array<{ name: string; contentType: string; size: number; parsed?: boolean }>
  summary: string
  metrics: string[]
  completed: string[]
  nextPlan: string[]
  risks: Array<{ title: string; description: string; owner: string; level: 'high' | 'medium' | 'low' }>
  coordination: string[]
  riskCount: number
  riskLevel: 'high' | 'medium' | 'low'
  analysisSource?: 'rules' | 'ai'
  analysisModel?: string
  reviewStatus?: 'pending' | 'approved' | 'rejected'
  version?: number
}

export interface WeeklyAIConfig {
  baseUrl: string
  apiKey: string
  model: string
  timeout: number
}

export interface WeeklyAIAnalysis {
  summary: string
  metrics: string[]
  completed: string[]
  nextPlan: string[]
  risks: WeeklyMailReport['risks']
  coordination: string[]
  riskCount: number
  riskLevel: WeeklyMailReport['riskLevel']
  analysisSource: 'ai'
  analysisModel: string
}

export interface WeeklyMailSyncResult {
  matchedCount: number
  scannedCount: number
  folders: Array<{ name: string; label: string; kind: string; scanned: number; matched: number }>
  warnings: string[]
  reports: WeeklyMailReport[]
}

export interface WeeklyBatchAnalysisResult {
  successCount: number
  failedCount: number
  failed: Array<{ id: string; subject: string; message: string }>
}

export interface WeeklySettings {
  id: string
  mail: MailConnectionPayload & { includeSent: boolean; subjectKeywords: string; limit: number; hasPassword: boolean; maskedAccount?: string }
  ai: Omit<WeeklyAIConfig, 'apiKey'> & { hasApiKey: boolean }
  status: string
  lastTestedAt?: string
  lastSyncedAt?: string
}

export function getWeeklySettings() {
  return request.get<unknown, { code: string; message: string; data: WeeklySettings | null }>('/v2/weekly-reports/settings')
}

export function saveWeeklySettings(data: { mail?: Partial<MailConnectionPayload> & { includeSent?: boolean; subjectKeywords?: string; limit?: number }; ai?: Partial<WeeklyAIConfig> }) {
  return request.put<unknown, { code: string; message: string; data: WeeklySettings }>('/v2/weekly-reports/settings', data)
}

export function listWeeklyReports(params: { week?: string; department?: string } = {}) {
  return request.get<unknown, { code: string; message: string; data: WeeklyMailReport[] }>('/v2/weekly-reports', { params })
}

export function testWeeklyMailConnection(data: MailConnectionPayload) {
  return request.post<unknown, { code: string; message: string; data: MailConnectionResult }>('/v2/weekly-reports/connection-test', { mail: data }, { silentError: true } as any)
}

export function syncWeeklyMail(data: MailConnectionPayload & { subjectKeywords: string; limit?: number; includeSent?: boolean }) {
  return saveWeeklySettings({ mail: data }).then(() => request.post<unknown, { code: string; message: string; data: WeeklyMailSyncResult }>('/v2/weekly-reports/sync', {}, { silentError: true } as any))
}

export function testWeeklyAIConnection(aiConfig: WeeklyAIConfig) {
  return saveWeeklySettings({ ai: aiConfig }).then(() => request.post<unknown, { code: string; message: string; data: { model: string; reply: string; endpoint: string } }>('/v2/weekly-reports/ai-test', {}, { silentError: true } as any))
}

export function analyzeWeeklyMailWithAI(aiConfig: WeeklyAIConfig, reportId: string) {
  return saveWeeklySettings({ ai: aiConfig }).then(() => request.post<unknown, { code: string; message: string; data: WeeklyMailReport & WeeklyAIAnalysis }>(`/v2/weekly-reports/${reportId}/analyze`, {}, { silentError: true } as any))
}

export function analyzeWeeklyMailBatch(aiConfig: WeeklyAIConfig, reportIds: string[]) {
  return saveWeeklySettings({ ai: aiConfig }).then(() => request.post<unknown, { code: string; message: string; data: WeeklyBatchAnalysisResult }>('/v2/weekly-reports/analyze-batch', { reportIds }, { silentError: true } as any))
}

export function reviewWeeklyReport(reportId: string, data: { version: number; reviewStatus: 'pending' | 'approved' | 'rejected'; department?: string; summary?: string }) {
  return request.put<unknown, { code: string; message: string; data: WeeklyMailReport }>(`/v2/weekly-reports/${reportId}/review`, data)
}
