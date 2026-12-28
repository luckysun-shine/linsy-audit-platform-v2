<template>
  <form class="ui-card sync-card sync-settings" @submit.prevent="save">
    <header class="sync-head"><div><h2>运行限制</h2><p class="sync-note">这些值对下一次开始的运行生效。</p></div></header>
    <div v-if="error" class="sync-alert is-danger">
      <span>{{ error }}</span><button v-if="!loaded" class="sync-link" type="button" @click="load">重试</button>
    </div>
    <div class="setting-list">
      <div v-for="item in items" :key="item.key" class="setting-item">
        <span class="sync-name"><strong>{{ item.label }}</strong><small class="sync-note">{{ item.min }}–{{ item.max }} {{ item.unit }}。{{ item.note }}</small></span>
        <span class="sync-inline">
          <el-input-number v-model="form[item.key]" :min="item.min" :max="item.max" :step="item.step" :disabled="!loaded" controls-position="right" :aria-label="item.label" />
          <span class="sync-note unit">{{ item.unit }}</span>
        </span>
      </div>
    </div>
    <div class="sync-actions end">
      <button class="sync-btn" type="button" :disabled="!loaded || saving" @click="restore">恢复默认</button>
      <button class="sync-btn primary" type="submit" :disabled="!loaded || saving || !changed">{{ saving ? '正在保存…' : '保存设置' }}</button>
    </div>
  </form>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { syncApi, syncError } from '@/api/sync'

const defaults = { table_timeout: 60, proc_timeout: 120, batch_size: 1000, grace_minutes: 30 }
type Key = keyof typeof defaults
const items: Array<{ key: Key; label: string; min: number; max: number; step: number; unit: string; note: string }> = [
  { key: 'table_timeout', label: '单表超时', min: 5, max: 240, step: 5, unit: '分钟', note: '超时后该表失败，后续步骤不执行。' },
  { key: 'proc_timeout', label: '存储过程超时', min: 5, max: 480, step: 5, unit: '分钟', note: '单个存储过程的最长等待时间。' },
  { key: 'batch_size', label: '每批写入行数', min: 100, max: 5000, step: 100, unit: '行', note: '每批从 Oracle 读取并写入 MySQL 的行数。' },
  { key: 'grace_minutes', label: '错过计划后的补执行宽限', min: 0, max: 120, step: 5, unit: '分钟', note: '0 表示错过只记未执行。' },
]
const form = reactive({ ...defaults })
const saved = ref('')
const loaded = ref(false)
const error = ref('')
const saving = ref(false)
const changed = computed(() => JSON.stringify(form) !== saved.value)

function restore() { Object.assign(form, defaults) }

async function load() {
  error.value = ''
  try {
    Object.assign(form, await syncApi.settings())
    saved.value = JSON.stringify(form)
    loaded.value = true
  } catch (err) { error.value = syncError(err, '设置暂时无法加载') }
}

async function save() {
  saving.value = true
  error.value = ''
  try {
    Object.assign(form, await syncApi.saveSettings({ ...form }))
    saved.value = JSON.stringify(form)
    ElMessage.success('设置已保存，下一次运行开始后生效')
  } catch (err) {
    error.value = syncError(err, '保存没有完成')
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>
