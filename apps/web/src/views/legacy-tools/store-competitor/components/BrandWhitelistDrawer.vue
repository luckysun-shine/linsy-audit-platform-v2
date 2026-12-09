<template>
  <el-drawer
    :model-value="modelValue"
    title="品牌白名单"
    size="560px"
    destroy-on-close
    @close="emit('update:modelValue', false)"
  >
    <el-alert
      type="info"
      :closable="false"
      show-icon
      class="hint"
      title="修改后将于下次「开始分析」生效；已完成任务的结果不受影响。"
    />

    <div class="toolbar">
      <el-button type="primary" size="small" :disabled="analyzing" @click="openCreate">新增品牌</el-button>
      <el-button size="small" :loading="loading" @click="load">刷新</el-button>
    </div>

    <el-table :data="brands" border size="small" v-loading="loading" max-height="520">
      <el-table-column prop="brand_name" label="品牌" min-width="90" />
      <el-table-column prop="brand_code" label="编码" width="100" show-overflow-tooltip />
      <el-table-column label="关键字" min-width="140">
        <template #default="{ row }">
          <el-tag
            v-for="kw in row.keywords"
            :key="kw"
            size="small"
            class="kw-tag"
            effect="plain"
          >{{ kw }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="配色" width="70" align="center">
        <template #default="{ row }">
          <span class="color-dot" :style="{ background: row.color }" />
        </template>
      </el-table-column>
      <el-table-column label="启用" width="80" align="center">
        <template #default="{ row }">
          <el-switch
            :model-value="row.enabled"
            :disabled="analyzing || togglingId === row.id"
            @change="(val) => onToggle(row, val)"
          />
        </template>
      </el-table-column>
      <el-table-column label="操作" width="120" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" :disabled="analyzing" @click="openEdit(row)">编辑</el-button>
          <el-button link type="danger" :disabled="analyzing" @click="onDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog
      v-model="formVisible"
      :title="editingId ? '编辑品牌' : '新增品牌'"
      width="480px"
      append-to-body
      destroy-on-close
    >
      <el-form :model="form" label-width="96px">
        <el-form-item label="品牌名称" required>
          <el-input v-model="form.brand_name" maxlength="64" placeholder="如：狄普" />
        </el-form-item>
        <el-form-item label="品牌编码" required>
          <el-input
            v-model="form.brand_code"
            maxlength="64"
            :disabled="!!editingId"
            placeholder="小写字母开头，如 dipu"
          />
        </el-form-item>
        <el-form-item label="检索关键字" required>
          <el-select
            v-model="form.keywords"
            multiple
            filterable
            allow-create
            default-first-option
            placeholder="输入后回车添加"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="地图配色">
          <el-color-picker v-model="form.color" />
        </el-form-item>
        <el-form-item label="排序">
          <el-input-number v-model="form.sort_order" :min="0" :max="9999" controls-position="right" />
        </el-form-item>
        <el-form-item v-if="!editingId" label="启用">
          <el-switch v-model="form.enabled" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="onSave">保存</el-button>
      </template>
    </el-dialog>
  </el-drawer>
</template>

<script setup>
import { ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  listBrands,
  createBrand,
  updateBrand,
  setBrandEnabled,
  deleteBrand
} from '@/api/store-competitor'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  analyzing: { type: Boolean, default: false }
})
const emit = defineEmits(['update:modelValue', 'changed'])

const loading = ref(false)
const brands = ref([])
const formVisible = ref(false)
const editingId = ref(null)
const saving = ref(false)
const togglingId = ref(null)
const form = ref({
  brand_name: '',
  brand_code: '',
  keywords: [],
  color: '#2563EB',
  sort_order: 100,
  enabled: true
})

async function load() {
  loading.value = true
  try {
    brands.value = await listBrands(false)
  } catch (e) {
    ElMessage.error(e.message || '加载品牌失败')
  } finally {
    loading.value = false
  }
}

watch(() => props.modelValue, (v) => {
  if (v) load()
})

function openCreate() {
  editingId.value = null
  form.value = {
    brand_name: '',
    brand_code: '',
    keywords: [],
    color: '#2563EB',
    sort_order: (brands.value.length + 1) * 10,
    enabled: true
  }
  formVisible.value = true
}

function openEdit(row) {
  editingId.value = row.id
  form.value = {
    brand_name: row.brand_name,
    brand_code: row.brand_code,
    keywords: [...(row.keywords || [])],
    color: row.color || '#2563EB',
    sort_order: row.sort_order ?? 100,
    enabled: !!row.enabled
  }
  formVisible.value = true
}

async function onSave() {
  const payload = {
    brand_name: (form.value.brand_name || '').trim(),
    brand_code: (form.value.brand_code || '').trim().toLowerCase(),
    keywords: form.value.keywords || [],
    color: form.value.color,
    sort_order: form.value.sort_order,
    enabled: form.value.enabled
  }
  if (!payload.brand_name) {
    ElMessage.warning('请填写品牌名称')
    return
  }
  if (!editingId.value && !payload.brand_code) {
    ElMessage.warning('请填写品牌编码')
    return
  }
  if (!payload.keywords.length) {
    ElMessage.warning('请至少添加一个检索关键字')
    return
  }
  saving.value = true
  try {
    if (editingId.value) {
      await updateBrand(editingId.value, payload)
    } else {
      await createBrand(payload)
    }
    ElMessage.success('已保存，将于下次分析生效')
    formVisible.value = false
    await load()
    emit('changed')
  } catch (e) {
    ElMessage.error(e.message || '保存失败')
  } finally {
    saving.value = false
  }
}

async function onToggle(row, val) {
  togglingId.value = row.id
  try {
    await setBrandEnabled(row.id, val)
    ElMessage.success(val ? '已启用' : '已停用（下次分析生效）')
    await load()
    emit('changed')
  } catch (e) {
    ElMessage.error(e.message || '更新失败')
  } finally {
    togglingId.value = null
  }
}

async function onDelete(row) {
  try {
    await ElMessageBox.confirm(`确认删除品牌「${row.brand_name}」？历史任务结果不受影响。`, '删除确认', {
      type: 'warning'
    })
    await deleteBrand(row.id)
    ElMessage.success('已删除')
    await load()
    emit('changed')
  } catch (e) {
    if (e !== 'cancel' && e?.message) ElMessage.error(e.message)
  }
}
</script>

<style scoped>
.hint { margin-bottom: 12px; }
.toolbar { margin-bottom: 12px; display: flex; gap: 8px; }
.kw-tag { margin: 0 4px 4px 0; }
.color-dot {
  display: inline-block;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  border: 1px solid #d1d5db;
  vertical-align: middle;
}
</style>
