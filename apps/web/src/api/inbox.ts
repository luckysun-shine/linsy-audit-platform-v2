import request from '@/utils/request'

interface Envelope<T> { code: string; message: string; data: T }

export interface InboxItem {
  key: string
  title: string
  detail: string
  tone: string
  path: string
  category: string
  read?: boolean
}

export interface InboxWorkspace {
  enabled: boolean
  items: InboxItem[]
  unreadCount: number
  total: number
  persisted?: boolean
}

export const inboxRepository = {
  list: () => request.get<unknown, Envelope<InboxWorkspace>>('/v2/inbox', { silentError: true } as any),
  markRead: (itemKey: string) => request.post<unknown, Envelope<{ persisted: boolean; itemKey: string }>>('/v2/inbox/read', { itemKey }),
}
