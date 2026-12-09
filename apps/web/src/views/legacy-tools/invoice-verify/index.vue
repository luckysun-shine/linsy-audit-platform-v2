<template>

  <div class="invoice-verify-page">

    <el-card shadow="never">

      <template #header>

        <div class="card-header">

          <span class="title">🧾 发票真伪与红冲查验</span>

          <span class="subtitle">上传发票 JPG/PNG/PDF，自动识别要素并查验，生成含超链接与查验凭证的 Excel 报告</span>

        </div>

      </template>

      <div v-if="taskList.length" class="task-history-section">
        <div class="task-history-header">
          <span class="task-history-title">我的查验任务</span>
          <el-button link type="primary" :loading="taskListLoading" @click="loadTaskList">刷新</el-button>
        </div>
        <el-table
          :data="taskList"
          border
          stripe
          size="small"
          max-height="240"
          highlight-current-row
          :row-class-name="taskRowClassName"
          @row-click="handleSelectTask"
        >
          <el-table-column label="创建时间" width="168">
            <template #default="{ row }">{{ formatTaskTime(row.created_at) }}</template>
          </el-table-column>
          <el-table-column label="状态" width="90" align="center">
            <template #default="{ row }">
              <el-tag :type="taskStatusTagType(row.status)" size="small">{{ taskStatusLabel(row.status) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="进度" width="90" align="center">
            <template #default="{ row }">{{ row.progress || 0 }}%</template>
          </el-table-column>
          <el-table-column label="文件" width="110" align="center">
            <template #default="{ row }">
              {{ row.processed_files || 0 }}/{{ row.total_files || 0 }}
            </template>
          </el-table-column>
          <el-table-column prop="message" label="说明" min-width="160" show-overflow-tooltip />
          <el-table-column label="操作" width="190" align="center">
            <template #default="{ row }">
              <el-button link type="primary" @click.stop="handleSelectTask(row)">查看</el-button>
              <el-button
                v-if="['uploading', 'processing', 'cancelling'].includes(row.status)"
                link
                type="danger"
                :loading="cancellingTaskId === row.task_id"
                @click.stop="handleCancelTask(row.task_id)"
              >
                停止
              </el-button>
              <el-button
                v-if="row.status === 'completed'"
                link
                type="success"
                @click.stop="handleDownloadTaskExcel(row.task_id)"
              >
                下载
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <el-tabs v-model="uploadMode" class="upload-tabs">

        <el-tab-pane label="文件上传" name="upload">

          <div class="upload-section">

            <el-upload

              ref="uploadRef"

              class="upload-dragger"

              drag

              :auto-upload="false"

              :on-change="handleFileChange"

              :on-remove="handleFileRemove"

              :file-list="uploadFileList"

              accept=".jpg,.jpeg,.png,.pdf"

              multiple

            >

              <el-icon class="el-icon--upload"><UploadFilled /></el-icon>

              <div class="el-upload__text">

                将发票文件拖到此处，或<em>点击选择</em>

              </div>

              <template #tip>

                <div class="el-upload__tip">

                  支持 JPG、PNG、PDF，可多选<br>

                  单个文件不超过 20MB，最多 500 个，总大小不超过 1GB

                </div>

              </template>

            </el-upload>

          </div>

        </el-tab-pane>



        <el-tab-pane label="选择文件夹" name="folder">

          <div class="folder-section">

            <input

              ref="folderInputRef"

              type="file"

              webkitdirectory

              directory

              multiple

              accept=".jpg,.jpeg,.png,.pdf"

              style="display: none"

              @change="handleFolderInputChange"

            />

            <el-button type="primary" size="large" :disabled="detecting" @click="triggerFolderSelect">

              <el-icon><Folder /></el-icon>

              选择本地文件夹

            </el-button>

            <div class="el-upload__tip">

              自动读取文件夹内 JPG、PNG、PDF（含子目录）<br>

              单个文件不超过 20MB，最多 500 个，总大小不超过 1GB

            </div>

          </div>

        </el-tab-pane>

      </el-tabs>

      <div v-if="selectedFiles.length" class="local-path-section">
        <el-form-item :label="localPathLabel" required>
          <el-input
            v-model="clientLocalRoot"
            :placeholder="localPathPlaceholder"
            clearable
            :disabled="detecting"
          />
        </el-form-item>
        <el-text size="small" type="info" class="local-path-tip">
          浏览器无法读取您电脑上的完整路径，请填写与所选文件对应的本地文件夹路径；Excel「相对路径」列将生成指向您电脑原文件的超链接。
        </el-text>
      </div>

      <div v-if="selectedFiles.length" class="file-summary">

        <el-alert

          :title="`已选择 ${selectedFiles.length} 个发票文件`"

          type="success"

          :closable="false"

          show-icon

        />

        <div class="file-names">

          <el-text v-for="(file, index) in selectedFiles.slice(0, 8)" :key="index" size="small" type="info" style="display:block;margin:4px 0;">

            {{ file.webkitRelativePath || file.name }}

          </el-text>

          <el-text v-if="selectedFiles.length > 8" size="small" type="info">... 还有 {{ selectedFiles.length - 8 }} 个</el-text>

        </div>

      </div>



      <div class="action-section">

        <el-button

          type="primary"

          size="large"

          :loading="detecting"

          :disabled="!canStart"

          @click="startVerify"

        >

          <el-icon><Search /></el-icon>

          开始查验

        </el-button>

        <el-button size="large" :disabled="detecting" @click="clearFiles">清空</el-button>

        <el-button
          v-if="canStop"
          type="danger"
          size="large"
          :loading="cancellingTaskId === currentTaskId"
          @click="handleCancelTask(currentTaskId)"
        >
          停止任务
        </el-button>

        <el-button

          type="success"

          size="large"

          :disabled="!canDownload"

          @click="handleDownloadExcel"

        >

          <el-icon><Download /></el-icon>

          下载 Excel 报告

        </el-button>

      </div>



      <div v-if="detecting || taskPhase" class="progress-section">

        <div class="progress-meta">

          <el-tag :type="phaseTagType">{{ phaseLabel }}</el-tag>

          <span>{{ progressText }}</span>

          <span v-if="elapsedText">已用时 {{ elapsedText }}</span>

        </div>

        <el-progress :percentage="progress" :status="progressStatus" />

        <div v-if="stats.total" class="stats-row">

          <el-tag type="success">正常 {{ stats.normal }}</el-tag>

          <el-tag type="danger">红冲 {{ stats.red_flush }}</el-tag>

          <el-tag type="warning">作废 {{ stats.void }}</el-tag>

          <el-tag type="info">失败 {{ stats.verify_failed + stats.ocr_failed }}</el-tag>

          <el-tag v-if="stats.cache_hits" type="info">资产库 {{ stats.cache_hits }}</el-tag>

          <el-tag v-if="stats.api_calls" type="primary">API {{ stats.api_calls }}</el-tag>

        </div>

      </div>



      <div v-if="resultRows.length" class="result-section">

        <div class="result-toolbar">

          <span class="result-title">查验结果（{{ filteredRows.length }} 条）</span>

          <el-select v-model="filterType" placeholder="筛选" clearable style="width: 160px">

            <el-option label="全部" value="" />

            <el-option label="仅红冲/作废" value="high" />

            <el-option label="开票后红冲" value="post_red" />

            <el-option label="失败" value="failed" />

          </el-select>

        </div>

        <el-table :data="filteredRows" border stripe max-height="520" size="small" :row-class-name="rowClassName">

          <el-table-column type="index" label="#" width="50" />

          <el-table-column prop="filename" label="文件名" min-width="140" show-overflow-tooltip />

          <el-table-column label="发票号码" min-width="120" show-overflow-tooltip>

            <template #default="{ row }">{{ row.ocr?.number || '—' }}</template>

          </el-table-column>

          <el-table-column label="识别来源" width="90">

            <template #default="{ row }">{{ ocrSourceLabel(row.ocr?.ocr_source) }}</template>

          </el-table-column>

          <el-table-column label="开票日期" width="110">

            <template #default="{ row }">{{ row.ocr?.date || '—' }}</template>

          </el-table-column>

          <el-table-column label="价税合计" width="100">

            <template #default="{ row }">{{ row.verify?.totalfee || row.ocr?.totalfee || '—' }}</template>

          </el-table-column>

          <el-table-column label="状态" width="100">

            <template #default="{ row }">

              <el-tag v-if="row.verify?.state_label" :type="stateTagType(row.verify?.state)" size="small">

                {{ row.verify.state_label }}

              </el-tag>

              <el-tag v-else type="info" size="small">未查验</el-tag>

            </template>

          </el-table-column>

          <el-table-column label="风险" width="80">

            <template #default="{ row }">

              <el-tag :type="riskTagType(row.risk_level)" size="small">{{ riskLabel(row.risk_level) }}</el-tag>

            </template>

          </el-table-column>

          <el-table-column label="凭证" width="70" align="center">

            <template #default="{ row }">

              <el-button v-if="row.evidence_url" link type="primary" @click="previewImage(row.evidence_url)">预览</el-button>

            </template>

          </el-table-column>

          <el-table-column prop="relative_path" label="相对路径" min-width="160" show-overflow-tooltip />

          <el-table-column prop="error" label="备注" min-width="120" show-overflow-tooltip />

        </el-table>

      </div>

    </el-card>



    <el-dialog v-model="previewVisible" title="图片预览" width="720px" destroy-on-close>

      <img v-if="previewUrl" :src="previewUrl" alt="preview" class="preview-img" />

    </el-dialog>

  </div>

</template>



<script setup>

import { ref, computed, onMounted, onUnmounted } from 'vue'

import { ElMessage, ElMessageBox } from 'element-plus'

import { Folder, Search, Download, UploadFilled } from '@element-plus/icons-vue'

import {

  uploadBatch,

  getTaskStatus,

  listTasks,

  getTaskResult,

  cancelTask,

  downloadExcelReport,

  fetchImageBlob

} from '@/api/invoice-verify'



const BATCH_SIZE = 20

const TASK_STORAGE_KEY = 'invoice_verify_active_task'

const MAX_FILES = 500

const MAX_SINGLE = 20 * 1024 * 1024

const MAX_TOTAL = 1024 * 1024 * 1024



const uploadMode = ref('upload')

const uploadRef = ref(null)

const folderInputRef = ref(null)

const uploadFileList = ref([])

const selectedFiles = ref([])
const clientLocalRoot = ref('')
const detecting = ref(false)

const progress = ref(0)

const progressText = ref('')

const progressStatus = ref('')

const taskPhase = ref('')

const currentTaskId = ref(null)

const resultData = ref(null)

const filterType = ref('')

const previewVisible = ref(false)

const previewUrl = ref('')

const elapsedSeconds = ref(0)

const taskList = ref([])

const taskListLoading = ref(false)

const cancellingTaskId = ref(null)

const cancelRequested = ref(false)


let progressPollTimer = null

let elapsedTimer = null



const canStart = computed(() =>
  selectedFiles.value.length > 0
  && clientLocalRoot.value.trim().length > 0
  && !detecting.value
)

const localPathLabel = computed(() =>
  uploadMode.value === 'folder' ? '所选文件夹在您电脑上的路径' : '这些文件所在的文件夹路径'
)

const localPathPlaceholder = computed(() => {
  const f = selectedFiles.value[0]
  if (uploadMode.value === 'folder' && f?.webkitRelativePath) {
    const rootName = f.webkitRelativePath.split('/')[0]
    return `例如 D:\\发票\\${rootName}`
  }
  return '例如 D:\\发票\\2025'
})

const canDownload = computed(() => !!currentTaskId.value && taskPhase.value === 'completed')

const canStop = computed(() =>
  !!currentTaskId.value && ['uploading', 'processing', 'cancelling'].includes(taskPhase.value)
)

const resultRows = computed(() => resultData.value?.rows || [])

const stats = computed(() => resultData.value?.stats || {})



const phaseLabel = computed(() => ({

  uploading: '上传中',

  processing: '查验中',

  cancelling: '停止中',

  cancelled: '已停止',

  completed: '已完成',

  failed: '失败'

}[taskPhase.value] || ''))



const phaseTagType = computed(() => ({

  uploading: 'warning',

  processing: 'primary',

  cancelling: 'warning',

  cancelled: 'info',

  completed: 'success',

  failed: 'danger'

}[taskPhase.value] || 'info'))



const elapsedText = computed(() => {

  const s = elapsedSeconds.value

  if (s < 60) return `${s} 秒`

  return `${Math.floor(s / 60)} 分 ${s % 60} 秒`

})



const filteredRows = computed(() => {

  const list = resultRows.value

  if (!filterType.value) return list

  if (filterType.value === 'high') {

    return list.filter(r => ['high'].includes(r.risk_level) || [2, 3, 7, 8].includes(r.verify?.state))

  }

  if (filterType.value === 'post_red') {

    return list.filter(r => (r.risk_tags || []).includes('post_issue_red_flush'))

  }

  if (filterType.value === 'failed') {

    return list.filter(r => r.error || (r.risk_tags || []).some(t => t.includes('failed')))

  }

  return list

})



function isInvoiceFile(name) {

  const n = name.toLowerCase()

  return n.endsWith('.jpg') || n.endsWith('.jpeg') || n.endsWith('.png') || n.endsWith('.pdf')

}



function pickValidFiles(files) {

  let totalSize = 0

  const picked = []

  for (const f of files) {

    if (!isInvoiceFile(f.name)) continue

    if (f.size > MAX_SINGLE) {

      ElMessage.warning(`${f.name} 超过 20MB，已跳过`)

      continue

    }

    totalSize += f.size

    if (picked.length >= MAX_FILES || totalSize > MAX_TOTAL) {

      ElMessage.warning('文件数量或总大小超限，部分已跳过')

      break

    }

    picked.push(f)

  }

  return picked

}



function setSelectedFiles(files) {

  selectedFiles.value = files

  if (files.length) {

    ElMessage.success(`已选择 ${files.length} 个发票文件`)

  }

}



function handleFileChange(_file, fileList) {

  uploadFileList.value = fileList

  const rawFiles = fileList.map(item => item.raw).filter(Boolean)

  const picked = pickValidFiles(rawFiles)

  setSelectedFiles(picked)

  if (!picked.length && rawFiles.length) {

    ElMessage.warning('未找到支持的 JPG/PNG/PDF 文件')

  }

}



function handleFileRemove(_file, fileList) {

  uploadFileList.value = fileList

  const rawFiles = fileList.map(item => item.raw).filter(Boolean)

  selectedFiles.value = pickValidFiles(rawFiles)

}



function triggerFolderSelect() {

  folderInputRef.value?.click()

}



function handleFolderInputChange(event) {

  const files = Array.from(event.target.files || [])

  const picked = pickValidFiles(files)

  setSelectedFiles(picked)

  if (!picked.length) {

    ElMessage.warning('未找到支持的 JPG/PNG/PDF 文件')

  }

  if (folderInputRef.value) folderInputRef.value.value = ''

}



function clearFiles() {

  uploadFileList.value = []

  selectedFiles.value = []

  clientLocalRoot.value = ''

  uploadRef.value?.clearFiles()

  resultData.value = null

  taskPhase.value = ''

  progress.value = 0

}



function stateTagType(state) {

  if (state === 1) return 'success'

  if (state === 2) return 'warning'

  if ([3, 7, 8].includes(state)) return 'danger'

  return 'info'

}



function riskTagType(level) {

  return { high: 'danger', medium: 'warning', low: 'success' }[level] || 'info'

}



function riskLabel(level) {

  return { high: '高', medium: '中', low: '低' }[level] || level || '—'

}



function ocrSourceLabel(source) {

  return {

    pdf_text: 'PDF文本',

    qr: '二维码',

    paddleocr: 'PaddleOCR',

    easyocr: 'EasyOCR',

    jisuapi: '极速OCR'

  }[source] || source || '—'

}



function taskStatusLabel(status) {

  return {
    uploading: '上传中',
    processing: '查验中',
    cancelling: '停止中',
    cancelled: '已停止',
    completed: '已完成',
    failed: '失败'
  }[status] || status || '—'

}



function taskStatusTagType(status) {

  return {
    uploading: 'warning',
    processing: 'primary',
    cancelling: 'warning',
    cancelled: 'info',
    completed: 'success',
    failed: 'danger'
  }[status] || 'info'

}



function formatTaskTime(iso) {

  if (!iso) return '—'

  const d = new Date(iso)

  if (Number.isNaN(d.getTime())) return iso

  const pad = n => String(n).padStart(2, '0')

  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`

}



function taskRowClassName({ row }) {

  return row.task_id === currentTaskId.value ? 'row-active-task' : ''

}



async function loadTaskList() {

  taskListLoading.value = true

  try {

    const res = await listTasks({ limit: 50 })

    if (res.code === 200 && res.data?.list) {

      taskList.value = res.data.list

    }

  } catch (e) {

    console.error(e)

  } finally {

    taskListLoading.value = false

  }

}



async function attachToTask(taskId, { silent = false } = {}) {

  if (!taskId) return

  stopTimers()

  currentTaskId.value = taskId

  sessionStorage.setItem(TASK_STORAGE_KEY, taskId)

  resultData.value = null

  progress.value = 0

  progressStatus.value = ''

  progressText.value = ''

  taskPhase.value = ''

  detecting.value = false



  const st = await getTaskStatus(taskId)

  if (st.code !== 200 || !st.data) {

    if (!silent) ElMessage.warning(st.message || '无法加载任务状态')

    return

  }

  const data = st.data

  taskPhase.value = data.status

  progress.value = data.progress || 0

  progressText.value = data.message || ''



  if (data.status === 'completed') {

    const r = await getTaskResult(taskId)

    if (r.code === 200) resultData.value = r.data

  } else if (['uploading', 'processing', 'cancelling'].includes(data.status)) {

    detecting.value = true

    startElapsedTimer()

    progressPollTimer = setInterval(() => pollTaskStatus(taskId), 2000)

  } else if (data.status === 'cancelled') {

    progressStatus.value = 'warning'

  } else if (data.status === 'failed') {

    progressStatus.value = 'exception'

  }

}



async function handleSelectTask(row) {

  await attachToTask(row.task_id)

}



async function handleCancelTask(taskId) {

  if (!taskId || cancellingTaskId.value) return

  try {

    await ElMessageBox.confirm(
      '停止后不会再处理剩余文件；当前正在执行的单张发票可能需要完成后才会结束。确认停止吗？',
      '停止查验任务',
      {
        confirmButtonText: '确认停止',
        cancelButtonText: '继续执行',
        type: 'warning'
      }
    )

    cancellingTaskId.value = taskId

    if (taskId === currentTaskId.value) cancelRequested.value = true

    const res = await cancelTask(taskId)

    if (res.code !== 200) throw new Error(res.message || '停止任务失败')

    if (taskId === currentTaskId.value && res.data) {

      taskPhase.value = res.data.status || 'cancelling'

      progressText.value = res.data.message || res.message

      if (taskPhase.value === 'cancelled') {

        stopTimers()

        detecting.value = false

        progressStatus.value = 'warning'

      }

    }

    ElMessage.success(res.message || '停止请求已提交')

    await loadTaskList()

  } catch (e) {

    if (e !== 'cancel' && e !== 'close') {

      ElMessage.error(e.message || '停止任务失败')

    }

  } finally {

    cancellingTaskId.value = null

  }

}



async function handleDownloadTaskExcel(taskId) {

  currentTaskId.value = taskId

  taskPhase.value = 'completed'

  if (!resultData.value) {

    const r = await getTaskResult(taskId)

    if (r.code === 200) resultData.value = r.data

  }

  await handleDownloadExcel()

}



function rowClassName({ row }) {

  return row.risk_level === 'high' ? 'row-high-risk' : ''

}



async function previewImage(url) {

  try {

    const blob = await fetchImageBlob(url)

    if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)

    previewUrl.value = URL.createObjectURL(blob)

    previewVisible.value = true

  } catch (e) {

    ElMessage.error('预览失败')

  }

}



function startElapsedTimer() {

  elapsedSeconds.value = 0

  if (elapsedTimer) clearInterval(elapsedTimer)

  const start = Date.now()

  elapsedTimer = setInterval(() => {

    elapsedSeconds.value = Math.floor((Date.now() - start) / 1000)

  }, 1000)

}



function stopTimers() {

  if (progressPollTimer) {

    clearInterval(progressPollTimer)

    progressPollTimer = null

  }

  if (elapsedTimer) {

    clearInterval(elapsedTimer)

    elapsedTimer = null

  }

}



async function pollTaskStatus(taskId) {

  try {

    const res = await getTaskStatus(taskId)

    if (res.code !== 200 || !res.data) return

    const st = res.data

    progress.value = st.progress || 0

    progressText.value = st.message || ''

    taskPhase.value = st.status || ''

    const idx = taskList.value.findIndex(t => t.task_id === taskId)

    if (idx >= 0) {

      taskList.value[idx] = {

        ...taskList.value[idx],

        status: st.status,

        progress: st.progress || 0,

        message: st.message || '',

        processed_files: st.processed_files ?? taskList.value[idx].processed_files,

        total_files: st.total_files ?? taskList.value[idx].total_files

      }

    }

    if (st.status === 'completed') {

      stopTimers()

      progressStatus.value = 'success'

      const resultRes = await getTaskResult(taskId)

      if (resultRes.code === 200) {

        resultData.value = resultRes.data

        ElMessage.success('查验完成，可下载 Excel 报告')

      }

      detecting.value = false

      await loadTaskList()

    } else if (st.status === 'failed') {

      stopTimers()

      progressStatus.value = 'exception'

      ElMessage.error(st.message || '任务失败')

      detecting.value = false

    } else if (st.status === 'cancelled') {

      stopTimers()

      progressStatus.value = 'warning'

      detecting.value = false

      cancelRequested.value = false

      ElMessage.info(st.message || '任务已停止')

      await loadTaskList()

    }

  } catch (e) {

    console.error(e)

  }

}



async function startVerify() {

  if (!selectedFiles.value.length) {

    ElMessage.warning('请先选择发票文件')

    return

  }

  if (!clientLocalRoot.value.trim()) {

    ElMessage.warning('请填写本地文件夹路径，Excel 超链接才能打开您电脑上的原文件')

    return

  }

  detecting.value = true

  cancelRequested.value = false

  progress.value = 0

  progressStatus.value = ''

  resultData.value = null

  taskPhase.value = 'uploading'

  startElapsedTimer()

  stopTimers()



  const files = selectedFiles.value

  const total = files.length

  const batches = Math.ceil(total / BATCH_SIZE)

  let taskId = null



  try {

    for (let i = 0; i < batches; i++) {

      if (cancelRequested.value) break

      const batch = files.slice(i * BATCH_SIZE, (i + 1) * BATCH_SIZE)

      const formData = new FormData()

      batch.forEach(f => {

        formData.append('files', f)

        if (f.webkitRelativePath) {

          formData.append(`relative_path_${f.name}`, f.webkitRelativePath)

        }

      })

      formData.append('batch_index', String(i))

      formData.append('is_first_batch', i === 0 ? 'true' : 'false')

      formData.append('is_last_batch', i === batches - 1 ? 'true' : 'false')

      formData.append('total_files', String(total))

      if (i === 0) {
        formData.append('client_local_root', clientLocalRoot.value.trim())
      }

      if (taskId) formData.append('task_id', taskId)



      progressText.value = `上传第 ${i + 1}/${batches} 批...`

      const res = await uploadBatch(formData)

      if (res.code !== 200) throw new Error(res.message || '上传失败')

      if (i === 0 && res.data?.task_id) {

        taskId = res.data.task_id

        currentTaskId.value = taskId

        sessionStorage.setItem(TASK_STORAGE_KEY, taskId)

        await loadTaskList()

        progressPollTimer = setInterval(() => pollTaskStatus(taskId), 2000)

        pollTaskStatus(taskId)

      }

    }

  } catch (e) {

    stopTimers()

    detecting.value = false

    if (cancelRequested.value) {

      taskPhase.value = 'cancelled'

      progressStatus.value = 'warning'

      progressText.value = '任务已停止'

    } else {

      progressStatus.value = 'exception'

      ElMessage.error(e.message || '提交失败')

    }

  }

}



async function handleDownloadExcel() {

  if (!currentTaskId.value) return

  try {

    const blob = await downloadExcelReport(currentTaskId.value)

    const url = window.URL.createObjectURL(blob)

    const a = document.createElement('a')

    a.href = url

    a.download = resultData.value?.report_filename || `发票查验报告_${currentTaskId.value.slice(0, 8)}.xlsx`

    a.click()

    window.URL.revokeObjectURL(url)

    ElMessage.success('下载已开始')

  } catch (e) {

    ElMessage.error(e.message || '下载失败')

  }

}



onMounted(async () => {

  await loadTaskList()

  const running = taskList.value.find(t => ['uploading', 'processing', 'cancelling'].includes(t.status))

  const saved = sessionStorage.getItem(TASK_STORAGE_KEY)

  const targetId = running?.task_id || saved

  if (targetId) {

    await attachToTask(targetId, { silent: true })

  }

})



onUnmounted(() => stopTimers())

</script>



<style scoped lang="scss">

.invoice-verify-page {

  padding: 16px;

}

.task-history-section {
  margin-bottom: 20px;
}

.task-history-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.task-history-title {
  font-weight: 600;
  font-size: 14px;
}

:deep(.row-active-task) {
  background-color: #ecf5ff !important;
}

.card-header {

  display: flex;

  flex-direction: column;

  gap: 6px;

  .title { font-size: 18px; font-weight: 600; }

  .subtitle { font-size: 13px; color: #909399; }

}

.upload-tabs { margin-bottom: 8px; }

.local-path-section {
  margin: 12px 0;
  max-width: 720px;
  .local-path-tip { display: block; margin-top: 4px; line-height: 1.6; }
}

.upload-section,

.folder-section {

  margin: 8px 0 16px;

  .el-upload__tip { margin-top: 12px; color: #909399; font-size: 13px; line-height: 1.6; }

}

.upload-dragger { width: 100%; }

.file-summary { margin: 16px 0; }

.file-names { margin-top: 8px; padding: 8px; background: #f5f7fa; border-radius: 4px; }

.action-section {

  display: flex;

  gap: 12px;

  flex-wrap: wrap;

  margin: 20px 0;

}

.progress-section {

  margin: 20px 0;

  .progress-meta {

    display: flex;

    gap: 16px;

    align-items: center;

    margin-bottom: 8px;

    font-size: 13px;

    color: #606266;

  }

  .stats-row { margin-top: 12px; display: flex; gap: 8px; flex-wrap: wrap; }

}

.result-section { margin-top: 24px; }

.result-toolbar {

  display: flex;

  justify-content: space-between;

  align-items: center;

  margin-bottom: 12px;

  .result-title { font-weight: 600; }

}

.preview-img { max-width: 100%; display: block; margin: 0 auto; }

:deep(.row-high-risk) { background-color: #fef0f0 !important; }

</style>


