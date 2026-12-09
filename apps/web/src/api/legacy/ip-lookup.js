import axios from 'axios'
import { getToken } from '@/utils/auth'

const BASE = '/api/ip-lookup'

function authHeaders(isMultipart) {
  const token = getToken()
  const h = { Authorization: token ? `Bearer ${token}` : '' }
  // multipart 不要手动设置 Content-Type，让浏览器自动带 boundary
  return h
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

export function getIpLookupQuota() {
  return unwrapResponse(axios({
    url: `${BASE}/quota`,
    method: 'get',
    headers: authHeaders(false)
  }))
}

export function clearIpLookupCache() {
  return unwrapResponse(axios({
    url: `${BASE}/cache/clear`,
    method: 'post',
    headers: authHeaders(false)
  }))
}

export function diagnoseIpLookupApi(ip) {
  return unwrapResponse(axios({
    url: `${BASE}/diagnose`,
    method: 'get',
    params: ip ? { ip } : undefined,
    headers: authHeaders(false),
    timeout: 120000
  }))
}

export function inspectIpFile(formData) {
  return unwrapResponse(axios({
    url: `${BASE}/inspect`,
    method: 'post',
    data: formData,
    headers: authHeaders(true),
    timeout: 120000
  }))
}

export function previewIpLookup(formData) {
  return unwrapResponse(axios({
    url: `${BASE}/preview`,
    method: 'post',
    data: formData,
    headers: authHeaders(true),
    timeout: 300000
  }))
}

export function runIpLookup(formData) {
  return unwrapResponse(axios({
    url: `${BASE}/query`,
    method: 'post',
    data: formData,
    headers: authHeaders(true),
    timeout: 900000
  }))
}

export function getIpLookupTaskStatus(taskId) {
  return unwrapResponse(axios({
    url: `${BASE}/task/${taskId}/status`,
    method: 'get',
    headers: authHeaders(false)
  }))
}

export function downloadIpLookupReport(taskId, filename) {
  return axios({
    url: `${BASE}/download/${taskId}`,
    method: 'get',
    headers: authHeaders(false),
    responseType: 'blob',
    timeout: 120000
  }).then((res) => {
    const blob = res.data
    if (blob.type && blob.type.includes('application/json')) {
      return new Promise((resolve, reject) => {
        const reader = new FileReader()
        reader.onload = () => {
          try {
            const err = JSON.parse(reader.result)
            reject(new Error(err.message || '下载失败'))
          } catch (e) {
            reject(new Error('下载失败'))
          }
        }
        reader.readAsText(blob)
      })
    }
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename || 'IP归属地查询结果.xlsx'
    a.click()
    URL.revokeObjectURL(url)
    return blob
  })
}
