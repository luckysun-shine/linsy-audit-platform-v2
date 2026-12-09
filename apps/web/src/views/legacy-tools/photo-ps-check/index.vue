<template>
  <div class="photo-ps-check-container">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span class="title">🖼️ 图片PS篡改验证</span>
          <span class="subtitle">批量检测图片是否被Photoshop等工具编辑过，支持元数据痕迹与ELA异常分析</span>
          <div class="header-guides">
            <a
              class="guide-card guide-card-primary"
              href="https://29a.ch/photo-forensics/#forensic-magnifier"
              target="_blank"
              rel="noopener noreferrer"
            >
              <el-icon class="guide-icon"><Search /></el-icon>
              <div class="guide-text">
                <strong>单个图片详细分析（Forensically）</strong>
                <span>打开在线取证放大镜，可做克隆检测、ELA、噪声与元数据分析</span>
              </div>
              <el-icon class="guide-arrow"><Link /></el-icon>
            </a>
            <a
              class="guide-card guide-card-help"
              href="http://10.20.2.73:1111/share/rj4lfokl"
              target="_blank"
              rel="noopener noreferrer"
            >
              <el-icon class="guide-icon"><Document /></el-icon>
              <div class="guide-text">
                <strong>使用说明</strong>
                <span>查看本工具操作步骤与结果判读指引</span>
              </div>
              <el-icon class="guide-arrow"><Link /></el-icon>
            </a>
          </div>
        </div>
      </template>

      <!-- 上传方式选择 -->
      <el-tabs v-model="uploadMode" class="upload-tabs">
        <!-- 文件上传方式 -->
        <el-tab-pane label="文件上传" name="upload">
          <div class="upload-section">
            <el-upload
              ref="uploadRef"
              class="upload-dragger"
              drag
              :auto-upload="false"
              :on-change="handleFileChange"
              :on-remove="handleFileRemove"
              :before-upload="beforeUpload"
              :file-list="fileList"
              accept=".jpg,.jpeg,.png,.tiff,.tif,.bmp"
              multiple
              :limit="1000"
            >
              <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
              <div class="el-upload__text">
                将图片文件拖到此处，或<em>点击上传</em>
              </div>
              <template #tip>
                <div class="el-upload__tip">
                  支持格式：JPG、JPEG、PNG、TIFF、BMP<br>
                  单个文件不超过50MB，总大小不超过500MB，最多1000个文件
                </div>
              </template>
            </el-upload>
          </div>
        </el-tab-pane>

        <!-- 选择文件夹方式 -->
        <el-tab-pane label="选择文件夹" name="folder">
          <div class="folder-section">
            <div class="folder-upload-wrapper">
              <input
                ref="folderInputRef"
                type="file"
                webkitdirectory
                directory
                multiple
                accept=".jpg,.jpeg,.png,.tiff,.tif,.bmp"
                style="display: none"
                @change="handleFolderInputChange"
              />
              <el-button 
                type="primary" 
                size="large"
                @click="triggerFolderSelect"
              >
                <el-icon><Folder /></el-icon>
                选择本地文件夹
              </el-button>
              <div class="el-upload__tip">
                点击按钮选择本地文件夹，系统会自动读取文件夹中的所有图片文件<br>
                支持格式：JPG、JPEG、PNG、TIFF、BMP<br>
                单个文件不超过50MB，总大小不超过500MB，最多1000个文件
              </div>
            </div>
            <div v-if="folderFileList.length > 0" class="folder-info">
              <el-alert
                :title="`已选择文件夹，共 ${folderFileList.length} 个图片文件`"
                type="success"
                :closable="false"
                show-icon
              />
              <div class="folder-file-list">
                <el-text type="info" size="small">
                  已选择文件列表（前10个）：
                </el-text>
                <div class="file-names">
                  <el-text 
                    v-for="(file, index) in folderFileList.slice(0, 10)" 
                    :key="index"
                    type="info"
                    size="small"
                    style="display: block; margin: 4px 0;"
                  >
                    {{ file.name }}
                  </el-text>
                  <el-text 
                    v-if="folderFileList.length > 10"
                    type="info"
                    size="small"
                    style="display: block; margin: 4px 0;"
                  >
                    ... 还有 {{ folderFileList.length - 10 }} 个文件
                  </el-text>
                </div>
              </div>
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>

      <!-- 检测选项 -->
      <div class="options-section">
        <el-divider content-position="left">检测选项</el-divider>
        <el-checkbox-group v-model="detectOptions">
          <el-checkbox label="detect_ps">检测PS/后期软件编辑（元数据）</el-checkbox>
          <el-checkbox label="detect_ela">检测ELA像素异常（仅JPEG）</el-checkbox>
          <el-checkbox label="detect_seal">检测印章及疑似PS贴章</el-checkbox>
        </el-checkbox-group>
        <div class="sensitivity-section">
          <span class="sensitivity-label">检测灵敏度：</span>
          <el-radio-group v-model="sensitivityMode">
            <el-radio label="normal">标准</el-radio>
            <el-radio label="strict">严格（减少误报）</el-radio>
            <el-radio label="sensitive">敏感（提高检出）</el-radio>
          </el-radio-group>
        </div>
        <div class="auto-mode-hint">
          <el-text type="info" size="small">
            系统将自动识别每张图片为「截图/回单」或「拍照」，并匹配对应的 ELA 检测策略，无需手动选择。
          </el-text>
        </div>
      </div>

      <!-- 操作按钮 -->
      <div class="action-section">
        <el-button
          type="primary"
          size="large"
          :loading="detecting"
          :disabled="!canStartDetection"
          @click="startDetection"
        >
          <el-icon><Search /></el-icon>
          开始检测
        </el-button>
        <el-button
          v-if="uploadMode === 'upload'"
          @click="clearFiles"
          :disabled="fileList.length === 0"
        >
          清空文件
        </el-button>
        <el-button
          v-if="uploadMode === 'folder'"
          @click="() => { folderFileList = []; folderInputRef.value = null }"
          :disabled="folderFileList.length === 0"
        >
          清空文件夹
        </el-button>
      </div>

      <!-- 进度显示（大批量任务） -->
      <div v-if="detecting" class="progress-section">
        <div class="progress-header">
          <el-tag :type="taskPhaseTagType" size="large">{{ taskPhaseLabel }}</el-tag>
          <el-text v-if="currentTaskId" type="info" size="small" class="task-id-text">
            任务ID：{{ currentTaskId }}
          </el-text>
        </div>
        <el-progress
          :percentage="progress"
          :status="progressStatus"
          :format="progressFormat"
          :stroke-width="20"
        />
        <div class="progress-text">{{ progressText }}</div>
        <div class="progress-stats">
          <div class="stat-item">
            <span class="label">总文件</span>
            <span class="value">{{ taskStats.total_files || '—' }}</span>
          </div>
          <div class="stat-item">
            <span class="label">已上传</span>
            <span class="value">{{ uploadProgressText }}</span>
          </div>
          <div class="stat-item">
            <span class="label">已检测</span>
            <span class="value">{{ processProgressText }}</span>
          </div>
          <div v-if="taskStats.total_batches > 0" class="stat-item">
            <span class="label">检测批次</span>
            <span class="value">{{ batchProgressText }}</span>
          </div>
          <div class="stat-item">
            <span class="label">已耗时</span>
            <span class="value">{{ elapsedText }}</span>
          </div>
          <div v-if="etaText" class="stat-item">
            <span class="label">预计剩余</span>
            <span class="value">{{ etaText }}</span>
          </div>
        </div>
        <el-alert
          v-if="taskStats.total_files >= 100"
          type="info"
          :closable="false"
          show-icon
          class="long-task-hint"
          title="大批量检测进行中，请勿关闭页面或重启后端；可切换至其他浏览器标签，但不要刷新本页。"
        />
      </div>

      <!-- 检测结果 -->
      <div v-if="detectionResults" class="results-section">
        <el-divider content-position="left">检测结果</el-divider>
        
        <!-- 统计卡片 -->
        <div class="stats-cards">
          <el-card class="stat-card">
            <div class="stat-number">{{ detectionResults.total_files || 0 }}</div>
            <div class="stat-label">总文件数</div>
          </el-card>
          <el-card class="stat-card danger">
            <div class="stat-number">{{ detectionResults.high_risk_count || 0 }}</div>
            <div class="stat-label">高风险</div>
          </el-card>
          <el-card class="stat-card warning">
            <div class="stat-number">{{ detectionResults.medium_risk_count || 0 }}</div>
            <div class="stat-label">中风险</div>
          </el-card>
          <el-card class="stat-card" style="border-left-color: #67C23A;">
            <div class="stat-number">{{ detectionResults.low_risk_count || 0 }}</div>
            <div class="stat-label">低风险</div>
          </el-card>
          <el-card class="stat-card success">
            <div class="stat-number">{{ detectionResults.none_risk_count || 0 }}</div>
            <div class="stat-label">无风险</div>
          </el-card>
          <el-card class="stat-card warning">
            <div class="stat-number">{{ detectionResults.ps_edited_count || 0 }}</div>
            <div class="stat-label">PS编辑</div>
          </el-card>
          <el-card class="stat-card" style="border-left-color: #9c27b0;">
            <div class="stat-number">{{ detectionResults.ela_anomaly_count || 0 }}</div>
            <div class="stat-label">ELA异常</div>
          </el-card>
          <el-card class="stat-card" style="border-left-color: #7b1fa2;">
            <div class="stat-number">{{ detectionResults.ela_regional_count || 0 }}</div>
            <div class="stat-label">ELA局部异常</div>
          </el-card>
          <el-card class="stat-card" style="border-left-color: #5e35b1;">
            <div class="stat-number">{{ detectionResults.multi_quality_count || 0 }}</div>
            <div class="stat-label">多质量ELA</div>
          </el-card>
          <el-card class="stat-card" style="border-left-color: #3949ab;">
            <div class="stat-number">{{ detectionResults.heatmap_count || 0 }}</div>
            <div class="stat-label">ELA热力图</div>
          </el-card>
          <el-card class="stat-card" style="border-left-color: #e53935;">
            <div class="stat-number">{{ detectionResults.seal_count || 0 }}</div>
            <div class="stat-label">有印章</div>
          </el-card>
          <el-card class="stat-card danger">
            <div class="stat-number">{{ detectionResults.seal_paste_suspicious_count || 0 }}</div>
            <div class="stat-label">疑似贴章</div>
          </el-card>
          <el-card class="stat-card" style="border-left-color: #1976d2;">
            <div class="stat-number">{{ detectionResults.screenshot_count || 0 }}</div>
            <div class="stat-label">截图/回单</div>
          </el-card>
          <el-card class="stat-card" style="border-left-color: #388e3c;">
            <div class="stat-number">{{ detectionResults.photo_count || 0 }}</div>
            <div class="stat-label">拍照</div>
          </el-card>
          <el-card v-if="detectionResults.uncertain_type_count" class="stat-card" style="border-left-color: #757575;">
            <div class="stat-number">{{ detectionResults.uncertain_type_count || 0 }}</div>
            <div class="stat-label">类型不确定</div>
          </el-card>
        </div>

        <!-- 操作按钮 -->
        <div class="result-actions">
          <el-button type="primary" @click="downloadExcel">
            <el-icon><Download /></el-icon>
            下载Excel报告
          </el-button>
          <el-button @click="viewDetails">
            <el-icon><View /></el-icon>
            查看详细信息
          </el-button>
        </div>

        <!-- 详细表格 -->
        <div v-if="showDetails" class="details-table">
          <div class="table-toolbar">
            <span class="toolbar-label">风险筛选：</span>
            <el-select v-model="riskFilter" placeholder="全部" style="width: 140px" clearable>
              <el-option label="全部" value="" />
              <el-option label="高风险" value="high" />
              <el-option label="中风险" value="medium" />
              <el-option label="低风险" value="low" />
              <el-option label="无风险" value="none" />
            </el-select>
            <el-text v-if="detectionResults.sensitivity" type="info" size="small" class="sensitivity-hint">
              灵敏度：{{ getSensitivityLabel(detectionResults.sensitivity) }}
              <span> | ELA：{{ getElaModeLabel(detectionResults.ela_mode || 'auto') }}（按图识别）</span>
            </el-text>
          </div>
          <el-table
            :data="filteredResults"
            stripe
            border
            style="width: 100%"
            max-height="600"
            :default-sort="{ prop: 'overall_score', order: 'descending' }"
          >
            <el-table-column type="index" label="序号" width="60" />
            <el-table-column prop="file_name" label="文件名" min-width="200" show-overflow-tooltip />
            <el-table-column prop="file_path" label="文件路径" min-width="300" show-overflow-tooltip />
            <el-table-column label="文件大小" width="100">
              <template #default="{ row }">
                {{ formatFileSize(row.file_size) }}
              </template>
            </el-table-column>
            <el-table-column label="图像类型" width="120">
              <template #default="{ row }">
                <el-tag :type="getImageTypeTagType(row.image_type)" size="small">
                  {{ row.image_type_label || '—' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="类型置信度" width="100">
              <template #default="{ row }">
                <span v-if="row.image_type_confidence">{{ row.image_type_confidence }}%</span>
                <span v-else>—</span>
              </template>
            </el-table-column>
            <el-table-column label="ELA策略" width="110">
              <template #default="{ row }">
                {{ getElaModeLabel(row.ela_mode) }}
              </template>
            </el-table-column>
            <el-table-column label="综合风险" width="100">
              <template #default="{ row }">
                <el-tag :type="getRiskTagType(row.overall_risk)" size="small">
                  {{ getRiskLabel(row.overall_risk) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="overall_score" label="综合分数" width="90" sortable />
            <el-table-column label="PS编辑" width="100">
              <template #default="{ row }">
                <el-tag :type="row.ps_edited ? 'warning' : 'success'" size="small">
                  {{ row.ps_edited ? '是' : '否' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="PS风险" width="90">
              <template #default="{ row }">
                <el-tag :type="getRiskTagType(row.ps_risk)" size="small">
                  {{ getRiskLabel(row.ps_risk) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="ELA异常" width="130">
              <template #default="{ row }">
                <el-tag v-if="!row.ela_applicable" type="info" size="small">不适用</el-tag>
                <el-tag
                  v-else-if="row.ela_anomaly"
                  :type="getElaTagType(row.ela_confidence)"
                  size="small"
                >
                  是 ({{ row.ela_score }}%)
                </el-tag>
                <el-tag v-else type="success" size="small">否</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="ELA区域" width="110" show-overflow-tooltip>
              <template #default="{ row }">
                <span v-if="row.ela_applicable">
                  {{ row.ela_region_count || 0 }}区 / {{ row.ela_largest_region_pct || 0 }}%
                </span>
                <span v-else>-</span>
              </template>
            </el-table-column>
            <el-table-column label="ELA局部" width="100">
              <template #default="{ row }">
                <el-tag v-if="row.ela_applicable && row.ela_regional_anomaly" type="warning" size="small">
                  是 ({{ row.ela_regional_ratio }})
                </el-tag>
                <el-tag v-else-if="row.ela_applicable" type="success" size="small">否</el-tag>
                <el-tag v-else type="info" size="small">不适用</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="ELA热点" width="120" show-overflow-tooltip>
              <template #default="{ row }">
                <span v-if="row.ela_applicable && row.ela_hotspot_count">
                  {{ row.ela_hotspot_count }}处 {{ (row.ela_hotspot_positions || []).join('、') }}
                </span>
                <span v-else>-</span>
              </template>
            </el-table-column>
            <el-table-column label="多质量ELA" width="110">
              <template #default="{ row }">
                <el-tag
                  v-if="row.ela_applicable && row.multi_quality_anomaly"
                  :type="getElaTagType(row.multi_quality_confidence)"
                  size="small"
                >
                  是 ({{ row.multi_quality_score }})
                </el-tag>
                <el-tag v-else-if="row.ela_applicable" type="success" size="small">否</el-tag>
                <el-tag v-else type="info" size="small">不适用</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="原始图片" width="100">
              <template #default="{ row }">
                <el-button
                  v-if="getImagePreviewId(row)"
                  type="primary"
                  link
                  size="small"
                  @click="previewCompare(row, 'original')"
                >
                  查看
                </el-button>
                <span v-else>-</span>
              </template>
            </el-table-column>
            <el-table-column label="ELA热力图" width="100">
              <template #default="{ row }">
                <el-button
                  v-if="row.ela_heatmap_id"
                  type="primary"
                  link
                  size="small"
                  @click="previewCompare(row, 'ela')"
                >
                  查看
                </el-button>
                <span v-else>-</span>
              </template>
            </el-table-column>
            <el-table-column label="对比" width="80">
              <template #default="{ row }">
                <el-button
                  v-if="getImagePreviewId(row) || row.ela_heatmap_id"
                  type="success"
                  link
                  size="small"
                  @click="previewCompare(row, 'both')"
                >
                  对比
                </el-button>
                <span v-else>-</span>
              </template>
            </el-table-column>
            <el-table-column label="有印章" width="90">
              <template #default="{ row }">
                <el-tag :type="row.has_seal ? 'danger' : 'info'" size="small">
                  {{ row.has_seal ? '是' : '否' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="印章位置" width="100" show-overflow-tooltip>
              <template #default="{ row }">
                {{ row.has_seal ? (row.seal_positions || []).join('、') : '-' }}
              </template>
            </el-table-column>
            <el-table-column label="疑似PS贴章" width="120">
              <template #default="{ row }">
                <template v-if="row.has_seal">
                  <el-tag :type="getRiskTagType(row.seal_ps_paste_risk)" size="small">
                    {{ row.seal_ps_paste_confidence || 0 }}%
                  </el-tag>
                </template>
                <span v-else>-</span>
              </template>
            </el-table-column>
            <el-table-column prop="software" label="编辑软件" width="150" show-overflow-tooltip />
            <el-table-column prop="evidence" label="检测证据" min-width="200" show-overflow-tooltip />
          </el-table>
        </div>
      </div>
    </el-card>

    <el-dialog
      v-model="imageCompareDialogVisible"
      :title="imageCompareDialogTitle"
      width="920px"
      destroy-on-close
      @closed="revokeImageComparePreview"
    >
      <div v-if="originalPreviewUrl || heatmapPreviewUrl" class="image-compare-wrap">
        <div v-if="showOriginalInDialog" class="compare-panel">
          <div class="compare-label">原始图片</div>
          <img
            v-if="originalPreviewUrl"
            :src="originalPreviewUrl"
            alt="原始图片"
            class="compare-img"
          />
          <el-empty v-else description="暂无原始图" :image-size="60" />
        </div>
        <div v-if="showElaInDialog" class="compare-panel">
          <div class="compare-label">ELA 热力图</div>
          <img
            v-if="heatmapPreviewUrl"
            :src="heatmapPreviewUrl"
            alt="ELA热力图"
            class="compare-img"
          />
          <el-empty v-else description="暂无热力图" :image-size="60" />
        </div>
      </div>
      <el-empty v-else description="暂无图片" />
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onUnmounted, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { UploadFilled, Search, Download, View, Folder, Link, Document } from '@element-plus/icons-vue'
import {
  uploadBatch,
  downloadExcelReport,
  getTaskStatus,
  getTaskResult,
  fetchElaHeatmap,
  fetchOriginalPreview,
} from '@/api/photo-ps-check'

const uploadMode = ref('upload')
const fileList = ref([])
const folderFileList = ref([])  // 文件夹选择的文件列表
const detectOptions = ref(['detect_ps', 'detect_ela', 'detect_seal'])
const sensitivityMode = ref('normal')
const riskFilter = ref('')
const detecting = ref(false)
const progress = ref(0)
const progressText = ref('')
const progressStatus = ref('')
const taskPhase = ref('') // uploading | processing | completed | failed
const taskStats = ref({
  total_files: 0,
  uploaded_files: 0,
  processed_files: 0,
  current_batch: 0,
  total_batches: 0,
})
const taskStartedAt = ref(0)
const elapsedSeconds = ref(0)
const detectionResults = ref(null)
const showDetails = ref(false)
const uploadRef = ref(null)
const folderInputRef = ref(null)
const imageCompareDialogVisible = ref(false)
const imageCompareDialogTitle = ref('图片对比')
const heatmapPreviewUrl = ref('')
const originalPreviewUrl = ref('')
const showOriginalInDialog = ref(true)
const showElaInDialog = ref(true)

// 分批上传配置
const BATCH_SIZE = 20  // 每批上传的文件数量
const TASK_STORAGE_KEY = 'photo_ps_check_active_task'
const currentTaskId = ref(null)
let progressPollTimer = null
let elapsedTimer = null

const taskPhaseLabel = computed(() => {
  const map = {
    uploading: '上传中',
    processing: '检测中',
    completed: '已完成',
    failed: '失败',
  }
  return map[taskPhase.value] || '准备中'
})

const taskPhaseTagType = computed(() => {
  const map = {
    uploading: 'warning',
    processing: 'primary',
    completed: 'success',
    failed: 'danger',
  }
  return map[taskPhase.value] || 'info'
})

const uploadProgressText = computed(() => {
  const { uploaded_files, total_files } = taskStats.value
  if (!total_files) return '—'
  return `${uploaded_files}/${total_files}`
})

const processProgressText = computed(() => {
  const { processed_files, total_files } = taskStats.value
  if (!total_files) return '—'
  if (taskPhase.value === 'uploading' && processed_files === 0) return '等待上传完成'
  return `${processed_files}/${total_files}`
})

const batchProgressText = computed(() => {
  const { current_batch, total_batches } = taskStats.value
  if (!total_batches) return '—'
  return `${current_batch}/${total_batches}`
})

const elapsedText = computed(() => {
  const s = elapsedSeconds.value
  if (s < 60) return `${s} 秒`
  const m = Math.floor(s / 60)
  const rs = s % 60
  if (m < 60) return `${m} 分 ${rs} 秒`
  const h = Math.floor(m / 60)
  const rm = m % 60
  return `${h} 时 ${rm} 分`
})

const etaText = computed(() => {
  if (taskPhase.value !== 'processing') return ''
  const { processed_files, total_files } = taskStats.value
  if (!total_files || processed_files <= 0 || elapsedSeconds.value < 5) return ''
  const remaining = total_files - processed_files
  if (remaining <= 0) return ''
  const rate = processed_files / elapsedSeconds.value
  if (rate <= 0) return ''
  const eta = Math.ceil(remaining / rate)
  if (eta < 60) return `约 ${eta} 秒`
  const m = Math.ceil(eta / 60)
  return `约 ${m} 分钟`
})

const filteredResults = computed(() => {
  const list = detectionResults.value?.results || []
  if (!riskFilter.value) return list
  return list.filter(row => row.overall_risk === riskFilter.value)
})

// 计算是否可以开始检测
const canStartDetection = computed(() => {
  if (uploadMode.value === 'upload') {
    return fileList.value.length > 0
  } else {
    return folderFileList.value.length > 0
  }
})

// 文件上传前验证
const beforeUpload = (file) => {
  const MAX_SIZE = 50 * 1024 * 1024 // 50MB
  const ALLOWED_TYPES = ['image/jpeg', 'image/jpg', 'image/png', 'image/tiff', 'image/bmp']
  
  if (!ALLOWED_TYPES.includes(file.type)) {
    ElMessage.error(`文件 ${file.name} 不是支持的图片格式`)
    return false
  }
  
  if (file.size > MAX_SIZE) {
    ElMessage.error(`文件 ${file.name} 超过大小限制（50MB）`)
    return false
  }
  
  // 检查总大小
  const totalSize = fileList.value.reduce((sum, f) => sum + (f.size || 0), 0) + file.size
  if (totalSize > 500 * 1024 * 1024) {
    ElMessage.error('总文件大小超过限制（500MB）')
    return false
  }
  
  return true
}

// 文件变化处理
const handleFileChange = (file, files) => {
  fileList.value = files
}

// 文件移除处理
const handleFileRemove = (file, files) => {
  fileList.value = files
}

// 清空文件
const clearFiles = () => {
  fileList.value = []
  uploadRef.value?.clearFiles()
}

// 触发文件夹选择
const triggerFolderSelect = () => {
  folderInputRef.value?.click()
}

// 文件夹选择变化处理（原生input事件）
const handleFolderInputChange = (event) => {
  const files = Array.from(event.target.files || [])
  
  if (files.length === 0) {
    return
  }
  
  // 过滤出图片文件
  const imageFiles = files.filter(f => {
    const fileName = f.name.toLowerCase()
    return fileName.endsWith('.jpg') ||
           fileName.endsWith('.jpeg') ||
           fileName.endsWith('.png') ||
           fileName.endsWith('.tiff') ||
           fileName.endsWith('.tif') ||
           fileName.endsWith('.bmp')
  })

  // 检查文件大小和总数
  let totalSize = 0
  const filteredImageFiles = []
  for (const f of imageFiles) {
    const fileSize = f.size || 0
    if (fileSize > 50 * 1024 * 1024) {
      ElMessage.warning(`文件 ${f.name} 超过大小限制（50MB），已跳过`)
      continue
    }
    totalSize += fileSize
    if (totalSize > 500 * 1024 * 1024 || filteredImageFiles.length >= 1000) {
      ElMessage.warning('总文件大小或数量超过限制，部分文件已跳过')
      break
    }
    // 转换为Element Plus Upload组件需要的格式
    // 保存原始文件对象，包含webkitRelativePath信息
    filteredImageFiles.push({
      name: f.name,
      raw: f,  // 保存原始File对象，包含webkitRelativePath
      size: f.size,
      type: f.type,
      uid: Date.now() + Math.random(),
      webkitRelativePath: f.webkitRelativePath || ''  // 保存相对路径
    })
  }

  folderFileList.value = filteredImageFiles
  if (folderFileList.value.length > 0) {
    ElMessage.success(`已选择文件夹，共 ${folderFileList.value.length} 个图片文件`)
  } else {
    ElMessage.warning('选择的文件夹中没有找到支持的图片文件')
  }
  
  // 清空input，以便可以重复选择同一个文件夹
  if (folderInputRef.value) {
    folderInputRef.value.value = ''
  }
}

const resetTaskProgress = () => {
  taskPhase.value = ''
  taskStats.value = {
    total_files: 0,
    uploaded_files: 0,
    processed_files: 0,
    current_batch: 0,
    total_batches: 0,
  }
  taskStartedAt.value = 0
  elapsedSeconds.value = 0
}

const stopElapsedTimer = () => {
  if (elapsedTimer) {
    clearInterval(elapsedTimer)
    elapsedTimer = null
  }
}

const startElapsedTimer = () => {
  stopElapsedTimer()
  taskStartedAt.value = Date.now()
  elapsedSeconds.value = 0
  elapsedTimer = setInterval(() => {
    if (taskStartedAt.value) {
      elapsedSeconds.value = Math.floor((Date.now() - taskStartedAt.value) / 1000)
    }
  }, 1000)
}

const applyTaskStatus = (status) => {
  progress.value = status.progress || 0
  progressText.value = status.message || '处理中...'
  taskPhase.value = status.status || ''
  taskStats.value = {
    total_files: status.total_files || 0,
    uploaded_files: status.uploaded_files || 0,
    processed_files: status.processed_files || 0,
    current_batch: status.current_batch || 0,
    total_batches: status.total_batches || 0,
  }
}

const handleBeforeUnload = (e) => {
  if (detecting.value) {
    e.preventDefault()
    e.returnValue = '检测任务进行中，离开页面将中断进度展示'
  }
}

// 停止进度轮询
const stopProgressPolling = () => {
  if (progressPollTimer) {
    clearInterval(progressPollTimer)
    progressPollTimer = null
  }
  stopElapsedTimer()
  window.removeEventListener('beforeunload', handleBeforeUnload)
  try {
    sessionStorage.removeItem(TASK_STORAGE_KEY)
  } catch (_) { /* ignore */ }
}

// 轮询任务状态
const pollTaskStatus = async (taskId) => {
  try {
    const response = await getTaskStatus(taskId)
    if (response.code === 404) {
      stopProgressPolling()
      progressStatus.value = 'exception'
      progressText.value = response.message || '任务不存在'
      ElMessage.error(response.message || '任务已失效，请重新提交检测（大批量请勿重启后端）')
      detecting.value = false
      return
    }
    if (response.code === 200 && response.data) {
      const status = response.data
      applyTaskStatus(status)

      // 根据状态更新UI
      if (status.status === 'completed') {
        stopProgressPolling()
        progressStatus.value = 'success'
        progressText.value = '检测完成！'
        
        // 获取最终结果
        const resultResponse = await getTaskResult(taskId)
        if (resultResponse.code === 200) {
          detectionResults.value = resultResponse.data
          ElMessage.success('检测完成')
        }
        detecting.value = false
      } else if (status.status === 'failed') {
        stopProgressPolling()
        progressStatus.value = 'exception'
        progressText.value = status.message || '检测失败'
        ElMessage.error(status.message || '检测失败')
        detecting.value = false
      } else if (status.status === 'uploading' || status.status === 'processing') {
        // 继续轮询
        progressStatus.value = ''
      }
    }
  } catch (error) {
    console.error('获取任务状态失败:', error)
    // 继续轮询，不中断
  }
}

// 开始检测（分批上传）
const startDetection = async () => {
  if (!canStartDetection.value) {
    ElMessage.warning('请先选择文件或文件夹')
    return
  }
  
  detecting.value = true
  progress.value = 0
  progressText.value = '准备中...'
  progressStatus.value = ''
  detectionResults.value = null
  showDetails.value = false
  currentTaskId.value = null
  resetTaskProgress()
  stopProgressPolling()
  startElapsedTimer()
  window.addEventListener('beforeunload', handleBeforeUnload)

  try {
    // 获取要上传的文件列表（根据模式选择）
    const filesToUpload = uploadMode.value === 'upload' ? fileList.value : folderFileList.value
    
    if (filesToUpload.length === 0) {
      ElMessage.warning('请先选择要检测的文件')
      detecting.value = false
      return
    }
    
    const totalFiles = filesToUpload.length
    const batches = Math.ceil(totalFiles / BATCH_SIZE)
    let taskId = null
    taskStats.value.total_files = totalFiles
    taskPhase.value = 'uploading'

    // 分批上传
    for (let i = 0; i < batches; i++) {
      const start = i * BATCH_SIZE
      const end = Math.min(start + BATCH_SIZE, totalFiles)
      const batchFiles = filesToUpload.slice(start, end)
      
      const formData = new FormData()
      batchFiles.forEach(file => {
        const fileObj = file.raw || file
        formData.append('files', fileObj)
        
        // 如果是文件夹选择模式，传递相对路径
        if (uploadMode.value === 'folder' && fileObj.webkitRelativePath) {
          formData.append(`relative_path_${fileObj.name}`, fileObj.webkitRelativePath)
        }
      })
      
      formData.append('batch_index', i)
      formData.append('is_first_batch', i === 0 ? 'true' : 'false')
      formData.append('is_last_batch', i === batches - 1 ? 'true' : 'false')
      formData.append('total_files', totalFiles)
      formData.append('detect_ps', detectOptions.value.includes('detect_ps'))
      formData.append('detect_ela', detectOptions.value.includes('detect_ela'))
      formData.append('detect_seal', detectOptions.value.includes('detect_seal'))
      formData.append('sensitivity', sensitivityMode.value)
      formData.append('ela_mode', 'auto')
      
      if (taskId) {
        formData.append('task_id', taskId)
      }
      
      taskStats.value.uploaded_files = Math.min(i * BATCH_SIZE, totalFiles)
      progressText.value = `正在上传第 ${i + 1}/${batches} 批文件...`
      progress.value = Math.min(19, Math.round(((i + 0.5) / batches) * 20))

      const response = await uploadBatch(formData)
      
      if (response.code !== 200) {
        throw new Error(response.message || '上传失败')
      }
      
      // 保存任务ID
      if (i === 0 && response.data?.task_id) {
        taskId = response.data.task_id
        currentTaskId.value = taskId
        try {
          sessionStorage.setItem(TASK_STORAGE_KEY, taskId)
        } catch (_) { /* ignore */ }

        // 开始轮询进度
        progressPollTimer = setInterval(() => {
          pollTaskStatus(taskId)
        }, 1500)
        pollTaskStatus(taskId)
      }

      taskStats.value.uploaded_files = Math.min((i + 1) * BATCH_SIZE, totalFiles)
    }

    if (taskId) {
      taskPhase.value = 'processing'
      progressText.value = '上传完成，开始检测...'
    }
  } catch (error) {
    console.error('检测失败:', error)
    stopProgressPolling()
    progress.value = 0
    progressText.value = '检测失败'
    progressStatus.value = 'exception'
    ElMessage.error(error.message || '检测失败，请重试')
    detecting.value = false
  }
}

const getImagePreviewId = (row) => row?.original_preview_id || row?.ela_heatmap_id || ''

const revokeImageComparePreview = () => {
  if (heatmapPreviewUrl.value) {
    window.URL.revokeObjectURL(heatmapPreviewUrl.value)
    heatmapPreviewUrl.value = ''
  }
  if (originalPreviewUrl.value) {
    window.URL.revokeObjectURL(originalPreviewUrl.value)
    originalPreviewUrl.value = ''
  }
}

const previewCompare = async (row, mode = 'both') => {
  const previewId = getImagePreviewId(row)
  const heatmapId = row?.ela_heatmap_id
  const wantOriginal = mode === 'original' || mode === 'both'
  const wantEla = mode === 'ela' || mode === 'both'

  if (wantOriginal && !previewId && wantEla && !heatmapId) {
    ElMessage.warning('该文件暂无可预览图片')
    return
  }
  if (wantOriginal && !previewId && mode === 'original') {
    ElMessage.warning('该文件暂无原始图预览')
    return
  }
  if (wantEla && !heatmapId && mode === 'ela') {
    ElMessage.warning('该文件暂无 ELA 热力图')
    return
  }

  try {
    revokeImageComparePreview()
    showOriginalInDialog.value = wantOriginal
    showElaInDialog.value = wantEla

    const tasks = []
    if (wantOriginal && previewId) {
      tasks.push(
        fetchOriginalPreview(previewId)
          .then((blob) => { originalPreviewUrl.value = window.URL.createObjectURL(blob) })
          .catch(() => { originalPreviewUrl.value = '' }),
      )
    }
    if (wantEla && heatmapId) {
      tasks.push(
        fetchElaHeatmap(heatmapId)
          .then((blob) => { heatmapPreviewUrl.value = window.URL.createObjectURL(blob) })
          .catch(() => { heatmapPreviewUrl.value = '' }),
      )
    }
    await Promise.all(tasks)

    if (!originalPreviewUrl.value && !heatmapPreviewUrl.value) {
      ElMessage.error('加载图片失败')
      return
    }

    const titleMap = {
      original: '原始图片',
      ela: 'ELA 热力图',
      both: '原图 / ELA 对比',
    }
    imageCompareDialogTitle.value = `${titleMap[mode] || '图片对比'} - ${row.file_name || ''}`
    imageCompareDialogVisible.value = true
  } catch (error) {
    console.error('加载图片失败:', error)
    ElMessage.error('加载图片失败')
  }
}

onMounted(() => {
  try {
    const savedTaskId = sessionStorage.getItem(TASK_STORAGE_KEY)
    if (savedTaskId && !detecting.value) {
      ElMessage.info({
        message: '检测到未完成的检测任务记录，若页面已刷新请重新提交检测',
        duration: 5000,
      })
    }
  } catch (_) { /* ignore */ }
})

// 组件卸载时清理
onUnmounted(() => {
  stopProgressPolling()
  revokeImageComparePreview()
})

// 下载Excel报告
const downloadExcel = async () => {
  if (!detectionResults.value || !detectionResults.value.results) {
    ElMessage.warning('没有可下载的结果')
    return
  }
  
  try {
    const response = await downloadExcelReport(detectionResults.value.results)
    
    // 创建下载链接
    const blob = new Blob([response], {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    })
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `图片检测报告_${new Date().toISOString().split('T')[0]}.xlsx`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)
    
    ElMessage.success('Excel报告下载成功')
  } catch (error) {
    console.error('下载失败:', error)
    ElMessage.error('下载失败，请重试')
  }
}

// 查看详细信息
const viewDetails = () => {
  showDetails.value = !showDetails.value
}

// 格式化文件大小
const formatFileSize = (bytes) => {
  if (!bytes || bytes === 0) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i]
}

// 获取ELA标签类型
const getElaTagType = (confidence) => {
  if (confidence === 'high') return 'danger'
  if (confidence === 'medium') return 'warning'
  return 'info'
}

const getRiskLabel = (risk) => {
  const labels = { high: '高', medium: '中', low: '低', none: '无' }
  return labels[risk] || '无'
}

const getRiskTagType = (risk) => {
  if (risk === 'high') return 'danger'
  if (risk === 'medium') return 'warning'
  if (risk === 'low') return 'info'
  return 'success'
}

const getSensitivityLabel = (mode) => {
  const labels = { normal: '标准', strict: '严格', sensitive: '敏感' }
  return labels[mode] || '标准'
}

const getElaModeLabel = (mode) => {
  const labels = {
    general: '通用(拍照)',
    document: '单据(截图)',
    auto: '自动',
  }
  return labels[mode] || '通用(拍照)'
}

const getImageTypeTagType = (imageType) => {
  if (imageType === 'screenshot') return 'primary'
  if (imageType === 'photo') return 'success'
  if (imageType === 'uncertain') return 'info'
  return 'info'
}

// 进度格式化
const progressFormat = () => {
  return progressText.value
}
</script>

<style scoped lang="scss">
.photo-ps-check-container {
  padding: 20px;
  background-color: #f5f7fa;
  min-height: calc(100vh - 84px);

  .card-header {
    display: flex;
    flex-direction: column;
    gap: 8px;

    .title {
      font-size: 20px;
      font-weight: 600;
      color: #303133;
    }

    .subtitle {
      font-size: 14px;
      color: #909399;
    }

    .header-guides {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 12px;
      margin-top: 8px;
    }

    .guide-card {
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 14px 16px;
      border-radius: 10px;
      text-decoration: none;
      border: 1px solid transparent;
      transition: transform 0.15s ease, box-shadow 0.15s ease;

      &:hover {
        transform: translateY(-1px);
        box-shadow: 0 6px 16px rgba(0, 0, 0, 0.08);
      }

      .guide-icon {
        font-size: 22px;
        flex-shrink: 0;
      }

      .guide-arrow {
        margin-left: auto;
        flex-shrink: 0;
        font-size: 16px;
      }

      .guide-text {
        display: flex;
        flex-direction: column;
        gap: 4px;
        min-width: 0;

        strong {
          font-size: 15px;
          line-height: 1.3;
        }

        span {
          font-size: 12px;
          line-height: 1.4;
          opacity: 0.85;
        }
      }
    }

    .guide-card-primary {
      background: linear-gradient(135deg, #ecf5ff 0%, #d9ecff 100%);
      border-color: #79bbff;
      color: #1d4ed8;

      .guide-icon, .guide-arrow { color: #2563eb; }
    }

    .guide-card-help {
      background: linear-gradient(135deg, #fef6e6 0%, #fde9c9 100%);
      border-color: #f5c06a;
      color: #9a5b00;

      .guide-icon, .guide-arrow { color: #d97706; }
    }
  }

  .upload-tabs {
    margin-bottom: 20px;
  }

  .upload-section {
    padding: 20px 0;
  }

  .folder-section {
    padding: 20px 0;

    .folder-upload-wrapper {
      width: 100%;
      text-align: center;
      padding: 20px;
      border: 2px dashed #dcdfe6;
      border-radius: 6px;
      background-color: #fafafa;
      transition: border-color 0.3s;

      &:hover {
        border-color: #409eff;
      }

      .el-upload__tip {
        margin-top: 15px;
        color: #909399;
        font-size: 12px;
        line-height: 1.8;
      }
    }

    .folder-info {
      margin-top: 20px;

      .folder-file-list {
        margin-top: 15px;
        padding: 15px;
        background-color: #f5f7fa;
        border-radius: 4px;
        max-height: 300px;
        overflow-y: auto;

        .file-names {
          margin-top: 10px;
        }
      }
    }
  }

  .options-section {
    margin: 20px 0;
    padding: 20px;
    background-color: #fafafa;
    border-radius: 4px;

    .el-checkbox-group {
      display: flex;
      gap: 20px;
      flex-wrap: wrap;
    }

    .sensitivity-section {
      margin-top: 16px;
      display: flex;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;

      .sensitivity-label {
        font-size: 14px;
        color: #606266;
      }
    }

    .auto-mode-hint {
      margin-top: 12px;
      padding: 8px 12px;
      background: #f4f4f5;
      border-radius: 4px;
    }
  }

  .action-section {
    display: flex;
    gap: 12px;
    margin: 20px 0 40px 0;
    clear: both;
  }

  .progress-section {
    margin: 20px 0 40px 0;
    padding: 20px;
    background-color: #fafafa;
    border-radius: 4px;

    .progress-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 14px;
      flex-wrap: wrap;

      .task-id-text {
        font-family: Consolas, monospace;
        word-break: break-all;
      }
    }

    .progress-text {
      margin-top: 10px;
      text-align: center;
      color: #606266;
      font-size: 14px;
      font-weight: 500;
    }

    .progress-stats {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 12px;
      margin-top: 16px;

      .stat-item {
        background: #fff;
        border: 1px solid #ebeef5;
        border-radius: 6px;
        padding: 10px 12px;
        text-align: center;

        .label {
          display: block;
          font-size: 12px;
          color: #909399;
          margin-bottom: 4px;
        }

        .value {
          display: block;
          font-size: 15px;
          font-weight: 600;
          color: #303133;
        }
      }
    }

    .long-task-hint {
      margin-top: 14px;
    }
  }

  .results-section {
    margin-top: 40px;
    clear: both;
    padding-top: 20px;

    .stats-cards {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 16px;
      margin: 20px 0 40px 0;
      position: relative;
      z-index: 1;

      .stat-card {
        text-align: center;
        border-left: 4px solid #409EFF;
        position: relative;
        padding: 16px 12px !important;
        min-height: auto;

        &.warning {
          border-left-color: #E6A23C;
        }

        &.danger {
          border-left-color: #F56C6C;
        }

        &.success {
          border-left-color: #67C23A;
        }

        :deep(.el-card__body) {
          padding: 0;
        }

        .stat-number {
          font-size: 28px;
          font-weight: 600;
          color: #303133;
          margin-bottom: 6px;
          line-height: 1.2;
        }

        .stat-label {
          font-size: 13px;
          color: #909399;
          line-height: 1.4;
        }
      }
    }

    .result-actions {
      display: flex;
      gap: 12px;
      margin: 40px 0 20px 0;
      position: relative;
      z-index: 2;
      clear: both;
    }

    .details-table {
      margin-top: 20px;

      .table-toolbar {
        display: flex;
        align-items: center;
        gap: 12px;
        margin-bottom: 12px;
        flex-wrap: wrap;

        .toolbar-label {
          font-size: 14px;
          color: #606266;
        }

        .sensitivity-hint {
          margin-left: auto;
        }
      }
    }
  }
}

@media (max-width: 1200px) {
  .photo-ps-check-container {
    .results-section {
      .stats-cards {
        grid-template-columns: repeat(3, 1fr);
      }
    }
  }
}

@media (max-width: 768px) {
  .photo-ps-check-container {
    .card-header .header-guides {
      grid-template-columns: 1fr;
    }
    .results-section {
      .stats-cards {
        grid-template-columns: repeat(2, 1fr);
      }
    }
  }
}

.image-compare-wrap {
  display: flex;
  gap: 16px;
  align-items: stretch;
  flex-wrap: wrap;

  .compare-panel {
    flex: 1;
    min-width: 280px;
    background: #111;
    border-radius: 8px;
    padding: 12px;
    display: flex;
    flex-direction: column;
    gap: 8px;

    .compare-label {
      color: #e5e7eb;
      font-size: 13px;
      font-weight: 600;
      text-align: center;
    }

    .compare-img {
      width: 100%;
      max-height: 65vh;
      object-fit: contain;
      background: #000;
      border-radius: 4px;
    }
  }
}
</style>
