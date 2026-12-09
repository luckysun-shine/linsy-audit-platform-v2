<template>
  <div class="store-competitor-page">
    <el-card shadow="never" class="main-card">
      <template #header>
        <div class="card-header">
          <div>
            <span class="title">门店周边竞品分析</span>
            <span class="subtitle">底表驱动展示，导入门店后增量更新本地数据</span>
          </div>
          <div class="header-actions">
            <el-button :loading="baseLoading" @click="loadBaseData">刷新底表</el-button>
            <el-button @click="brandDrawerVisible = true">品牌白名单</el-button>
            <el-button
              type="success"
              :disabled="!canDownload"
              :loading="downloading"
              @click="handleDownload"
            >导出 Excel</el-button>
          </div>
        </div>
      </template>

      <el-alert type="info" :closable="false" show-icon class="hint-alert">
        <template #title>
          半径 {{ meta?.radius_m || 1000 }} 米｜默认展示底表全部门店与竞品
          <span v-if="enabledBrandText !== '无'">｜导入增量关注：{{ enabledBrandText }}</span>
          <span v-if="baseMeta?.ods_load_time">｜ODS 分区 {{ baseMeta.ods_load_time }}</span>
          <span v-if="baseMeta">｜1km 竞品明细 {{ baseMeta.ods_row_count_1km ?? baseData?.meta?.detail_count ?? '-' }} 条</span>
          <span v-if="baseMeta?.local_row_count">｜本地增量 {{ baseMeta.local_row_count }} 条</span>
          <span v-if="!meta?.amap_configured" class="warn-text">（未配置 AMAP_WEB_KEY，无法导入增量）</span>
        </template>
      </el-alert>

      <!-- 底表查看 -->
      <div v-loading="baseLoading" class="section result-section">
        <div class="block-title">1. 底表查看（ODS + 本地增量）</div>
        <div class="filter-bar">
          <el-input
            v-model="storeFilter"
            clearable
            placeholder="筛选门店名称"
            size="small"
            style="width: 200px"
          />
          <el-select
            v-model="filterCity"
            clearable
            filterable
            placeholder="城市"
            size="small"
            style="width: 140px"
          >
            <el-option v-for="c in cityOptions" :key="c" :label="c" :value="c" />
          </el-select>
          <el-select
            v-model="selectedBrandCodes"
            multiple
            filterable
            collapse-tags
            collapse-tags-tooltip
            clearable
            placeholder="品牌多选（留空显示全部）"
            size="small"
            style="min-width: 260px"
          >
            <el-option
              v-for="b in brandFilterOptions"
              :key="b.brand_code"
              :label="b.brand_name"
              :value="b.brand_code"
            />
          </el-select>
          <el-radio-group v-model="competitorFilter" size="small">
            <el-radio-button label="all">全部</el-radio-button>
            <el-radio-button label="has">有竞品</el-radio-button>
            <el-radio-button label="none">无竞品</el-radio-button>
          </el-radio-group>
          <el-button type="primary" size="small" :loading="baseLoading" @click="applyFilters">查询</el-button>
          <el-tag v-if="baseData" type="info">门店 {{ filteredStores.length }} 家</el-tag>
        </div>

        <div v-if="baseData" class="result-layout">
          <div class="store-sidebar">
            <div class="store-list">
              <div
                v-for="s in filteredStores"
                :key="s.store_key"
                class="store-item"
                :class="{ active: s.store_key === selectedStoreKey }"
                @click="selectStore(s)"
              >
                <div class="store-name">{{ s.store_name }}</div>
                <div class="store-meta">
                  <span>{{ s.city_display || s.city || '-' }}</span>
                  <el-tag size="small" :type="(s.summary?.total_count || 0) > 0 ? 'danger' : 'info'">
                    {{ s.summary?.total_count || 0 }} 家
                  </el-tag>
                </div>
              </div>
              <el-empty v-if="!filteredStores.length" description="无匹配门店" :image-size="60" />
            </div>
          </div>

          <div class="map-panel">
            <div ref="mapContainer" class="map-container">
              <div v-if="!amapReady && !mapError" class="map-placeholder">地图加载中…</div>
              <div v-if="mapError" class="map-placeholder">
                {{ mapError }}
                <div v-if="selectedStoreDetail" class="map-fallback">
                  当前门店：{{ selectedStoreDetail.store_name }}
                  （{{ selectedStoreDetail.longitude }}, {{ selectedStoreDetail.latitude }}）
                  · 竞品 {{ selectedStoreDetail.pois?.length || 0 }} 家
                </div>
              </div>
            </div>
            <div v-if="selectedStoreDetail" class="poi-mini">
              <div class="poi-title">周边竞品（1km）</div>
              <el-table :data="filteredPois" size="small" max-height="180" border>
                <el-table-column prop="brand_name" label="品牌" width="80" />
                <el-table-column prop="name" label="名称" min-width="140" show-overflow-tooltip />
                <el-table-column prop="distance_m" label="距离(m)" width="90" />
                <el-table-column prop="city_display" label="城市" min-width="100" show-overflow-tooltip />
                <el-table-column prop="data_source" label="来源" width="90" />
              </el-table>
            </div>
          </div>
        </div>

        <el-tabs v-if="baseData" v-model="reportTab" class="report-tabs">
          <el-tab-pane label="汇总" name="summary">
            <el-table :data="summaryRows" border size="small" max-height="360" stripe highlight-current-row>
              <el-table-column prop="store_code" label="编码" width="100" show-overflow-tooltip />
              <el-table-column prop="store_name" label="门店" min-width="140" show-overflow-tooltip />
              <el-table-column label="城市" min-width="140" show-overflow-tooltip>
                <template #default="{ row }">
                  {{ row.city_display || row.city || '-' }}
                </template>
              </el-table-column>
              <el-table-column
                v-for="b in brandsSnapshot"
                :key="b.brand_code"
                :label="`${b.brand_name}数量`"
                width="100"
                align="center"
              >
                <template #default="{ row }">
                  {{ row.summary?.brand_counts?.[b.brand_code] || 0 }}
                </template>
              </el-table-column>
              <el-table-column label="合计" width="80" align="center">
                <template #default="{ row }">{{ row.summary?.total_count || 0 }}</template>
              </el-table-column>
              <el-table-column label="最近距离(m)" width="110" align="center">
                <template #default="{ row }">
                  {{ row.summary?.nearest_distance_m ?? '-' }}
                </template>
              </el-table-column>
              <el-table-column label="最近竞品" min-width="140" show-overflow-tooltip>
                <template #default="{ row }">
                  {{ row.summary?.nearest_name || '-' }}
                </template>
              </el-table-column>
            </el-table>
          </el-tab-pane>
          <el-tab-pane label="明细（当前门店）" name="detail">
            <el-table :data="detailRows" border size="small" max-height="360" stripe>
              <el-table-column prop="store_name" label="门店" min-width="120" show-overflow-tooltip />
              <el-table-column prop="city" label="城市" min-width="140" show-overflow-tooltip />
              <el-table-column prop="brand_name" label="品牌" width="90" />
              <el-table-column prop="name" label="竞品名称" min-width="160" show-overflow-tooltip />
              <el-table-column prop="distance_m" label="距离(m)" width="90" />
              <el-table-column prop="address" label="地址" min-width="180" show-overflow-tooltip />
            </el-table>
            <div v-if="!detailRows.length" class="empty-detail">请从左侧选择门店查看竞品明细；全量明细请导出 Excel。</div>
          </el-tab-pane>
        </el-tabs>
        <el-empty v-else-if="!baseLoading" description="暂无底表数据" />
      </div>

      <!-- 导入增量 -->
      <div class="section">
        <div class="block-title">2. 导入门店并增量更新</div>
        <el-form label-width="110px" class="section-form" inline>
          <el-form-item label="表头所在行">
            <el-input-number v-model="headerRow" :min="0" :max="50" controls-position="right" />
          </el-form-item>
          <el-form-item label="强制刷新缓存">
            <el-switch v-model="forceRefresh" />
          </el-form-item>
        </el-form>

        <el-upload
          ref="uploadRef"
          drag
          :limit="1"
          :auto-upload="false"
          accept=".xlsx,.csv"
          :on-change="onFileChange"
          :on-remove="onFileRemove"
          :file-list="uploadList"
          :disabled="taskRunning"
        >
          <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
          <div class="el-upload__text">拖拽或点击上传门店 Excel / CSV（高德增量查询后写入本地表）</div>
        </el-upload>

        <div v-if="inspectResult" class="mapping-block">
          <el-form label-width="100px" class="mapping-form">
            <el-form-item v-if="sheetOptions.length > 1" label="工作表">
              <el-select v-model="selectedSheet" style="width: 220px" @change="onSheetChange">
                <el-option v-for="s in sheetOptions" :key="s" :label="s" :value="s" />
              </el-select>
            </el-form-item>
            <el-form-item label="门店名称" required>
              <el-select v-model="mapping.store_name" filterable style="width: 220px">
                <el-option v-for="c in currentColumns" :key="c" :label="c" :value="c" />
              </el-select>
            </el-form-item>
            <el-form-item label="经度" required>
              <el-select v-model="mapping.longitude" filterable style="width: 220px">
                <el-option v-for="c in currentColumns" :key="c" :label="c" :value="c" />
              </el-select>
            </el-form-item>
            <el-form-item label="纬度" required>
              <el-select v-model="mapping.latitude" filterable style="width: 220px">
                <el-option v-for="c in currentColumns" :key="c" :label="c" :value="c" />
              </el-select>
            </el-form-item>
            <el-form-item label="门店编码">
              <el-select v-model="mapping.store_code" clearable filterable style="width: 220px">
                <el-option v-for="c in currentColumns" :key="c" :label="c" :value="c" />
              </el-select>
            </el-form-item>
            <el-form-item label="城市">
              <el-select v-model="mapping.city" clearable filterable style="width: 220px">
                <el-option v-for="c in currentColumns" :key="c" :label="c" :value="c" />
              </el-select>
            </el-form-item>
          </el-form>

          <div class="action-row">
            <el-button :loading="previewing" :disabled="!canPreview" @click="handlePreview">预检</el-button>
            <el-button
              type="primary"
              :loading="analyzing"
              :disabled="!canAnalyze"
              @click="handleAnalyze"
            >导入并更新</el-button>
          </div>
        </div>

        <div v-if="previewResult" class="preview-panel">
          <el-tag type="info">总行 {{ previewResult.total_rows }}</el-tag>
          <el-tag type="success">合法门店 {{ previewResult.valid_stores }}</el-tag>
          <el-tag type="warning">非法 {{ previewResult.invalid_rows }}</el-tag>
          <el-tag v-if="previewResult.new_store_count != null">新增 {{ previewResult.new_store_count }}</el-tag>
          <el-tag v-if="previewResult.update_store_count != null">更新 {{ previewResult.update_store_count }}</el-tag>
          <el-tag>启用品牌 {{ previewResult.brand_count }}</el-tag>
          <el-tag type="danger">预计 API {{ previewResult.estimated_api_calls }}</el-tag>
        </div>
      </div>

      <!-- 进度 -->
      <div v-if="taskRunning || progressInfo.percent" class="section">
        <div class="block-title">3. 增量更新进度</div>
        <el-progress
          :percentage="Number(progressInfo.percent || 0)"
          :status="taskFailed ? 'exception' : (taskCompleted ? 'success' : undefined)"
        />
        <div class="progress-text">
          {{ progressInfo.phase_label || '' }}
          {{ progressInfo.message || '' }}
          <span v-if="progressInfo.stores_total">
            （{{ progressInfo.stores_done || 0 }}/{{ progressInfo.stores_total }}）
          </span>
        </div>
      </div>
    </el-card>

    <BrandWhitelistDrawer
      v-model="brandDrawerVisible"
      :analyzing="taskRunning"
      @changed="onBrandChanged"
    />
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { UploadFilled } from '@element-plus/icons-vue'
import BrandWhitelistDrawer from './components/BrandWhitelistDrawer.vue'
import {
  getStoreCompetitorMeta,
  getBaseData,
  getBaseStoreDetail,
  downloadBaseDataReport,
  inspectStoreFile,
  previewStoreAnalyze,
  startStoreAnalyze,
  getStoreAnalyzeStatus,
  saveTaskId,
  loadTaskId
} from '@/api/store-competitor'

const AMAP_JS_KEY = process.env.VUE_APP_AMAP_JS_KEY || ''
const AMAP_SECURITY_CODE = process.env.VUE_APP_AMAP_SECURITY_CODE || ''

const meta = ref(null)
const baseMeta = computed(() => meta.value?.base_data || baseData.value?.meta || null)
const brandDrawerVisible = ref(false)
const baseLoading = ref(false)
const baseData = ref(null)
/** 全量底表（不含品牌/城市筛选），用于本地多选即时筛选 */
const rawStores = ref([])
const allBrands = ref([])
const filterCity = ref('')
const selectedBrandCodes = ref([])
/** 点击「查询」后生效的筛选条件 */
const appliedFilter = ref({
  city: '',
  brandCodes: [],
  competitor: 'all',
  keyword: ''
})
const headerRow = ref(0)
const forceRefresh = ref(false)
const rawFile = ref(null)
const uploadList = ref([])
const inspectResult = ref(null)
const selectedSheet = ref('')
const mapping = ref({
  store_name: '',
  longitude: '',
  latitude: '',
  store_code: '',
  city: ''
})
const previewResult = ref(null)
const previewing = ref(false)
const analyzing = ref(false)
const taskRunning = ref(false)
const taskCompleted = ref(false)
const taskFailed = ref(false)
const taskId = ref('')
const progressInfo = ref({})
const selectedStoreKey = ref('')
const selectedStoreDetail = ref(null)
const storeFilter = ref('')
const competitorFilter = ref('all')
const reportTab = ref('summary')
const downloading = ref(false)
const detailCache = ref({})

const mapContainer = ref(null)
const amapReady = ref(false)
const mapError = ref('')
let mapInstance = null
let mapCircle = null
let mapMarkers = []
let pollTimer = null
let AMapRef = null

const enabledBrandText = computed(() => {
  const list = meta.value?.enabled_brands || []
  if (!list.length) return '无'
  return list.map((b) => b.brand_name).join('、')
})

const sheetOptions = computed(() => (inspectResult.value?.sheets || []).map((s) => s.name))

const currentSheet = computed(() => {
  const sheets = inspectResult.value?.sheets || []
  return sheets.find((s) => s.name === selectedSheet.value) || sheets[0] || null
})

const currentColumns = computed(() => currentSheet.value?.columns || [])

const canPreview = computed(() =>
  !!rawFile.value &&
  !!mapping.value.store_name &&
  !!mapping.value.longitude &&
  !!mapping.value.latitude &&
  !taskRunning.value
)

const canAnalyze = computed(() => canPreview.value && !!meta.value?.amap_configured)

const canDownload = computed(() => !!(filteredStores.value?.length))

const brandsSnapshot = computed(() => {
  const codes = appliedFilter.value.brandCodes || []
  if (codes.length) {
    const set = new Set(codes)
    return (allBrands.value || []).filter((b) => set.has(b.brand_code))
  }
  return allBrands.value || baseData.value?.brands_snapshot || []
})

/** 品牌筛选选项始终用全量品牌，避免多选后选项被收窄 */
const brandFilterOptions = computed(() => allBrands.value || meta.value?.enabled_brands || [])

const cityOptions = computed(() => {
  const set = new Set()
  for (const s of rawStores.value || []) {
    const city = s.city || ''
    if (city) set.add(city)
  }
  return Array.from(set).sort()
})

function reshapeStoreForBrands(store, brandCodes) {
  if (!brandCodes?.length) return store
  const counts = {}
  let total = 0
  let nearestDistance = null
  let nearestName = ''
  let nearestBrand = ''
  let nearestBrandCode = ''
  const codeSet = new Set(brandCodes)
  for (const code of brandCodes) {
    const c = store.summary?.brand_counts?.[code] || 0
    counts[code] = c
    total += c
  }
  // 最近竞品需在明细里重算时由详情接口/缓存处理；汇总侧用原 nearest 仅当品牌命中
  if (store.summary?.nearest_brand_code && codeSet.has(store.summary.nearest_brand_code)) {
    nearestDistance = store.summary.nearest_distance_m
    nearestName = store.summary.nearest_name
    nearestBrand = store.summary.nearest_brand
    nearestBrandCode = store.summary.nearest_brand_code
  }
  return {
    ...store,
    summary: {
      ...store.summary,
      brand_counts: counts,
      total_count: total,
      nearest_distance_m: nearestDistance,
      nearest_name: nearestName,
      nearest_brand: nearestBrand,
      nearest_brand_code: nearestBrandCode
    }
  }
}

const filteredStores = computed(() => {
  const { city, brandCodes, competitor, keyword } = appliedFilter.value
  let list = rawStores.value || []
  if (city) {
    list = list.filter((s) =>
      (s.city || '') === city ||
      (s.city_display || '').includes(city)
    )
  }
  if (keyword) {
    list = list.filter((s) =>
      (s.store_name || '').includes(keyword) ||
      (s.store_code || '').includes(keyword)
    )
  }
  if (brandCodes?.length) {
    list = list
      .map((s) => reshapeStoreForBrands(s, brandCodes))
      .filter((s) => (s.summary?.total_count || 0) > 0)
  }
  if (competitor === 'has') {
    list = list.filter((s) => (s.summary?.total_count || 0) > 0)
  } else if (competitor === 'none') {
    list = list.filter((s) => (s.summary?.total_count || 0) === 0)
  }
  return list
})

const summaryRows = computed(() => filteredStores.value)

const filteredPois = computed(() => {
  const pois = selectedStoreDetail.value?.pois || []
  const brandSet = new Set(appliedFilter.value.brandCodes || [])
  if (!brandSet.size) return pois
  return pois.filter((p) => brandSet.has(p.brand_code))
})

const detailRows = computed(() => {
  const rows = []
  const detail = selectedStoreDetail.value
  if (!detail?.pois?.length) return rows
  const brandSet = new Set(appliedFilter.value.brandCodes || [])
  for (const p of detail.pois) {
    if (brandSet.size && !brandSet.has(p.brand_code)) continue
    rows.push({
      store_name: detail.store_name,
      city: detail.city_display || detail.city || p.city_display || p.city || '-',
      brand_name: p.brand_name,
      name: p.name,
      distance_m: p.distance_m,
      address: p.address
    })
  }
  return rows
})

function applyFilters() {
  appliedFilter.value = {
    city: filterCity.value || '',
    brandCodes: [...(selectedBrandCodes.value || [])],
    competitor: competitorFilter.value || 'all',
    keyword: (storeFilter.value || '').trim()
  }
  const list = filteredStores.value
  if (!list.length) {
    selectedStoreKey.value = ''
    selectedStoreDetail.value = null
    return
  }
  const still = list.find((s) => s.store_key === selectedStoreKey.value)
  if (still) {
    selectStore(still)
  } else {
    selectStore(list[0])
  }
}

async function refreshMeta() {
  try {
    meta.value = await getStoreCompetitorMeta()
  } catch (e) {
    console.warn(e)
  }
}

async function loadBaseData() {
  baseLoading.value = true
  try {
    // 一次拉取全量，筛选在前端本地完成，避免每次多选都打接口
    const data = await getBaseData({})
    baseData.value = data
    rawStores.value = data.stores || []
    allBrands.value = data.brands_snapshot || []
    detailCache.value = {}
    applyFilters()
  } catch (e) {
    ElMessage.error(e.message || '加载底表失败')
  } finally {
    baseLoading.value = false
  }
}

async function onBrandChanged() {
  await refreshMeta()
  await loadBaseData()
}

function applySuggestedMapping() {
  const suggested = currentSheet.value?.suggestedColumns || {}
  mapping.value = {
    store_name: suggested.store_name || mapping.value.store_name || '',
    longitude: suggested.longitude || mapping.value.longitude || '',
    latitude: suggested.latitude || mapping.value.latitude || '',
    store_code: suggested.store_code || '',
    city: suggested.city || ''
  }
}

function onSheetChange() {
  applySuggestedMapping()
  previewResult.value = null
}

async function onFileChange(file) {
  rawFile.value = file.raw
  uploadList.value = [file]
  inspectResult.value = null
  previewResult.value = null
  try {
    const data = await inspectStoreFile(file.raw, headerRow.value)
    inspectResult.value = data
    selectedSheet.value = data.sheets?.[0]?.name || ''
    applySuggestedMapping()
  } catch (e) {
    ElMessage.error(e.message || '解析失败')
  }
}

function onFileRemove() {
  rawFile.value = null
  uploadList.value = []
  inspectResult.value = null
  previewResult.value = null
}

async function handlePreview() {
  if (!rawFile.value) return
  previewing.value = true
  try {
    previewResult.value = await previewStoreAnalyze(rawFile.value, {
      headerRow: headerRow.value,
      sheetName: selectedSheet.value,
      mapping: mapping.value
    })
    ElMessage.success('预检完成')
  } catch (e) {
    ElMessage.error(e.message || '预检失败')
  } finally {
    previewing.value = false
  }
}

async function handleAnalyze() {
  if (!rawFile.value) return
  analyzing.value = true
  taskRunning.value = true
  taskCompleted.value = false
  taskFailed.value = false
  selectedStoreDetail.value = null
  progressInfo.value = { percent: 1, message: '启动中…', phase_label: '启动' }
  try {
    const data = await startStoreAnalyze(rawFile.value, {
      headerRow: headerRow.value,
      sheetName: selectedSheet.value,
      mapping: mapping.value,
      forceRefresh: forceRefresh.value
    })
    taskId.value = data.task_id
    saveTaskId(data.task_id)
    previewResult.value = data.preview || previewResult.value
    startPolling()
  } catch (e) {
    taskRunning.value = false
    taskFailed.value = true
    ElMessage.error(e.message || '启动失败')
  } finally {
    analyzing.value = false
  }
}

function startPolling() {
  stopPolling()
  pollTimer = setInterval(async () => {
    if (!taskId.value) return
    try {
      const st = await getStoreAnalyzeStatus(taskId.value)
      progressInfo.value = st.progress || {}
      if (st.status === 'completed' || st.status === 'partial') {
        stopPolling()
        taskRunning.value = false
        taskCompleted.value = true
        await loadBaseData()
        if (st.status === 'partial') {
          ElMessage.warning(st.error || '部分完成，底表已刷新')
        } else {
          ElMessage.success('增量更新完成，底表已刷新')
        }
      } else if (st.status === 'failed') {
        stopPolling()
        taskRunning.value = false
        taskFailed.value = true
        ElMessage.error(st.error || '分析失败')
      }
    } catch (e) {
      console.warn(e)
    }
  }, 1500)
}

function stopPolling() {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

async function selectStore(store) {
  selectedStoreKey.value = store.store_key
  const cacheKey = store.store_key
  if (detailCache.value[cacheKey]) {
    selectedStoreDetail.value = detailCache.value[cacheKey]
    await nextTick()
    renderMap()
    return
  }
  try {
    const data = await getBaseStoreDetail(store.store_key, {
      shop_name: store.store_name || ''
    })
    selectedStoreDetail.value = data.store
    detailCache.value[cacheKey] = data.store
    await nextTick()
    renderMap()
  } catch (e) {
    ElMessage.error(e.message || '加载门店详情失败')
  }
}

function buildExportParams() {
  const params = {}
  const { city, brandCodes, competitor, keyword } = appliedFilter.value
  if (city) params.city = city
  if (keyword) params.shop_keyword = keyword
  if (brandCodes?.length) params.brand_codes = brandCodes.join(',')
  if (competitor === 'has') params.has_competitor = '1'
  else if (competitor === 'none') params.has_competitor = '0'
  return params
}

async function handleDownload() {
  downloading.value = true
  try {
    const { blob, filename } = await downloadBaseDataReport(buildExportParams())
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    a.click()
    URL.revokeObjectURL(url)
  } catch (e) {
    ElMessage.error(e.message || '下载失败')
  } finally {
    downloading.value = false
  }
}

function loadAmapScript() {
  return new Promise((resolve, reject) => {
    if (window.AMap) {
      resolve(window.AMap)
      return
    }
    if (!AMAP_JS_KEY) {
      reject(new Error('未配置 VUE_APP_AMAP_JS_KEY，地图不可用（表格与导出仍可用）'))
      return
    }
    const existing = document.getElementById('amap-jsapi')
    if (existing) {
      existing.addEventListener('load', () => resolve(window.AMap))
      existing.addEventListener('error', () => reject(new Error('高德 JS API 加载失败')))
      return
    }
    window._AMapSecurityConfig = window._AMapSecurityConfig || {}
    // 2021-12-02 之后申请的 JS Key 需配合安全密钥，见高德文档：
    // https://lbs.amap.com/api/javascript-api-v2/guide/abc/jscode
    if (AMAP_SECURITY_CODE) {
      window._AMapSecurityConfig.securityJsCode = AMAP_SECURITY_CODE
    }
    const script = document.createElement('script')
    script.id = 'amap-jsapi'
    script.src = `https://webapi.amap.com/maps?v=2.0&key=${AMAP_JS_KEY}`
    script.onload = () => resolve(window.AMap)
    script.onerror = () => reject(new Error('高德 JS API 加载失败'))
    document.head.appendChild(script)
  })
}

async function ensureMap() {
  if (AMapRef) {
    amapReady.value = true
    return AMapRef
  }
  try {
    AMapRef = await loadAmapScript()
    amapReady.value = true
    mapError.value = ''
    return AMapRef
  } catch (e) {
    mapError.value = e.message || '地图不可用'
    amapReady.value = false
    return null
  }
}

function clearMapOverlays() {
  if (mapCircle) {
    mapCircle.setMap(null)
    mapCircle = null
  }
  mapMarkers.forEach((m) => m.setMap && m.setMap(null))
  mapMarkers = []
}

async function renderMap() {
  const store = selectedStoreDetail.value
  if (!store) return
  const AMap = await ensureMap()
  if (!AMap || !mapContainer.value) return

  const center = [store.longitude, store.latitude]
  if (!mapInstance) {
    mapInstance = new AMap.Map(mapContainer.value, {
      zoom: 15,
      center,
      viewMode: '2D'
    })
  } else {
    mapInstance.setZoomAndCenter(15, center)
  }

  clearMapOverlays()

  const storeMarker = new AMap.Marker({
    position: center,
    title: store.store_name,
    label: { content: store.store_name, direction: 'top' }
  })
  storeMarker.setMap(mapInstance)
  mapMarkers.push(storeMarker)

  const radius = baseData.value?.radius_m || meta.value?.radius_m || 1000
  mapCircle = new AMap.Circle({
    center,
    radius,
    strokeColor: '#DC2626',
    strokeWeight: 2,
    strokeOpacity: 0.8,
    fillColor: '#FCA5A5',
    fillOpacity: 0.15
  })
  mapCircle.setMap(mapInstance)

  const colorMap = {}
  for (const b of brandsSnapshot.value) {
    colorMap[b.brand_code] = b.color || '#2563EB'
  }

  for (const poi of filteredPois.value || []) {
    const loc = String(poi.location || '').split(',')
    if (loc.length < 2) continue
    const lng = parseFloat(loc[0])
    const lat = parseFloat(loc[1])
    if (Number.isNaN(lng) || Number.isNaN(lat)) continue
    const color = colorMap[poi.brand_code] || '#2563EB'
    const marker = new AMap.Marker({
      position: [lng, lat],
      title: poi.name,
      content: `<div style="width:12px;height:12px;border-radius:50%;background:${color};border:2px solid #fff;box-shadow:0 0 2px rgba(0,0,0,.4)"></div>`
    })
    marker.on('click', () => {
      const info = new AMap.InfoWindow({
        content: `<div style="padding:6px 8px;min-width:160px">
          <div><b>${poi.name}</b></div>
          <div>${poi.brand_name} · ${poi.distance_m ?? '-'} m</div>
          <div style="color:#666;font-size:12px">${poi.address || ''}</div>
        </div>`
      })
      info.open(mapInstance, [lng, lat])
    })
    marker.setMap(mapInstance)
    mapMarkers.push(marker)
  }

  try {
    mapInstance.setFitView([mapCircle, ...mapMarkers], false, [40, 40, 40, 40])
  } catch (_) {
    /* ignore */
  }
}

watch(filteredPois, () => {
  if (selectedStoreDetail.value) renderMap()
})

onMounted(async () => {
  await refreshMeta()
  await loadBaseData()
  ensureMap().catch(() => {})
  const saved = loadTaskId()
  if (saved) {
    taskId.value = saved
    try {
      const st = await getStoreAnalyzeStatus(saved)
      if (st.status === 'processing') {
        taskRunning.value = true
        progressInfo.value = st.progress || {}
        startPolling()
      } else if (st.status === 'completed' || st.status === 'partial') {
        taskCompleted.value = true
        progressInfo.value = st.progress || { percent: 100 }
      }
    } catch (_) {
      saveTaskId('')
    }
  }
})

onUnmounted(() => {
  stopPolling()
  clearMapOverlays()
  if (mapInstance) {
    mapInstance.destroy()
    mapInstance = null
  }
})
</script>

<style scoped>
.store-competitor-page {
  padding: 16px;
}
.main-card {
  border-radius: 8px;
}
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}
.title {
  font-size: 18px;
  font-weight: 600;
  margin-right: 12px;
}
.subtitle {
  color: #6b7280;
  font-size: 13px;
}
.header-actions {
  display: flex;
  gap: 8px;
}
.hint-alert {
  margin-bottom: 16px;
}
.warn-text {
  color: #dc2626;
  margin-left: 8px;
}
.section {
  margin-bottom: 20px;
}
.block-title {
  font-weight: 600;
  margin-bottom: 10px;
  color: #111827;
}
.section-form {
  margin-bottom: 8px;
}
.mapping-block {
  margin-top: 12px;
}
.mapping-form {
  display: flex;
  flex-wrap: wrap;
  gap: 0 8px;
}
.action-row {
  margin-top: 8px;
  display: flex;
  gap: 8px;
}
.preview-panel {
  margin-top: 12px;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.progress-text {
  margin-top: 8px;
  color: #4b5563;
  font-size: 13px;
}
.result-layout {
  display: grid;
  grid-template-columns: 280px 1fr;
  gap: 12px;
  min-height: 420px;
}
.store-sidebar {
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 10px;
  display: flex;
  flex-direction: column;
  max-height: 520px;
}
.filter-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin-bottom: 12px;
}
.store-list {
  overflow: auto;
  flex: 1;
}
.store-item {
  padding: 8px 10px;
  border-radius: 6px;
  cursor: pointer;
  margin-bottom: 4px;
}
.store-item:hover {
  background: #f3f4f6;
}
.store-item.active {
  background: #eff6ff;
  border: 1px solid #bfdbfe;
}
.store-name {
  font-weight: 500;
  font-size: 13px;
}
.store-meta {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 4px;
  color: #6b7280;
  font-size: 12px;
}
.map-panel {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.map-container {
  height: 320px;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  position: relative;
  overflow: hidden;
  background: #f9fafb;
}
.map-placeholder {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: #6b7280;
  padding: 16px;
  text-align: center;
  z-index: 2;
  background: #f9fafb;
}
.map-fallback {
  margin-top: 8px;
  font-size: 12px;
}
.poi-mini .poi-title {
  font-size: 13px;
  font-weight: 600;
  margin-bottom: 6px;
}
.report-tabs {
  margin-top: 16px;
}
.empty-detail {
  margin-top: 8px;
  color: #6b7280;
  font-size: 13px;
}
@media (max-width: 960px) {
  .result-layout {
    grid-template-columns: 1fr;
  }
}
</style>
