export interface ApiEnvelope<T> {
  code: 'OK' | string | number
  message: string
  data: T
  traceId?: string
}

export interface PageResult<T> {
  items: T[]
  page: number
  pageSize: number
  total: number
}

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly code: string | number = 'REQUEST_FAILED',
    public readonly traceId?: string,
    public readonly status?: number,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

