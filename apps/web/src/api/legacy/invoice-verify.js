import request from '@/utils/request'
import axios from 'axios'
import { getToken } from '@/utils/auth'

export function uploadBatch(formData) {
  const token = getToken()
  return axios({
    url: '/api/invoice-verify/detect',
    method: 'post',
    data: formData,
    headers: {
      'Content-Type': 'multipart/form-data',
      Authorization: token ? `Bearer ${token}` : ''
    },
    timeout: 300000
  }).then(response => {
    if (response.data.code !== undefined) {
      return response.data
    }
    return { code: 200, data: response.data, message: 'success' }
  })
}

export function getTaskStatus(taskId) {
  return request({
    url: `/invoice-verify/task/${taskId}/status`,
    method: 'get'
  })
}

export function listTasks(params = {}) {
  return request({
    url: '/invoice-verify/tasks',
    method: 'get',
    params
  })
}

export function getTaskResult(taskId) {
  return request({
    url: `/invoice-verify/task/${taskId}/result`,
    method: 'get'
  })
}

export function cancelTask(taskId) {
  return request({
    url: `/invoice-verify/task/${taskId}/cancel`,
    method: 'post'
  })
}

export function downloadExcelReport(taskId) {
  const token = getToken()
  return axios({
    url: `/api/invoice-verify/download-excel/${taskId}`,
    method: 'get',
    headers: {
      Authorization: token ? `Bearer ${token}` : ''
    },
    responseType: 'blob',
    timeout: 120000
  }).then(response => {
    if (response.data.type && response.data.type.includes('application/json')) {
      return new Promise((resolve, reject) => {
        const reader = new FileReader()
        reader.onload = () => {
          try {
            const errorData = JSON.parse(reader.result)
            reject(new Error(errorData.message || '下载失败'))
          } catch (e) {
            resolve(response.data)
          }
        }
        reader.readAsText(response.data)
      })
    }
    return response.data
  })
}

export function checkHealth() {
  return request({
    url: '/invoice-verify/health',
    method: 'get'
  })
}

export function fetchImageBlob(path) {
  const token = getToken()
  return axios({
    url: path.startsWith('/api') ? path : `/api${path}`,
    method: 'get',
    headers: { Authorization: token ? `Bearer ${token}` : '' },
    responseType: 'blob',
    timeout: 60000
  }).then(r => r.data)
}
