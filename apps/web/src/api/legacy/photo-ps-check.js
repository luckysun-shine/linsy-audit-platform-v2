import request from '@/utils/request'
import axios from 'axios'
import { getToken } from '@/utils/auth'

// 检测图片（文件上传方式）
export function detectImagesByUpload(formData) {
  const token = getToken()
  return axios({
    url: '/api/photo-ps-check/detect',
    method: 'post',
    data: formData,
    headers: {
      'Content-Type': 'multipart/form-data',
      'Authorization': token ? `Bearer ${token}` : ''
    },
    timeout: 300000 // 5分钟超时
  }).then(response => {
    // 统一处理响应格式
    if (response.data.code !== undefined) {
      return response.data
    }
    return { code: 200, data: response.data, message: 'success' }
  })
}

// 检测图片（文件夹路径方式）
export function detectImagesByPath(data) {
  return request({
    url: '/photo-ps-check/detect',
    method: 'post',
    data,
    timeout: 300000 // 5分钟超时
  })
}

// 下载Excel报告
export function downloadExcelReport(results) {
  const token = getToken()
  return axios({
    url: '/api/photo-ps-check/download-excel',
    method: 'post',
    data: { results },
    headers: {
      'Authorization': token ? `Bearer ${token}` : ''
    },
    responseType: 'blob',
    timeout: 60000
  }).then(response => {
    // 检查是否是错误响应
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

// 分批上传文件
export function uploadBatch(formData) {
  const token = getToken()
  return axios({
    url: '/api/photo-ps-check/detect',
    method: 'post',
    data: formData,
    headers: {
      'Content-Type': 'multipart/form-data',
      'Authorization': token ? `Bearer ${token}` : ''
    },
    timeout: 300000 // 5分钟超时
  }).then(response => {
    if (response.data.code !== undefined) {
      return response.data
    }
    return { code: 200, data: response.data, message: 'success' }
  })
}

// 获取任务状态
export function getTaskStatus(taskId) {
  return request({
    url: `/photo-ps-check/task/${taskId}/status`,
    method: 'get'
  })
}

// 获取任务结果
export function getTaskResult(taskId) {
  return request({
    url: `/photo-ps-check/task/${taskId}/result`,
    method: 'get'
  })
}

// 获取 ELA 热力图（需鉴权）
export function fetchElaHeatmap(heatmapId) {
  const token = getToken()
  return axios({
    url: `/api/photo-ps-check/ela-heatmap/${encodeURIComponent(heatmapId)}`,
    method: 'get',
    headers: {
      Authorization: token ? `Bearer ${token}` : ''
    },
    responseType: 'blob',
    timeout: 60000
  }).then(response => response.data)
}

// 获取原始图预览（需鉴权）
export function fetchOriginalPreview(previewId) {
  const token = getToken()
  return axios({
    url: `/api/photo-ps-check/original-preview/${encodeURIComponent(previewId)}`,
    method: 'get',
    headers: {
      Authorization: token ? `Bearer ${token}` : ''
    },
    responseType: 'blob',
    timeout: 60000
  }).then(response => response.data)
}

// 健康检查
export function checkHealth() {
  return request({
    url: '/photo-ps-check/health',
    method: 'get'
  })
}
