<template>
  <div class="report-detail-container">
    <div class="header-container">
      <el-button type="text" @click="handleBack">
        <el-icon><ArrowLeft /></el-icon>
      </el-button>
      <h2 class="page-title">全员差旅监管台账</h2>
      <div v-if="batchMeta.batchId || batchMeta.etlTime" class="batch-meta">
        数据批次 {{ batchMeta.batchId || '-' }}
        <span v-if="batchMeta.etlTime"> · {{ batchMeta.etlTime }}</span>
      </div>
    </div>

    <el-card class="filter-card" :class="{ 'is-collapsed': isCollapsed }">
      <template #header>
        <div class="card-header">
          <span>筛选条件</span>
          <el-button type="text" @click="isCollapsed = !isCollapsed">
            {{ isCollapsed ? '展开' : '收起' }}
          </el-button>
        </div>
      </template>
      <el-form :model="filterForm" label-width="100px" class="filter-form">
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="出差日期">
              <el-date-picker
                v-model="filterForm.dateRange"
                type="daterange"
                range-separator="至"
                start-placeholder="开始日期"
                end-placeholder="结束日期"
                value-format="YYYY-MM-DD"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="申请单号">
              <el-input v-model="filterForm.applyNo" placeholder="申请单号" clearable />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="申请人">
              <el-input v-model="filterForm.applicant" placeholder="姓名或工号" clearable />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="一级部门">
              <el-input v-model="filterForm.deptName" placeholder="一级部门" clearable />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="申请状态">
              <el-input v-model="filterForm.applyStatus" placeholder="如：审核通过" clearable />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="合规类型">
              <el-select v-model="filterForm.complianceType" placeholder="全部" clearable style="width: 100%">
                <el-option label="有异常" value="any" />
                <el-option label="合住异常" value="share" />
                <el-option label="其他异常" value="other" />
                <el-option label="履职异常" value="duty" />
                <el-option label="无异常" value="none" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="规则码">
              <el-select v-model="filterForm.ruleCode" placeholder="全部" clearable filterable style="width: 100%">
                <el-option v-for="item in ruleOptions" :key="item.value" :label="item.label" :value="item.value" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="风险等级">
              <el-select v-model="filterForm.riskLevel" placeholder="全部" clearable style="width: 100%">
                <el-option label="高" value="高" />
                <el-option label="中" value="中" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item>
          <el-button @click="handleReset">重置</el-button>
          <el-button type="primary" :loading="queryLoading" @click="handleQuery">查询</el-button>
          <el-button type="success" plain @click="handleOpenAnalysis">查看监管看板</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card class="preview-card">
      <template #header>
        <div class="card-header">
          <span>
            数据预览
            <span v-if="hasData && hasMore" class="total-tip">（结果超过预览上限，预览前 {{ previewData.length }} 条）</span>
            <span v-else-if="total > 0" class="total-tip">（共 {{ total }} 条，预览前 {{ previewData.length }} 条）</span>
          </span>
          <el-dropdown @command="handleDownload">
            <el-button type="primary" link :disabled="!hasData || downloadLoading">
              {{ downloadLoading ? '导出中...' : '下载数据' }}
            </el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="excel">Excel</el-dropdown-item>
                <el-dropdown-item command="csv">CSV</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </template>
      <div v-if="!hasData" class="preview-tip">
        建议先选择出差日期后查询；也可直接打开监管看板查看合住与履职异常。
      </div>
      <el-table v-else v-loading="queryLoading" :data="previewData" border stripe max-height="560">
        <el-table-column prop="applyNo" label="申请单号" width="150" fixed="left" />
        <el-table-column prop="applicantName" label="申请人" width="90" fixed="left" />
        <el-table-column prop="deptName" label="一级部门" min-width="140" show-overflow-tooltip />
        <el-table-column prop="startTime" label="开始时间" width="160" />
        <el-table-column prop="endTime" label="结束时间" width="160" />
        <el-table-column prop="destList" label="目的地" min-width="140" show-overflow-tooltip />
        <el-table-column prop="memberCnt" label="成员数" width="80" />
        <el-table-column label="机/火/酒" width="100">
          <template #default="{ row }">
            {{ row.linkedAirCnt || 0 }}/{{ row.linkedTrainCnt || 0 }}/{{ row.linkedHotelCnt || 0 }}
          </template>
        </el-table-column>
        <el-table-column prop="complianceSummary" label="合规摘要" min-width="220" show-overflow-tooltip />
        <el-table-column prop="maxRisk" label="最高风险" width="90">
          <template #default="{ row }">
            <el-tag v-if="row.maxRisk === '高'" type="danger" size="small">高</el-tag>
            <el-tag v-else-if="row.maxRisk === '中'" type="warning" size="small">中</el-tag>
            <span v-else>-</span>
          </template>
        </el-table-column>
        <el-table-column prop="hasTravelReport" label="报备" width="70" />
        <el-table-column label="操作" width="90" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link @click="openTripDetail(row)">详情</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <TravelTripDetailDrawer
      v-model="drawerVisible"
      :loading="detailLoading"
      :detail="tripDetail"
    />
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowLeft } from '@element-plus/icons-vue'
import {
  exportTravelComplianceLedger,
  getTravelComplianceReportDetail,
  getTravelComplianceTripDetail
} from '@/api/travelCompliance'
import TravelTripDetailDrawer from './components/TravelTripDetailDrawer.vue'

const router = useRouter()
const route = useRoute()
const REPORT_ID = 'travel-compliance'
const isOk = (code) => code === 'OK' || code === 200

const ruleOptions = [
  { value: 'A', label: 'A 合住超订' },
  { value: 'B', label: 'B 互证超订' },
  { value: 'C', label: 'C 同城分住' },
  { value: 'D1', label: 'D1 重复预定' },
  { value: 'D7', label: 'D7 异常挂单' },
  { value: 'D7X', label: 'D7X 无申请挂单' },
  { value: 'D8', label: 'D8 电竞酒店' },
  { value: 'F1', label: 'F1 出发履职' },
  { value: 'F2', label: 'F2 返程履职' },
  { value: 'F3', label: 'F3 用车场所' },
  { value: 'F4', label: 'F4 用车时段' },
  { value: 'F5', label: 'F5 酒店偏好' },
  { value: 'F6', label: 'F6 用车轨迹' }
]

const defaultDateRange = () => {
  const end = new Date()
  const start = new Date()
  start.setDate(end.getDate() - 30)
  const fmt = (d) => d.toISOString().slice(0, 10)
  return [fmt(start), fmt(end)]
}

const isCollapsed = ref(false)
const hasData = ref(false)
const queryLoading = ref(false)
const downloadLoading = ref(false)
const previewData = ref([])
const total = ref(0)
const hasMore = ref(false)
const batchMeta = reactive({ batchId: '', etlTime: '' })

const drawerVisible = ref(false)
const detailLoading = ref(false)
const tripDetail = ref(null)

const filterForm = reactive({
  dateRange: defaultDateRange(),
  applyNo: '',
  applicant: '',
  deptName: '',
  applyStatus: '',
  complianceType: '',
  ruleCode: '',
  riskLevel: ''
})

const applyQueryToForm = () => {
  const q = route.query || {}
  if (q.dateStart || q.dateEnd) {
    filterForm.dateRange = [q.dateStart || '', q.dateEnd || '']
  } else if (q.applyNo) {
    filterForm.dateRange = []
  }
  if (q.applyNo) filterForm.applyNo = String(q.applyNo)
  if (q.applicant) filterForm.applicant = String(q.applicant)
  if (q.deptName) filterForm.deptName = String(q.deptName)
  if (q.applyStatus) filterForm.applyStatus = String(q.applyStatus)
  if (q.complianceType) filterForm.complianceType = String(q.complianceType)
  if (q.ruleCode) filterForm.ruleCode = String(q.ruleCode)
  if (q.riskLevel) filterForm.riskLevel = String(q.riskLevel)
}

const buildQueryParams = () => {
  const params = {
    reportId: REPORT_ID,
    applyNo: filterForm.applyNo,
    applicant: filterForm.applicant,
    deptName: filterForm.deptName,
    applyStatus: filterForm.applyStatus,
    complianceType: filterForm.complianceType,
    ruleCode: filterForm.ruleCode,
    riskLevel: filterForm.riskLevel
  }
  if (filterForm.dateRange?.length === 2) {
    params.dateStart = filterForm.dateRange[0]
    params.dateEnd = filterForm.dateRange[1]
  }
  return params
}

const handleReset = () => {
  filterForm.dateRange = defaultDateRange()
  filterForm.applyNo = ''
  filterForm.applicant = ''
  filterForm.deptName = ''
  filterForm.applyStatus = ''
  filterForm.complianceType = ''
  filterForm.ruleCode = ''
  filterForm.riskLevel = ''
  hasData.value = false
  previewData.value = []
  total.value = 0
  hasMore.value = false
}

const handleQuery = async () => {
  queryLoading.value = true
  try {
    const response = await getTravelComplianceReportDetail(buildQueryParams())
    if (isOk(response.code)) {
      const payload = response.data || {}
      previewData.value = payload.list || []
      total.value = payload.total || previewData.value.length
      hasMore.value = !!payload.hasMore
      hasData.value = previewData.value.length > 0
      Object.assign(batchMeta, payload.batchMeta || { batchId: '', etlTime: '' })
      ElMessage[hasData.value ? 'success' : 'info'](
        hasData.value ? '查询成功' : (payload.tip || response.message || '未查询到符合条件的数据')
      )
    } else {
      ElMessage.error(response.message || '查询失败')
    }
  } catch (error) {
    ElMessage.error(error?.response?.data?.message || error.message || '查询失败')
  } finally {
    queryLoading.value = false
  }
}

const handleDownload = async (format) => {
  if (!hasData.value) {
    ElMessage.warning('请先查询数据')
    return
  }
  downloadLoading.value = true
  try {
    const blob = await exportTravelComplianceLedger(buildQueryParams(), format === 'csv' ? 'csv' : 'excel')
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = format === 'csv' ? '全员差旅监管台账.csv' : '全员差旅监管台账.xlsx'
    link.click()
    URL.revokeObjectURL(url)
    ElMessage.success('导出完成')
  } catch (error) {
    ElMessage.error(error?.response?.data?.message || error.message || '导出失败')
  } finally {
    downloadLoading.value = false
  }
}

const handleOpenAnalysis = () => {
  const query = {}
  if (filterForm.dateRange?.length === 2) {
    query.dateStart = filterForm.dateRange[0]
    query.dateEnd = filterForm.dateRange[1]
  }
  if (filterForm.deptName) query.deptName = filterForm.deptName
  if (filterForm.ruleCode) query.ruleCode = filterForm.ruleCode
  if (filterForm.riskLevel) query.riskLevel = filterForm.riskLevel
  if (filterForm.complianceType) query.complianceType = filterForm.complianceType
  if (filterForm.applyNo) query.applyNo = filterForm.applyNo
  if (filterForm.applicant) query.applicant = filterForm.applicant
  router.push({ path: '/reports/travel-compliance/analysis', query })
}

const openTripDetail = async (row) => {
  const tripId = row.tripId || row.applyNo
  if (!tripId) return
  drawerVisible.value = true
  detailLoading.value = true
  tripDetail.value = null
  try {
    const response = await getTravelComplianceTripDetail(tripId)
    if (isOk(response.code)) {
      tripDetail.value = response.data
    } else {
      ElMessage.error(response.message || '获取详情失败')
    }
  } catch (error) {
    ElMessage.error(error?.response?.data?.message || error.message || '获取详情失败')
  } finally {
    detailLoading.value = false
  }
}

const handleBack = () => router.push('/reports')

onMounted(() => {
  applyQueryToForm()
  if (route.query?.from === 'board' || route.query?.dateStart || route.query?.ruleCode) {
    handleQuery()
  }
})
</script>

<style lang="scss" scoped>
.report-detail-container { padding: 20px; background: #f5f7fa; min-height: calc(100vh - 84px); }
.header-container {
  display: flex; align-items: center; margin-bottom: 20px; gap: 8px;
  .page-title { margin: 0; font-size: 20px; font-weight: 500; }
  .batch-meta { margin-left: auto; font-size: 13px; color: #909399; }
}
.filter-card { margin-bottom: 20px;
  &.is-collapsed .filter-form { display: none; }
  .card-header { display: flex; justify-content: space-between; align-items: center; }
}
.preview-card .card-header { display: flex; justify-content: space-between; align-items: center;
  .total-tip { margin-left: 8px; font-size: 13px; color: #909399; font-weight: normal; }
}
.preview-tip { text-align: center; padding: 60px 20px; color: #909399; }
</style>
