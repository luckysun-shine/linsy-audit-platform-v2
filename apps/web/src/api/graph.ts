import request from '@/utils/request'

interface Envelope<T> { code: string; message: string; data: T }

export interface GraphNode {
  id: string
  name: string
  labels: string[]
  focus?: boolean
  properties?: Record<string, unknown>
}

export interface GraphEdge {
  id: string
  type: string
  source: string
  target: string
}

export interface GraphPayload {
  available?: boolean
  message?: string
  graph: { nodes: GraphNode[]; edges: GraphEdge[]; nodeCount?: number; edgeCount?: number }
}

export const graphRepository = {
  health: () => request.get<unknown, Envelope<{ status: string; message?: string; configured?: boolean }>>('/v2/graph/health', { silentError: true } as any),
  companyNetwork: (companyId: string, depth = 2) =>
    request.get<unknown, Envelope<GraphPayload>>(`/v2/graph/companies/${encodeURIComponent(companyId)}/network`, { params: { depth }, silentError: true } as any),
  searchPersons: (keyword: string) =>
    request.get<unknown, Envelope<{ available: boolean; items: Array<{ id: string; name: string; mobile?: string }>; message?: string }>>(
      '/v2/graph/persons/search',
      { params: { q: keyword }, silentError: true } as any,
    ),
  personNetwork: (personKey: string, depth = 2) =>
    request.get<unknown, Envelope<GraphPayload>>(`/v2/graph/persons/${encodeURIComponent(personKey)}/network`, { params: { depth }, silentError: true } as any),
}
