import axios from 'axios'
import { ElMessage } from 'element-plus'
import { ApiError } from '@/api/core/types'
import { getToken } from '@/utils/auth'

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
  config.headers['X-Request-ID'] = crypto.randomUUID()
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
  if(!error?.config?.silentError) {
    const trace = normalized.traceId ? `（追踪号：${normalized.traceId}）` : ''
    ElMessage.error(`${normalized.message}${trace}`)
  }
  return Promise.reject(normalized)
})
export default service
