import axios from 'axios'
import { getToken } from '@/utils/auth'

const BASE = '/api/store-competitor'
const TASK_STORAGE_KEY = 'store_competitor_task_id'

function authHeaders() {
  const token = getToken()
  return { Authorization: token ? `Bearer ${token}` : '' }
}

function unwrapResponse(promise) {
  return promise.then((res) => {
    const body = res.data
    if (body.code !== 200) {
      return Promise.reject(new Error(body.message || '请求失败'))
    }
    return body.data
  }).catch((err) => {
    const msg = err.response?.data?.message || err.message || '请求失败'
    return Promise.reject(new Error(msg))
  })
}

export function saveTaskId(taskId) {
  if (taskId) localStorage.setItem(TASK_STORAGE_KEY, taskId)
  else localStorage.removeItem(TASK_STORAGE_KEY)
}

export function loadTaskId() {
  return localStorage.getItem(TASK_STORAGE_KEY) || ''
}

export function getStoreCompetitorMeta() {
  return unwrapResponse(axios({
    url: `${BASE}/meta`,
    method: 'get',
    headers: authHeaders()
  }))
}

export function getStoreCompetitorHealth() {
  return unwrapResponse(axios({
    url: `${BASE}/health`,
    method: 'get',
    headers: authHeaders(),
    timeout: 30000
  }))
}

export function listBrands(enabledOnly = false) {
  return unwrapResponse(axios({
    url: `${BASE}/brands`,
    method: 'get',
    params: enabledOnly ? { enabled_only: 1 } : undefined,
    headers: authHeaders()
  }))
}

export function createBrand(payload) {
  return unwrapResponse(axios({
    url: `${BASE}/brands`,
    method: 'post',
    data: payload,
    headers: authHeaders()
  }))
}

export function updateBrand(id, payload) {
  return unwrapResponse(axios({
    url: `${BASE}/brands/${id}`,
    method: 'put',
    data: payload,
    headers: authHeaders()
  }))
}

export function setBrandEnabled(id, enabled) {
  return unwrapResponse(axios({
    url: `${BASE}/brands/${id}/enabled`,
    method: 'patch',
    data: { enabled },
    headers: authHeaders()
  }))
}

export function deleteBrand(id) {
  return unwrapResponse(axios({
    url: `${BASE}/brands/${id}`,
    method: 'delete',
    headers: authHeaders()
  }))
}

export function getBaseData(params = {}) {
  return unwrapResponse(axios({
    url: `${BASE}/base-data`,
    method: 'get',
    params,
    headers: authHeaders()
  }))
}

export function getBaseStoreDetail(storeKey, params = {}) {
  return unwrapResponse(axios({
    url: `${BASE}/base-data/store/${encodeURIComponent(storeKey)}`,
    method: 'get',
    params,
    headers: authHeaders()
  }))
}

export function downloadBaseDataReport(params = {}) {
  return axios({
    url: `${BASE}/download/base-data`,
    method: 'get',
    params,
    headers: authHeaders(),
    responseType: 'blob',
    timeout: 120000
  }).then((res) => {
    const disposition = res.headers['content-disposition'] || ''
    let filename = `门店周边竞品分析_底表_${Date.now()}.xlsx`
    const m = /filename\*?=(?:UTF-8''|")?([^";]+)/i.exec(disposition)
    if (m) {
      try {
        filename = decodeURIComponent(m[1].replace(/"/g, ''))
      } catch (_) {
        filename = m[1].replace(/"/g, '')
      }
    }
    return { blob: res.data, filename }
  })
}

export function inspectStoreFile(file, headerRow = 0) {
  const form = new FormData()
  form.append('file', file)
  form.append('headerRow', String(headerRow))
  return unwrapResponse(axios({
    url: `${BASE}/inspect`,
    method: 'post',
    data: form,
    headers: authHeaders(),
    timeout: 60000
  }))
}

export function previewStoreAnalyze(file, { headerRow = 0, sheetName = '', mapping = {} } = {}) {
  const form = new FormData()
  form.append('file', file)
  form.append('headerRow', String(headerRow))
  if (sheetName) form.append('sheetName', sheetName)
  form.append('mapping', JSON.stringify(mapping))
  return unwrapResponse(axios({
    url: `${BASE}/preview`,
    method: 'post',
    data: form,
    headers: authHeaders(),
    timeout: 60000
  }))
}

export function startStoreAnalyze(file, {
  headerRow = 0,
  sheetName = '',
  mapping = {},
  forceRefresh = false
} = {}) {
  const form = new FormData()
  form.append('file', file)
  form.append('headerRow', String(headerRow))
  if (sheetName) form.append('sheetName', sheetName)
  form.append('mapping', JSON.stringify(mapping))
  if (forceRefresh) form.append('forceRefresh', '1')
  return unwrapResponse(axios({
    url: `${BASE}/analyze`,
    method: 'post',
    data: form,
    headers: authHeaders(),
    timeout: 60000
  }))
}

export function getStoreAnalyzeStatus(taskId) {
  return unwrapResponse(axios({
    url: `${BASE}/task/${taskId}/status`,
    method: 'get',
    headers: authHeaders()
  }))
}

export function getStoreAnalyzeResult(taskId) {
  return unwrapResponse(axios({
    url: `${BASE}/task/${taskId}/result`,
    method: 'get',
    headers: authHeaders()
  }))
}

export function getStoreDetail(taskId, storeKey) {
  return unwrapResponse(axios({
    url: `${BASE}/task/${encodeURIComponent(taskId)}/store/${encodeURIComponent(storeKey)}`,
    method: 'get',
    headers: authHeaders()
  }))
}

export function downloadStoreAnalyzeReport(taskId) {
  return axios({
    url: `${BASE}/download/${taskId}`,
    method: 'get',
    headers: authHeaders(),
    responseType: 'blob',
    timeout: 120000
  }).then((res) => {
    const disposition = res.headers['content-disposition'] || ''
    let filename = `门店周边竞品分析_${taskId}.xlsx`
    const m = /filename\*?=(?:UTF-8''|")?([^";]+)/i.exec(disposition)
    if (m) {
      try {
        filename = decodeURIComponent(m[1].replace(/"/g, ''))
      } catch (_) {
        filename = m[1].replace(/"/g, '')
      }
    }
    return { blob: res.data, filename }
  })
}
