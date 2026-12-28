<template>
  <div class="excel-tool-page">
    <el-card shadow="never" class="main-card">
      <template #header>
        <div class="card-header">
          <span class="title">Excel 表格整合 / 拆分</span>
          <span class="subtitle">支持 .xlsx 与 .csv：多文件纵向合并；单文件按列、按行数拆分，xlsx 另支持按工作表拆分</span>
        </div>
      </template>

      <el-alert
        type="info"
        :closable="false"
        show-icon
        class="hint-alert"
        title="适用于首行（或指定行）为表头的标准二维表。CSV 将依次尝试 UTF-8（含 BOM）、GBK 等编码读取。含大量合并单元格、宏的 xlsx 可能解析异常。单文件不超过 300MB；超大表解析与合并可能较慢且占用内存。"
      />

      <el-tabs v-model="activeTab" class="tool-tabs">
        <!-- 整合 -->
        <el-tab-pane label="表格整合" name="merge">
          <el-form label-width="120px" class="section-form">
            <el-form-item label="表头所在行">
              <el-input-number v-model="mergeHeaderRow" :min="0" :max="50" controls-position="right" />
              <span class="form-tip">从 0 开始计数，默认 0 表示第 1 行为表头（与 Excel / CSV 一致）</span>
            </el-form-item>
            <el-form-item label="列对齐方式">
              <el-radio-group v-model="mergeColumnMode">
                <el-radio label="union">并集列（缺省填空）</el-radio>
                <el-radio label="intersection">交集列（仅保留各表共有列）</el-radio>
              </el-radio-group>
            </el-form-item>
            <el-form-item label="来源列">
              <el-switch v-model="mergeAddSource" active-text="追加「__来源文件__」列" />
            </el-form-item>
          </el-form>

          <el-upload
            ref="mergeUploadRef"
            drag
            multiple
            :auto-upload="false"
            accept=".xlsx,.csv"
            :on-change="onMergeFileChange"
            :on-remove="onMergeFileRemove"
            :file-list="mergeUploadList"
          >
            <el-icon class="upload-icon"><UploadFilled /></el-icon>
            <div class="el-upload__text">将多个 .xlsx / .csv 拖到此处，或点击选择</div>
            <template #tip>
              <div class="el-upload__tip">支持 .xlsx、.csv，最多 25 个文件，单文件不超过 300MB；合并结果统一为 .xlsx</div>
            </template>
          </el-upload>

          <div class="actions-row">
            <el-button type="primary" :loading="mergeInspecting" :disabled="mergeRawFiles.length === 0" @click="runMergeInspect">
              解析结构
            </el-button>
            <el-button type="success" :loading="mergeRunning" :disabled="!mergeInspectResult" @click="runMerge">
              执行合并并下载
            </el-button>
            <el-button type="primary" plain :loading="mergeTaskSubmitting" :disabled="mergeRawFiles.length===0" @click="submitMergeUnifiedTask">
              提交统一任务
            </el-button>
          </div>

          <div v-if="mergeInspectResult" class="inspect-block">
            <div class="block-title">各文件使用的表（xlsx 可选工作表；csv 仅一张表）</div>
            <el-table :data="mergeTableRows" border size="small" max-height="360">
              <el-table-column prop="index" label="#" width="50" />
              <el-table-column prop="filename" label="文件名" min-width="160" show-overflow-tooltip />
              <el-table-column label="工作表 / 表" min-width="200">
                <template #default="{ row }">
                  <el-select v-model="mergePerFileSheet[row.index]" size="small" style="width: 100%">
                    <el-option
                      v-for="s in row.sheets"
                      :key="s.name"
                      :label="`${s.name}（${s.rowCount} 行）`"
                      :value="s.name"
                    />
                  </el-select>
                </template>
              </el-table-column>
              <el-table-column label="列数" width="80" prop="colCount" />
            </el-table>
          </div>
        </el-tab-pane>

        <!-- 拆分 -->
        <el-tab-pane label="表格拆分" name="split">
          <el-form label-width="120px" class="section-form">
            <el-form-item label="拆分方式">
              <el-radio-group v-model="splitMode">
                <el-radio label="by_column">按指定列的值（每个取值一个文件）</el-radio>
                <el-radio label="by_rows">按固定行数切分</el-radio>
                <el-radio label="by_sheet" :disabled="splitFileIsCsv">按工作表（每个 Sheet 一个文件，仅 xlsx）</el-radio>
              </el-radio-group>
            </el-form-item>
            <el-form-item v-if="splitMode !== 'by_sheet'" label="表头所在行">
              <el-input-number v-model="splitHeaderRow" :min="0" :max="50" controls-position="right" />
            </el-form-item>
            <el-form-item v-if="splitMode === 'by_sheet'" label="表头所在行">
              <el-input-number v-model="splitHeaderRow" :min="0" :max="50" controls-position="right" />
              <span class="form-tip">每个拆出文件中仍写入该行作为表头</span>
            </el-form-item>
            <el-form-item v-if="splitMode === 'by_rows'" label="每个文件行数">
              <el-input-number v-model="splitRowsPerFile" :min="1" :max="1000000" controls-position="right" />
              <span class="form-tip">不含表头重复；为数据行数切块</span>
            </el-form-item>
          </el-form>

          <el-upload
            ref="splitUploadRef"
            drag
            :limit="1"
            :auto-upload="false"
            accept=".xlsx,.csv"
            :on-change="onSplitFileChange"
            :on-remove="onSplitFileRemove"
            :file-list="splitUploadList"
          >
            <el-icon class="upload-icon"><UploadFilled /></el-icon>
            <div class="el-upload__text">选择需拆分的单个 .xlsx 或 .csv</div>
            <template #tip>
              <div class="el-upload__tip">按列/按行拆分时，csv 输出为多个 .csv（zip）；xlsx 输出为多个 .xlsx（zip）</div>
            </template>
          </el-upload>

          <div class="actions-row">
            <el-button type="primary" :loading="splitInspecting" :disabled="!splitRawFile" @click="runSplitInspect">
              解析结构
            </el-button>
            <el-button
              type="success"
              :loading="splitRunning"
              :disabled="!splitInspectResult || !canRunSplit"
              @click="runSplit"
            >
              执行拆分并下载
            </el-button>
            <el-button type="primary" plain :loading="splitTaskSubmitting" :disabled="!splitRawFile || !canRunSplit" @click="submitSplitUnifiedTask">
              提交统一任务
            </el-button>
          </div>

          <el-form v-if="splitInspectResult && splitMode !== 'by_sheet'" label-width="120px" class="section-form tight-top">
            <el-form-item label="数据工作表">
              <el-select v-model="splitSelectedSheet" style="width: 260px" @change="onSplitSheetChange">
                <el-option
                  v-for="s in splitSheets"
                  :key="s.name"
                  :label="`${s.name}（${s.rowCount} 行）`"
                  :value="s.name"
                />
              </el-select>
            </el-form-item>
            <el-form-item v-if="splitMode === 'by_column'" label="拆分依据列">
              <el-select v-model="splitColumn" filterable placeholder="选择列名" style="width: 360px">
                <el-option v-for="c in splitColumns" :key="c" :label="c" :value="c" />
              </el-select>
            </el-form-item>
          </el-form>
        </el-tab-pane>
      </el-tabs>
    </el-card>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { UploadFilled } from '@element-plus/icons-vue'
import { inspectExcelFiles, mergeExcelFiles, splitExcelFile, downloadBlob } from '@/api/excel-tool'
import { reportToolOperationsRepository } from '@/api/reportToolOperations'

const activeTab = ref('merge')

/** ----- 整合 ----- */
const mergeUploadRef = ref(null)
const mergeUploadList = ref([])
const mergeRawFiles = ref([])
const mergeHeaderRow = ref(0)
const mergeColumnMode = ref('union')
const mergeAddSource = ref(true)
const mergeInspecting = ref(false)
const mergeRunning = ref(false)
const mergeTaskSubmitting = ref(false)
const mergeInspectResult = ref(null)
const mergePerFileSheet = ref([])

const mergeTableRows = computed(() => {
  if (!mergeInspectResult.value?.files) return []
  return mergeInspectResult.value.files.map((f, index) => ({
    index,
    filename: f.filename,
    sheets: f.sheets,
    colCount: (f.sheets.find((s) => s.name === mergePerFileSheet.value[index]) || f.sheets[0])?.columns?.length ?? 0
  }))
})

function onMergeFileChange(_file, fileList) {
  mergeUploadList.value = fileList
  mergeRawFiles.value = fileList.map((x) => x.raw).filter(Boolean)
  mergeInspectResult.value = null
}

function onMergeFileRemove(_file, fileList) {
  mergeUploadList.value = fileList
  mergeRawFiles.value = fileList.map((x) => x.raw).filter(Boolean)
  mergeInspectResult.value = null
}

async function runMergeInspect() {
  if (mergeRawFiles.value.length === 0) {
    ElMessage.warning('请先选择文件')
    return
  }
  mergeInspecting.value = true
  mergeInspectResult.value = null
  try {
    const fd = new FormData()
    mergeRawFiles.value.forEach((f) => fd.append('files', f))
    fd.append('headerRow', String(mergeHeaderRow.value))
    const data = await inspectExcelFiles(fd)
    mergeInspectResult.value = data
    mergePerFileSheet.value = data.files.map((f) => f.sheets[0]?.name || '')
    ElMessage.success('解析完成，请确认各文件使用的工作表后执行合并')
  } catch (e) {
    ElMessage.error(e.message || '解析失败')
  } finally {
    mergeInspecting.value = false
  }
}

async function runMerge() {
  if (mergeRawFiles.value.length === 0) {
    ElMessage.warning('请先选择文件')
    return
  }
  mergeRunning.value = true
  try {
    const fd = new FormData()
    mergeRawFiles.value.forEach((f) => fd.append('files', f))
    const config = {
      headerRow: mergeHeaderRow.value,
      addSourceColumn: mergeAddSource.value,
      columnMode: mergeColumnMode.value,
      perFileSheet: mergePerFileSheet.value
    }
    fd.append('config', JSON.stringify(config))
    const blob = await mergeExcelFiles(fd)
    downloadBlob(blob, '合并结果.xlsx')
    ElMessage.success('已生成合并文件')
    void submitMergeUnifiedTask(true)
  } catch (e) {
    ElMessage.error(e.message || '合并失败')
  } finally {
    mergeRunning.value = false
  }
}

async function submitMergeUnifiedTask(silent = false) {
  if (mergeRawFiles.value.length === 0) {
    if (!silent) ElMessage.warning('请先选择文件')
    return
  }
  mergeTaskSubmitting.value = true
  try {
    const filters = {
      operation: 'merge',
      headerRow: mergeHeaderRow.value,
      addSourceColumn: mergeAddSource.value,
      columnMode: mergeColumnMode.value,
      perFileSheet: mergePerFileSheet.value
    }
    const response = await reportToolOperationsRepository.createToolTask('excel', 1, filters, mergeRawFiles.value)
    ElMessage.success(silent ? `合并结果已下载，统一任务 ${response.data.task.code} 已登记` : `统一任务已登记：${response.data.task.code}`)
  } catch (e) {
    if (!silent) ElMessage.error(e.message || '统一任务提交失败')
  } finally {
    mergeTaskSubmitting.value = false
  }
}

/** ----- 拆分 ----- */
const splitUploadRef = ref(null)
const splitUploadList = ref([])
const splitRawFile = ref(null)
const splitHeaderRow = ref(0)
const splitMode = ref('by_column')
const splitRowsPerFile = ref(5000)
const splitInspecting = ref(false)
const splitRunning = ref(false)
const splitTaskSubmitting = ref(false)
const splitInspectResult = ref(null)
const splitSelectedSheet = ref('')
const splitColumn = ref('')

const splitSheets = computed(() => splitInspectResult.value?.files?.[0]?.sheets || [])

const splitFileIsCsv = computed(() => splitInspectResult.value?.files?.[0]?.format === 'csv')

const splitColumns = computed(() => {
  const sh = splitSheets.value.find((s) => s.name === splitSelectedSheet.value)
  return sh ? sh.columns : []
})

const canRunSplit = computed(() => {
  if (!splitInspectResult.value) return false
  if (splitMode.value === 'by_sheet') {
    if (splitFileIsCsv.value) return false
    return true
  }
  if (!splitSelectedSheet.value) return false
  if (splitMode.value === 'by_column') return !!splitColumn.value
  if (splitMode.value === 'by_rows') return splitRowsPerFile.value >= 1
  return false
})

function onSplitFileChange(file, fileList) {
  splitUploadList.value = fileList.slice(-1)
  splitRawFile.value = file.raw || null
  splitInspectResult.value = null
  splitColumn.value = ''
}

function onSplitFileRemove() {
  splitUploadList.value = []
  splitRawFile.value = null
  splitInspectResult.value = null
  splitColumn.value = ''
}

function onSplitSheetChange() {
  splitColumn.value = ''
}

async function runSplitInspect() {
  if (!splitRawFile.value) {
    ElMessage.warning('请先选择文件')
    return
  }
  splitInspecting.value = true
  splitInspectResult.value = null
  try {
    const fd = new FormData()
    fd.append('files', splitRawFile.value)
    fd.append('headerRow', String(splitHeaderRow.value))
    const data = await inspectExcelFiles(fd)
    splitInspectResult.value = data
    const first = data.files[0]
    splitSelectedSheet.value = first.sheets[0]?.name || ''
    splitColumn.value = ''
    if (first.format === 'csv' && splitMode.value === 'by_sheet') {
      splitMode.value = 'by_column'
      ElMessage.info('CSV 无多工作表，已改为「按列拆分」，请选择拆分依据列')
    }
    ElMessage.success('解析完成')
  } catch (e) {
    ElMessage.error(e.message || '解析失败')
  } finally {
    splitInspecting.value = false
  }
}

async function runSplit() {
  if (!splitRawFile.value) {
    ElMessage.warning('请先选择文件')
    return
  }
  splitRunning.value = true
  try {
    const fd = new FormData()
    fd.append('file', splitRawFile.value)
    const base = { mode: splitMode.value, headerRow: splitHeaderRow.value }
    if (splitMode.value === 'by_sheet') {
      fd.append('config', JSON.stringify({ ...base, sheet: 0 }))
    } else if (splitMode.value === 'by_column') {
      fd.append(
        'config',
        JSON.stringify({
          ...base,
          sheet: splitSelectedSheet.value,
          splitColumn: splitColumn.value
        })
      )
    } else {
      fd.append(
        'config',
        JSON.stringify({
          ...base,
          sheet: splitSelectedSheet.value,
          rowsPerFile: splitRowsPerFile.value
        })
      )
    }
    const blob = await splitExcelFile(fd)
    const name =
      splitMode.value === 'by_column'
        ? '按列拆分.zip'
        : splitMode.value === 'by_rows'
          ? '按行拆分.zip'
          : '按工作表拆分.zip'
    downloadBlob(blob, name)
    ElMessage.success('已生成拆分结果')
    void submitSplitUnifiedTask(true)
  } catch (e) {
    ElMessage.error(e.message || '拆分失败')
  } finally {
    splitRunning.value = false
  }
}

async function submitSplitUnifiedTask(silent = false) {
  if (!splitRawFile.value) {
    if (!silent) ElMessage.warning('请先选择文件')
    return
  }
  splitTaskSubmitting.value = true
  try {
    const mode = splitMode.value
    const filters = {
      operation: mode === 'by_column' ? 'by_column' : mode === 'by_rows' ? 'by_rows' : 'by_sheet',
      headerRow: splitHeaderRow.value,
      sheet: splitSelectedSheet.value,
      splitColumn: splitColumn.value,
      rowsPerFile: splitRowsPerFile.value
    }
    const response = await reportToolOperationsRepository.createToolTask('excel', 1, filters, [splitRawFile.value])
    ElMessage.success(silent ? `拆分结果已下载，统一任务 ${response.data.task.code} 已登记` : `统一任务已登记：${response.data.task.code}`)
  } catch (e) {
    if (!silent) ElMessage.error(e.message || '统一任务提交失败')
  } finally {
    splitTaskSubmitting.value = false
  }
}
</script>

<style scoped lang="scss">
.excel-tool-page {
  min-height: calc(100vh - 120px);
  padding: 16px;
  background: #f5f7fa;
}

.main-card {
  max-width: 1100px;
  margin: 0 auto;
}

.card-header {
  display: flex;
  flex-direction: column;
  gap: 6px;

  .title {
    font-size: 18px;
    font-weight: 600;
    color: #303133;
  }

  .subtitle {
    font-size: 13px;
    color: #909399;
  }
}

.hint-alert {
  margin-bottom: 16px;
}

.tool-tabs {
  margin-top: 8px;
}

.section-form {
  max-width: 800px;
  margin-bottom: 16px;

  &.tight-top {
    margin-top: 8px;
  }
}

.form-tip {
  margin-left: 12px;
  font-size: 12px;
  color: #909399;
}

.upload-icon {
  font-size: 48px;
  color: #409eff;
}

.actions-row {
  margin: 16px 0;
  display: flex;
  gap: 12px;
}

.inspect-block {
  margin-top: 8px;
}

.block-title {
  font-size: 14px;
  font-weight: 500;
  margin-bottom: 8px;
  color: #606266;
}
</style>
