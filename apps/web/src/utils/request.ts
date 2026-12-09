import axios from 'axios'
import { ElMessage } from 'element-plus'
import { ApiError } from '@/api/core/types'
import { getToken, removeToken } from '@/utils/auth'

function createRequestId(): string {
  const c = globalThis.crypto as Crypto | undefined
  if (c && typeof c.randomUUID === 'function') {
    return c.randomUUID()
  }
  if (c && typeof c.getRandomValues === 'function') {
    const bytes = new Uint8Array(16)
    c.getRandomValues(bytes)
    bytes[6] = (bytes[6] & 0x0f) | 0x40
    bytes[8] = (bytes[8] & 0x3f) | 0x80
    const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('')
    return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`
  }
  return `req-${Date.now().toString(16)}-${Math.random().toString(16).slice(2, 10)}`
}

const service = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 300000,
  withCredentials: true,
  xsrfCookieName: 'csrf_refresh_token',
  xsrfHeaderName: 'X-CSRF-TOKEN',
  headers: { Accept: 'application/json' },
})
service.interceptors.request.use(config => {
  const token = getToken()
  config.headers = config.headers || {}
  config.headers['X-Request-ID'] = createRequestId()
  if(token) config.headers.Authorization = `Bearer ${token}`
  return config
})
service.interceptors.response.use(response => {
  if(response.config.responseType === 'blob' || response.data instanceof Blob) return response.data
  const body = response.data
  const accepted = body?.code === undefined || body.code === 200 || body.code === 'OK'
  if(!accepted) return Promise.reject(new ApiError(body.message || '请求失败', body.code, body.traceId, response.status))
  return body
}, error => {
  const body = error?.response?.data
  const normalized = error instanceof ApiError
    ? error
    : new ApiError(body?.message || error?.message || '请求失败', body?.code, body?.traceId, error?.response?.status)
  const requestUrl = String(error?.config?.url || '')
  const onLogin = requestUrl.includes('/auth/login') || window.location.pathname.startsWith('/login')
  if (normalized.status === 401 && !onLogin && !error?.config?.silentError) {
    removeToken()
    const next = `${window.location.pathname}${window.location.search}`
    window.location.assign(`/login?redirect=${encodeURIComponent(next)}`)
  } else if(!error?.config?.silentError) {
    const trace = normalized.traceId ? `（追踪号：${normalized.traceId}）` : ''
    ElMessage.error(`${normalized.message}${trace}`)
  }
  return Promise.reject(normalized)
})
export default service
