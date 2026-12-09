import axios from 'axios'
import { getToken } from '@/utils/auth'

const BASE = '/api/excel-tool'

function authHeaders(isMultipart) {
  const token = getToken()
  const h = { Authorization: token ? `Bearer ${token}` : '' }
  if (isMultipart) {
    h['Content-Type'] = 'multipart/form-data'
  }
  return h
}

function parseJsonErrorBlob(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => {
      try {
        const err = JSON.parse(reader.result)
        reject(new Error(err.message || '请求失败'))
      } catch (e) {
        reject(new Error('导出失败'))
      }
    }
    reader.onerror = () => reject(new Error('读取响应失败'))
    reader.readAsText(blob)
  })
}

/**
 * 解析 xlsx 结构（多文件）
 * @param {FormData} formData — 含 files、headerRow
 */
export function inspectExcelFiles(formData) {
  return axios({
    url: `${BASE}/inspect`,
    method: 'post',
    data: formData,
    headers: authHeaders(true),
    timeout: 600000
  }).then((res) => {
    const body = res.data
    if (body.code !== 200) {
      return Promise.reject(new Error(body.message || '解析失败'))
    }
    return body.data
  })
}

/**
 * 合并多个 xlsx
 * @param {FormData} formData — files[] + config(JSON 字符串)
 * @returns {Promise<Blob>}
 */
export function mergeExcelFiles(formData) {
  return axios({
    url: `${BASE}/merge`,
    method: 'post',
    data: formData,
    headers: authHeaders(true),
    responseType: 'blob',
    timeout: 900000
  }).then(async (res) => {
    const blob = res.data
    if (blob.type && blob.type.includes('application/json')) {
      await parseJsonErrorBlob(blob)
    }
    return blob
  })
}

/**
 * 拆分单个 xlsx
 * @param {FormData} formData — file + config
 * @returns {Promise<Blob>}
 */
export function splitExcelFile(formData) {
  return axios({
    url: `${BASE}/split`,
    method: 'post',
    data: formData,
    headers: authHeaders(true),
    responseType: 'blob',
    timeout: 900000
  }).then(async (res) => {
    const blob = res.data
    if (blob.type && blob.type.includes('application/json')) {
      await parseJsonErrorBlob(blob)
    }
    return blob
  })
}

export function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}
